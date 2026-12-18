"""D-018: delete a tender for good, the trust report, search inside a tender, questions with checked quotes, and
company documents uploaded as a folder, sorted and gathered for a tender."""
import json
import time

import pytest
from sqlalchemy import text

from conftest import login, pdf_bytes, worker_client
from test_documents_and_audit import upload
from test_identity_and_isolation import new_tender
from test_worker_api import _result, lease
from tip_api import assistant, sorting


def _chunks(owner, org_id, vid, texts):
    with owner.begin() as c:
        for page, t in texts:
            c.execute(text("""INSERT INTO evidence_chunk (organization_id, document_version_id, page, text, index_version)
                              VALUES (:o, :v, :p, :t, 'fts-1')"""), {"o": org_id, "v": vid, "p": page, "t": t})


def test_delete_removes_the_tender_and_everything_made_from_it(app, org_a, owner):
    desk = login(app, org_a["users"]["desk"])
    mgr = login(app, org_a["users"]["manager"])
    t = new_tender(desk, "Delete me, DPDP platform")
    tid = t["tender_id"]
    v = upload(desk, tid, pdf_bytes(str(time.time()))).json()
    w = worker_client(app, org_a["worker_token"])
    job = lease(w).json()
    assert w.post(f"/api/v1/worker/jobs/{job['job_id']}/result", json=_result(job)).status_code == 202   # requirements, parse, job_result
    assert desk.get(f"/api/v1/tenders/{tid}/requirements").json()
    key = v["sha256"]
    with owner.begin() as c:
        assert c.execute(text("SELECT count(*) FROM job_result jr JOIN job j ON j.id = jr.job_id WHERE j.tender_id = :t"), {"t": tid}).scalar() == 1

    assert desk.request("DELETE", f"/api/v1/tenders/{tid}", json={"confirm_title": t["title"]}).status_code == 403    # bid desk may not
    wrong = mgr.request("DELETE", f"/api/v1/tenders/{tid}", json={"confirm_title": "Delete me"})
    assert wrong.status_code == 422
    r = mgr.request("DELETE", f"/api/v1/tenders/{tid}", json={"confirm_title": "  delete ME, dpdp   platform "})
    assert r.status_code == 200, r.text
    assert r.json()["files_deleted"] == 1 and r.json()["requirements"] >= 1
    assert desk.get(f"/api/v1/tenders/{tid}").status_code == 404
    with owner.begin() as c:
        for table, col in (("document", "tender_id"), ("requirement", "tender_id"), ("job", "tender_id"), ("tender_transition", "tender_id")):
            assert c.execute(text(f"SELECT count(*) FROM {table} WHERE {col} = :t"), {"t": tid}).scalar() == 0, table
        assert c.execute(text("SELECT count(*) FROM document_version WHERE sha256 = :h"), {"h": key}).scalar() == 0
        audit = c.execute(text("SELECT before FROM audit_event WHERE action = 'tender.delete' AND entity_id = :t"), {"t": tid}).scalar()
        assert audit["title"] == t["title"]
        # Outside delete_tender the immutable rows stay immutable, for the owner too.
        with pytest.raises(Exception):
            with c.begin_nested():
                c.execute(text("DELETE FROM audit_event WHERE entity_id = :t"), {"t": tid})
    assert mgr.get("/api/v1/audit/verify").json().get("ok", True) is not False


def test_immutable_tables_still_refuse_a_delete_from_the_app(app, org_a, owner):
    desk = login(app, org_a["users"]["desk"])
    upload(desk, new_tender(desk, "Versions stay")["tender_id"], pdf_bytes(str(time.time())))
    # The app role cannot delete immutable rows even with the setting on; only delete_tender, run as the owner, can.
    with pytest.raises(Exception), app.state.db.org(org_a["org_id"]) as c:
        c.execute(text("SELECT set_config('tip.deleting_tender', 'on', true)"))
        c.execute(text("DELETE FROM document_version"))
    with pytest.raises(Exception), owner.begin() as c:            # the owner without the setting: refused as before
        c.execute(text("DELETE FROM document_version"))


