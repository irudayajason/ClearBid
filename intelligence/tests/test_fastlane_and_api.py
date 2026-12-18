"""D-016: the upload fast lane (type and GeM facts by code), the OpenAI-compatible adapter, and parallel model windows."""
import threading
import time

import pytest

from aiengine import extract
from aiengine.llm import AIProviderError, GenStats, OpenAICompatAdapter
from docintel import fastlane

GEM_PAGE = """Bid Number/बोली क्रमांक (बिड संख्या): GEM/2026/B/7721392
Dated/दिनांक : 01-07-2026
Bid Document/बिड दस्तावेज़
Bid End Date/Time/बिड बंद होने की तारीख/समय 20-07-2026 15:00:00
Bid Opening Date/Time/बिड खुलने की तारीख/समय 20-07-2026 15:30:00
Organisation Name/संगठन का नाम Bank Of Baroda
Item Category/मद केटेगरी Enterprise Data Privacy Governance Platform
EMD Amount/ईएमडी राशि 1500000"""


def test_gem_bid_is_typed_by_rules_and_facts_keep_their_line():
    texts = {1: GEM_PAGE}
    t, why = fastlane.detect_type(texts, "upload.pdf")
    assert t == "bid_document" and "GeM" in why
    f = {x["field"]: x for x in fastlane.facts(texts)}
    assert f["reference"]["value"] == "GEM/2026/B/7721392" and f["reference"]["page"] == 1
    assert f["submission_at"]["normalized"] == "2026-07-20T15:00:00" and "Bid End" in f["submission_at"]["quote"]
    assert f["opening_at"]["normalized"] == "2026-07-20T15:30:00"
    assert f["buyer"]["value"] == "Bank Of Baroda"
    assert f["emd_amount"]["normalized"] == "1500000"
    assert f["title"]["value"].startswith("Enterprise Data Privacy")
    assert all(x["quote"] in fastlane._clean(GEM_PAGE) for x in f.values())        # every fact is a line of the page


@pytest.mark.parametrize("text,name,expected", [
    ("CORRIGENDUM No. 2\nThe last date is extended", "x.pdf", "corrigendum"),
    ("Replies to pre-bid queries\nS.No Query Response", "x.pdf", "prebid_reply"),
    ("REQUEST FOR PROPOSAL\nfor selection of a vendor", "x.pdf", "rfp"),
    ("Manufacturer's Authorization Form", "x.pdf", "oem_confirmation"),
    ("Some text without a title", "Annexure-B.pdf", "annexure"),
    ("Some text without a title", "notes.pdf", None),
    # 4 Dec 2026, Bank of Baroda: the RFP's page 2 names the pre-bid queries; the pre-bid replies mention amendments.
    ("Request for Proposal (RFP) for Selection of Vendor\nBank of Baroda", "RFP-DPDP-29-25.pdf", "rfp"),
    ("Prebid Clarifications: RFP / Bid No GEM/2026/B/7721392\nS No Clause Bank Response", "Prebid-clarifications-28-10.pdf", "prebid_reply"),
    ("Corrigendum 1 to the RFP for data privacy", "RFP_corrigendum.pdf", "corrigendum"),
])
def test_type_rules(text, name, expected):
    assert fastlane.detect_type({1: text}, name)[0] == expected


def test_a_mention_on_page_two_does_not_outweigh_the_title():
    texts = {1: "Request for Proposal for an enterprise platform", 2: "Important dates: last date for pre-bid queries 05.07.2026. "
             "Any amendment no. will be published on the website."}
    t, why = fastlane.detect_type(texts, "upload.pdf")
    assert t == "rfp" and "title" in why


class FakeResp:
    def __init__(self, status, body=None, headers=None):
        self.status_code, self._body, self.headers, self.text = status, body or {}, headers or {}, str(body)

    def json(self):
        return self._body

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(self.status_code)


def test_adapter_sends_schema_retries_rate_limit_and_never_shows_the_key(monkeypatch):
    sent = []
    answers = [FakeResp(429, {}, {"retry-after": "0"}),
               FakeResp(200, {"choices": [{"message": {"content": '```json\n{"requirements": []}\n```'}, "finish_reason": "stop"}],
                              "usage": {"prompt_tokens": 10, "completion_tokens": 3}})]

    def post(url, headers, json, timeout):
        sent.append((url, headers, json))
        return answers.pop(0)
    monkeypatch.setattr("aiengine.llm.requests.post", post)
    a = OpenAICompatAdapter("sarvam", "https://api.sarvam.ai/v1/", "sarvam-105b", "sk_secret_value")
    obj, st = a.generate_json("sys", "prompt", {"type": "object"}, {"num_predict": 9000})
    assert obj == {"requirements": []} and st.valid_json and st.output_tokens == 3
    url, headers, body = sent[-1]
    assert url == "https://api.sarvam.ai/v1/chat/completions" and headers["api-subscription-key"] == "sk_secret_value"
    assert body["max_tokens"] == 4096 and body["reasoning_effort"] is None and body["response_format"]["type"] == "json_schema"
    assert "sk_secret" not in repr(a)


def test_adapter_falls_back_to_json_object_and_stops_on_no_credit(monkeypatch):
    calls = []

    def post(url, headers, json, timeout):
        calls.append(json)
        if json["response_format"]["type"] == "json_schema":
            return FakeResp(400, {"error": "response_format json_schema not supported"})
        return FakeResp(402, {"error": "insufficient credits"})
    monkeypatch.setattr("aiengine.llm.requests.post", post)
    a = OpenAICompatAdapter("groq", "https://api.groq.com/openai/v1", "m", "k")
    with pytest.raises(AIProviderError, match="no credit"):
        a.generate_json("sys", "p", {"type": "object"})
    assert calls[-1]["response_format"] == {"type": "json_object"} and "JSON Schema" in calls[-1]["messages"][0]["content"]


def test_windows_run_side_by_side_and_a_fatal_error_fails_the_job():
    class Slow:
        model, parallel, live, peak = "m", 4, 0, 0
        lock = threading.Lock()

        def generate_json(self, system, prompt, schema, options=None):
            with Slow.lock:
                Slow.live += 1
                Slow.peak = max(Slow.peak, Slow.live)
            time.sleep(0.05)
            with Slow.lock:
                Slow.live -= 1
            return {"requirements": []}, GenStats("m", valid_json=True)

    from aiengine.windows import Unit
    wins = [[Unit(f"u{i}", 1, 0.0, f"The bidder shall do thing {i}", [], None)] for i in range(8)]
    seen = []
    done = extract.run_windows(Slow(), wins, on_window=lambda i, d: seen.append(i))
    assert len(done) == 8 and sorted(seen) == list(range(8)) and Slow.peak > 1

    class Broke(Slow):
        def generate_json(self, *a, **k):
            raise AIProviderError("no credit")
    with pytest.raises(AIProviderError):
        extract.run_windows(Broke(), wins)
