"""P5 (decision D-012, FR-14, FR-15): compliance by numbers first, then a model judge whose quote must be found;
compliant always carries a verified quote; 200 CC never meets 2000 CC."""
import json
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource

from docintel import compliance

SCHEMAS = Path(__file__).resolve().parents[2] / "contracts" / "schemas"
V = "77777777-7777-4777-8777-777777777777"
SUBJECT = {"type": "product", "id": "88888888-8888-4888-8888-888888888888"}
RUN = "99999999-9999-4999-8999-999999999999"
DATASHEET = ("The appliance ships with 32 GB RAM and 8 cores. Engine displacement 200 CC. "
             "Supports SAML 2.0 single sign-on with Active Directory. Data is encrypted at rest with AES-256.")
TEXTS = {V: {3: DATASHEET}}


def item(text, cands=None):
    return {"requirement_id": "11111111-1111-4111-8111-111111111111", "text": text,
            "candidates": cands if cands is not None else [{"document_version_id": V, "page": 3, "text": DATASHEET, "title": "Datasheet"}]}


def validator():
    reg, target = Registry(), None
    for p in SCHEMAS.glob("*.json"):
        s = json.loads(p.read_text(encoding="utf-8"))
        reg = reg.with_resource(s["$id"], Resource.from_contents(s))
        if p.name == "compliance-result.schema.json":
            target = s
    return Draft202012Validator(target, registry=reg, format_checker=FormatChecker())


def run(text, llm=None, cands=None):
    r = compliance.assess(item(text, cands), SUBJECT, "Our appliance", TEXTS, llm, RUN)
    by = r.pop("_decided_by")
    assert list(validator().iter_errors(r)) == [], [e.message for e in validator().iter_errors(r)]
    return r, by


class Judge:
    def __init__(self, answer):
        self.answer, self.calls = answer, 0

    def generate_json(self, system, prompt, schema, options=None):
        self.calls += 1
        return self.answer, None


def test_numbers_decide_before_the_model():
    r, by = run("The appliance shall have at least 16 GB RAM", llm=Judge({"verdict": "contradicts"}))
    assert (r["status"], by, r["response_code"]) == ("compliant", "numbers", "C")
    assert r["evidence"][0]["quote"] == "The appliance ships with 32 GB RAM and 8 cores." and r["evidence"][0]["verification"] == "verbatim"
    r, _ = run("Engine of minimum 2000 CC")
    assert r["status"] == "non_compliant" and "200 cc does not meet at least 2000 cc" in r["reasoning"]
    r, _ = run("Latency up to 10 ms", cands=[{"document_version_id": V, "page": 3, "text": "Latency 8 ms.", "title": "x"}])
    assert r["status"] == "insufficient_evidence"                          # "Latency 8 ms." is not on the PDF page: no evidence


def test_model_quote_must_be_in_the_passage_and_on_the_page():
    ok = Judge({"verdict": "supports", "passage": 1, "quote": "Supports SAML 2.0 single sign-on with Active Directory.", "reason": "SSO"})
    r, by = run("The solution must support single sign-on", llm=ok)
    assert (r["status"], by) == ("compliant", "model") and r["evidence"][0]["page"] == 3
    made_up = Judge({"verdict": "supports", "passage": 1, "quote": "Fully supports single sign-on for all users.", "reason": "x"})
    r, by = run("The solution must support single sign-on", llm=made_up)
    assert r["status"] == "insufficient_evidence" and by == "none" and r["confidence"] <= 0.2
    silent = Judge({"verdict": "silent", "passage": 0, "quote": "", "reason": "not covered"})
    r, _ = run("The solution must support single sign-on", llm=silent)
    assert r["status"] == "insufficient_evidence" and r["evidence"] == []


def test_a_supporting_quote_without_the_required_number_is_only_partial():
    j = Judge({"verdict": "supports", "passage": 1, "quote": "Data is encrypted at rest with AES-256.", "reason": "encryption"})
    r, _ = run("Storage of at least 100 TB with encryption at rest", llm=j)
    assert r["status"] == "partially_compliant" and r["reasoning"].startswith("The quote does not show 100 tb")


def test_no_passages_and_no_model():
    r, by = run("The bidder shall provide 24x7 support", cands=[])
    assert (r["status"], r["evidence"], by) == ("insufficient_evidence", [], "none")
    r, _ = run("The bidder shall provide 24x7 support")                    # closest passage attached, not judged
    assert r["status"] == "insufficient_evidence" and len(r["evidence"]) == 1 and r["response_code"] is None