def test_trust_report_says_what_is_missing(app, org_a, owner):
    desk = login(app, org_a["users"]["desk"])
    t = new_tender(desk, "Trust")
    tid = t["tender_id"]
    assert desk.get(f"/api/v1/tenders/{tid}/trust").json()["overall"] == "stop"            # no documents
    upload(desk, tid, pdf_bytes(str(time.time())))
    with owner.begin() as c:
        c.execute(text("UPDATE job SET state = 'failed' WHERE tender_id = :t AND job_type = 'parse_document'"), {"t": tid})
    rep = desk.get(f"/api/v1/tenders/{tid}/trust").json()
    read = next(c for c in rep["checks"] if c["key"] == "read")
    assert rep["overall"] == "stop" and read["state"] == "stop" and read["action"] == "reread"
    assert rep["documents"][0]["state"] == "failed"


def test_search_and_questions_answer_only_with_checked_quotes(app, org_a, owner, monkeypatch):
    desk = login(app, org_a["users"]["desk"])
    t = new_tender(desk, "Questions")
    tid = t["tender_id"]
    v = upload(desk, tid, pdf_bytes(str(time.time()))).json()
    vid = v["document_version_id"]
    _chunks(owner, org_a["org_id"], vid, [
        (12, "The bidder must have an average annual turnover of Rs. 12 crore in the last three financial years."),
        (40, "The Earnest Money Deposit of Rs. 15,00,000 shall be submitted through the GeM portal."),
    ])
    hits = desk.get(f"/api/v1/tenders/{tid}/search", params={"q": "turnover crore"}).json()["hits"]
    assert hits and hits[0]["page"] == 12 and "[[" in hits[0]["snippet"]
    assert desk.get(f"/api/v1/tenders/{tid}/search", params={"q": "turnover of the vendor company"}).json()["hits"]     # falls back to any word

    def fake_call(cfg, system, user, timeout=90):
        assert "Question: What turnover is needed?" in user and "[1]" in user
        return json.dumps({"found": True, "answer": "An average annual turnover of Rs. 12 crore [1].",
                           "citations": [{"passage": 1, "quote": "average annual turnover of Rs. 12 crore"},
                                         {"passage": 1, "quote": "a turnover of Rs. 50 crore is needed"}]}), {"total_tokens": 99}
    monkeypatch.setattr(assistant, "_call", fake_call)
    r = desk.post(f"/api/v1/tenders/{tid}/chat", json={"question": "What turnover is needed?"})
    assert r.status_code == 201, r.text
    a = r.json()
    assert a["status"] == "supported" and len(a["citations"]) == 1 and a["dropped_quotes"] == 1
    assert a["citations"][0]["page"] == 12 and a["citations"][0]["verified"] is True
    assert a["short_answer"] == "An average annual turnover of Rs. 12 crore [1]."        # the direct answer comes first
    assert desk.get(f"/api/v1/tenders/{tid}/chat").json()[-1]["chat_id"] == a["chat_id"]

    monkeypatch.setattr(assistant, "_call", lambda *a, **k: (json.dumps({"found": True, "answer": "It is 50 crore [1].",
                                                                          "citations": [{"passage": 1, "quote": "fifty crore rupees"}]}), {}))
    assert desk.post(f"/api/v1/tenders/{tid}/chat", json={"question": "What turnover is needed?"}).json()["status"] == "unsupported"
    everything = desk.get("/api/v1/search", params={"q": "turnover"}).json()
    assert any(p["page"] == 12 for p in everything["passages"])
    assert any(x["tender_id"] == tid for x in desk.get("/api/v1/search", params={"q": "Questions"}).json()["tenders"])


def test_the_direct_answer_comes_first_then_the_details():
    ps = [{"n": 1, "text": "The EMD of Rs. 5,00,000 shall be a bank guarantee valid for 180 days.", "document_version_id": "v",
           "filename": "rfp.pdf", "doc_type": "rfp", "page": 3, "bbox": None}]
    cite = [{"passage": 1, "quote": "EMD of Rs. 5,00,000 shall be a bank guarantee"}]
    a = assistant.check({"found": True, "short_answer": "The EMD is Rs. 5,00,000 [1].", "answer": "- A bank guarantee [1]\n- Valid 180 days [1]",
                         "citations": cite}, ps)
    assert a["short_answer"] == "The EMD is Rs. 5,00,000 [1]." and a["answer"].startswith("- A bank guarantee")
    # A model that leaves out short_answer: its first sentence becomes the direct answer; "Rs." does not end a sentence.
    a = assistant.check({"found": True, "answer": "The EMD is Rs. 5,00,000 [1]. It must be a bank guarantee [1].", "citations": cite}, ps)
    assert a["short_answer"] == "The EMD is Rs. 5,00,000 [1]." and a["answer"] == "It must be a bank guarantee [1]."
    assert assistant.check({"found": False, "answer": "The passages do not say.", "citations": []}, ps)["short_answer"] == ""
    a = assistant.check({"found": True, "short_answer": "The EMD is Rs. 5,00,000 [1].", "answer": "- The EMD is Rs. 5,00,000 [1][2].\n- Valid 180 days [1]",
                         "citations": cite}, ps)
    assert a["answer"] == "- Valid 180 days [1]"                                        # the repeat of the direct answer is dropped
    a = assistant.check({"found": True, "short_answer": "The EMD is Rs 1 Crore [1].",
                         "answer": "The required EMD amount is Rs 1 Crore [1]. MSEs are exempted [1].", "citations": cite}, ps)
    assert a["answer"] == "MSEs are exempted [1]."                                       # a reworded repeat is dropped too


def test_greetings_get_a_warm_reply_without_the_ai_and_answers_suggest_follow_ups(app, org_a, owner, monkeypatch):
    desk = login(app, org_a["users"]["desk"])
    tid = new_tender(desk, "Friendly")["tender_id"]

    def no_ai(*a, **k):
        raise AssertionError("a greeting must not reach the AI")
    monkeypatch.setattr(assistant, "_call", no_ai)
    hi = desk.post(f"/api/v1/tenders/{tid}/chat", json={"question": "hi"}).json()
    assert hi["status"] == "chat" and hi["short_answer"].startswith("Hi ") and hi["citations"] == [] and len(hi["follow_ups"]) == 3
    assert desk.post(f"/api/v1/tenders/{tid}/chat", json={"question": "thank you!"}).json()["short_answer"].startswith("You're welcome")
    assert desk.post(f"/api/v1/tenders/{tid}/chat", json={"question": "what can you do?"}).json()["status"] == "chat"
    assert assistant.small_talk("hi, what is the EMD?") is None                       # a real question goes to the documents
    # nothing matches: a kind reply with questions to try instead
    nf = desk.post(f"/api/v1/tenders/{tid}/chat", json={"question": "Is there a helicopter landing pad?"}).json()
    assert nf["status"] == "not_found" and nf["answer"].startswith("Sorry") and nf["follow_ups"]
    # follow-ups from the model are cleaned: at most 3, each a question, never the question just asked
    ps = [{"n": 1, "text": "The EMD of Rs. 5,00,000 shall be a bank guarantee.", "document_version_id": "v", "filename": "rfp.pdf",
           "doc_type": "rfp", "page": 3, "bbox": None}]
    monkeypatch.setattr(assistant, "_call", lambda *a, **k: (json.dumps({"found": True, "short_answer": "The EMD is Rs. 5,00,000 [1].", "answer": "",
        "citations": [{"passage": 1, "quote": "EMD of Rs. 5,00,000 shall be a bank guarantee"}],
        "follow_ups": ["How much is the EMD?", "When is it due", "Are MSEs exempt?", "Can it be paid online?", "Who signs it?"]}), {}))
    out = assistant.ask({"provider": "ollama", "model": "m"}, "How much is the EMD?", ps)
    assert out["follow_ups"] == ["When is it due?", "Are MSEs exempt?", "Can it be paid online?"]


def test_trust_counts_a_finished_ai_check_even_when_it_found_nothing_new(app, org_a, owner):
    desk = login(app, org_a["users"]["desk"])
    tid = new_tender(desk, "AI check")["tender_id"]
    vid = upload(desk, tid, pdf_bytes(str(time.time()))).json()["document_version_id"]
    w = worker_client(app, org_a["worker_token"])
    job = lease(w).json()
    assert w.post(f"/api/v1/worker/jobs/{job['job_id']}/result", json=_result(job)).status_code == 202
    with owner.begin() as c:                                                          # as if only the rules had read it
        c.execute(text("""UPDATE requirement SET found_by = '["rules"]'::jsonb WHERE tender_id = :t"""), {"t": tid})
    ai = lambda: next(c for c in desk.get(f"/api/v1/tenders/{tid}/trust").json()["checks"] if c["key"] == "ai")
    assert ai()["state"] == "warn" and ai()["action"] == "ai"
    r = desk.post(f"/api/v1/tenders/{tid}/jobs", json={"job_type": "extract_requirements", "document_version_ids": [vid]})
    assert r.status_code in (200, 201, 202), r.text
    assert ai()["state"] == "wait" and ai()["action"] is None                          # running: no button to press twice
    with owner.begin() as c:                                                          # finished, with no model-found items
        c.execute(text("UPDATE job SET state = 'succeeded' WHERE tender_id = :t AND job_type = 'extract_requirements'"), {"t": tid})
    assert ai()["state"] == "ok" and ai()["action"] is None and "All 1 documents" in ai()["detail"]


def test_remote_ai_is_not_used_when_tender_text_may_not_leave(app, org_a, owner):
    desk = login(app, org_a["users"]["desk"])
    t = new_tender(desk, "Private")
    with owner.begin() as c:
        c.execute(text("""INSERT INTO ai_setting (organization_id, provider, model, use_for_extraction, use_for_summaries)
                          VALUES (:o, 'sarvam', 'sarvam-105b', false, false)
                          ON CONFLICT (organization_id) DO UPDATE SET provider = 'sarvam', use_for_extraction = false, use_for_summaries = false"""),
                  {"o": org_a["org_id"]})
    r = desk.post(f"/api/v1/tenders/{t['tender_id']}/chat", json={"question": "What is the EMD?"})
    assert r.status_code == 409 and "switched off" in r.json()["title"]


def test_a_folder_upload_is_sorted_and_gathered_for_a_tender(app, org_a):
    desk = login(app, org_a["users"]["desk"])
    t = new_tender(desk, "Folder")
    tid = t["tender_id"]
    up = lambda name, folder, tag: desk.post("/api/v1/company/documents", files={"file": (name, pdf_bytes(tag), "application/pdf")},  # noqa: E731
                                              data={"folder": folder, "tender_id": tid})
    a = up("Balance Sheet FY24.pdf", "Company docs/Financials/2023-24/Balance Sheet FY24.pdf", "fy24" + str(time.time()))
    b = up("scan001.pdf", "Company docs/ISO Certificates/scan001.pdf", "iso" + str(time.time()))
    assert a.status_code == 201 and a.json()["category"] == "financial" and a.json()["folder"] == "Company docs/Financials/2023-24"
    assert b.json()["category"] == "certifications"
    again = up("Balance Sheet FY24 copy.pdf", "x/Balance Sheet FY24 copy.pdf", "fy24-dup")
    assert again.status_code in (200, 201)
    lib = desk.get(f"/api/v1/tenders/{tid}/library").json()
    assert {x["category"] for x in lib} >= {"financial", "certifications"}
    vid = b.json()["document_version_id"]
    assert desk.post(f"/api/v1/company/documents/{vid}/category", json={"category": "legal"}).status_code == 200
    row = next(x for x in desk.get("/api/v1/company/documents").json() if x["document_version_id"] == vid)
    assert row["category"] == "legal" and row["category_source"] == "user" and tid in row["tender_ids"]
    assert desk.post(f"/api/v1/tenders/{tid}/library", json={"document_version_ids": [vid], "linked": False}).json()["changed"] == 1
    assert vid not in {x["document_version_id"] for x in desk.get(f"/api/v1/tenders/{tid}/library").json()}


@pytest.mark.parametrize("name,folder,text,expected", [
    ("Balance Sheet FY24.pdf", None, "", "financial"),
    ("scan001.pdf", "Docs/ISO Certificates", "", "certifications"),
    ("doc.pdf", "Docs/Misc", "Certificate of Incorporation under the Companies Act CIN U72200", "registration"),
    ("PO_SBI_2023.pdf", "Experience", "", "experience"),
    ("MAF Oracle.pdf", None, "", "oem"),
    ("Undertaking non blacklisting.pdf", None, "", "legal"),
    ("John CV.pdf", "Team", "", "people"),
    ("random.pdf", None, "", "other"),
])
def test_categories_by_rules(name, folder, text, expected):
    assert sorting.classify(name, folder, text)[0] == expected


def test_expiry_date_is_found_near_its_words():
    from datetime import date
    assert sorting.valid_to("This certificate is valid until 14/03/2027 subject to audits") == date(2027, 3, 14)
    assert sorting.valid_to("Date of issue 01-04-2024. Expiry date: 31st March 2027") == date(2027, 3, 31)
    assert sorting.valid_to("Issued on 12.05.2024 at Mumbai") is None
