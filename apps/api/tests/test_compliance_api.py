"""P5 (contract 1.11.0, decision D-012): evidence library, search, compliance mapping, review, OEM sign-off, scoring
(the RFP p.35 example) and exports (FR-14, FR-15, FR-26, FR-29, FR-30, FR-37, FR-40)."""
import copy
import io
import uuid

from sqlalchemy import text

from conftest import login, make_org, pdf_bytes, worker_client
from helpers import cdr, requirement, submit
from test_documents_and_audit import upload
from test_identity_and_isolation import new_tender

SHEET = ["The appliance ships with 32 GB RAM and 8 cores.", "Engine displacement 200 CC.",
         "Supports SAML 2.0 single sign-on with Active Directory."]


def library_cdr(vid):
    c = cdr(vid)
    c["pages"] = [{**c["pages"][0], "page": 1}]
    c["blocks"] = [{"block_id": f"b-1-{i}", "type": "paragraph", "page": 1, "order": i, "bbox": [40, 100 + 30 * i, 500, 120 + 30 * i],
                    "text": t, "section_path": [], "confidence": None} for i, t in enumerate(SHEET, 1)]
    c["tables"], c["cross_references"] = [], []
    c["coverage"] = {"pages_total": 1, "pages_ok": 1, "failed_pages": []}
    return c


def result(job, req_id, status, quote=None, ver="verbatim", vid=None):
    subj = job["input"]["options"]["subject"]
    ev = [{"document_version_id": vid, "page": 1, "bbox": None, "block_id": "b-1-1", "table_id": None, "row": None, "quote": quote,
           "verification": ver, "source_url": None}] if quote else []
    return {"result_id": str(uuid.uuid4()), "requirement_id": req_id, "subject": {"type": subj["type"], "id": subj["id"]}, "status": status,
            "response_code": {"compliant": "C", "non_compliant": "NC"}.get(status), "evidence": ev,
            "remark_draft": "Complied. Datasheet page 1." if status == "compliant" else "", "reasoning": "test", "confidence": 0.8,
            "needs_review": True, "review_status": "pending", "run_id": str(uuid.uuid4())}


def lease_mapping(app, org):
    w = worker_client(app, org["worker_token"])
    r = w.post("/api/v1/worker/jobs/lease", json={"worker_id": "t", "capabilities": ["map_compliance"]})
    assert r.status_code == 200, r.status_code
    return w, r.json()


def post_result(w, job, results):
    from worker.hub_http import HttpHub
    import time
    body = HttpHub("http://x", "t").build_result(job["job_id"], job["attempt"], "succeeded", {"compliance_results": results}, None,
                                                 {"worker_id": "w", "started_at": time.time(), "finished_at": time.time()})
    return w.post(f"/api/v1/worker/jobs/{job['job_id']}/result", json=body)


def test_company_mapping_limits_candidates_to_tender_evidence(app, owner):
    org = make_org(owner, {"desk": ["bid_desk"]}, worker_caps=("parse_document", "map_compliance"))
    desk = login(app, org["users"]["desk"])
    tid = new_tender(desk)["tender_id"]
    base = f"/api/v1/tenders/{tid}"
    for linked in (False, True):
        label = "linked" if linked else "unrelated"
        up = desk.post("/api/v1/company/documents", files={"file": (f"{label}.pdf", pdf_bytes(label), "application/pdf")},
                       data={"tender_id": tid} if linked else {})
        assert up.status_code == 201
        vid = up.json()["document_version_id"]
        if linked:
            assert desk.get(base + "/library").json()[0]["read_status"] == "reading"
            assert desk.post(base + "/compliance-runs", json={"subject_type": "company"}).status_code == 409
            linked_vid = vid
        submit(app, org, {"canonical_document": library_cdr(vid)}, "parse_document")
    assert desk.get(base + "/library").json()[0]["read_status"] == "ready"
    vid = upload(desk, tid, pdf_bytes("mapped tender"), doc_type="rfp").json()["document_version_id"]
    req = requirement(tid, vid, "The appliance shall have at least 16 GB RAM", category="technical", modality="mandatory")
    submit(app, org, {"canonical_document": cdr(vid), "requirements": [req]}, "parse_document")
    assert desk.post(base + "/compliance-runs", json={"subject_type": "company"}).status_code == 202
    _, job = lease_mapping(app, org)
    assert job["input"]["document_version_ids"] == [linked_vid]


def test_library_mapping_review_oem_scoring_and_exports(app, owner, contracts):
    org = make_org(owner, {"desk": ["bid_desk"], "pre": ["presales"], "mgr": ["manager"], "viewer": ["viewer"]},
                   worker_caps=("parse_document", "map_compliance"))
    desk, pre, mgr, viewer = (login(app, org["users"][k]) for k in ("desk", "pre", "mgr", "viewer"))

    # Library: a product and its datasheet, read and indexed
    assert viewer.post("/api/v1/products", json={"name": "SecureVault"}).status_code == 403
    prod = pre.post("/api/v1/products", json={"name": "SecureVault", "oem": "Acme", "model": "SV-9"}).json()
    assert pre.post("/api/v1/products", json={"name": "securevault", "model": "sv-9"}).status_code == 409
    up = pre.post("/api/v1/company/documents", files={"file": ("sv9.pdf", pdf_bytes(f"{prod['product_id']}-ds"), "application/pdf")},
                  data={"doc_type": "product_document", "product_id": prod["product_id"]})
    assert up.status_code == 201 and up.json()["tender_id"] is None
    ds = up.json()["document_version_id"]
    tid = new_tender(desk)["tender_id"]
    assert desk.post(f"/api/v1/tenders/{tid}/compliance-runs", json={"subject_type": "product", "subject_id": prod["product_id"]}).status_code == 409
    submit(app, org, {"canonical_document": library_cdr(ds)}, "parse_document")
    lib = pre.get("/api/v1/company/documents").json()
    assert lib[0]["parsed"] and lib[0]["passages"] == 1 and lib[0]["product_id"] == prod["product_id"]
    hits = viewer.get("/api/v1/company/search", params={"q": "single sign-on"}).json()
    assert hits and hits[0]["document_version_id"] == ds and "<b>" in hits[0]["snippet"]

    # A tender with three technical requirements and a scoring rule
    vid = upload(desk, tid, pdf_bytes(f"{tid}-rfp"), doc_type="rfp").json()["document_version_id"]
    ram = requirement(tid, vid, "The appliance shall have at least 16 GB RAM", category="technical", modality="mandatory", order_key="0010.00001")
    sso = requirement(tid, vid, "The solution must support single sign-on", category="technical", modality="mandatory", order_key="0010.00002")
    eng = requirement(tid, vid, "Engine of minimum 2000 CC", category="technical", modality="mandatory", order_key="0010.00003")
    rule = requirement(tid, vid, "Commercial weight X is equal to 0.30", category="scoring", modality="informational", order_key="0035.00001")
    submit(app, org, {"canonical_document": cdr(vid), "requirements": [ram, sso, eng, rule]}, "parse_document")

    run = desk.post(f"/api/v1/tenders/{tid}/compliance-runs", json={"subject_type": "product", "subject_id": prod["product_id"]})
    assert run.status_code == 202 and run.json()["job_type"] == "map_compliance"
    w, job = lease_mapping(app, org)
    items = {i["requirement_id"]: i for i in job["input"]["options"]["items"]}
    assert desk.post(f"/api/v1/tenders/{tid}/compliance-runs", json={"subject_type": "product", "subject_id": prod["product_id"]}).json()["job_id"] == job["job_id"]
    assert set(items) == {ram["requirement_id"], sso["requirement_id"], eng["requirement_id"]}          # scoring is not mapped
    assert items[ram["requirement_id"]]["candidates"][0]["document_version_id"] == ds
    checkpoint = f"/api/v1/worker/jobs/{job['job_id']}/checkpoint"
    run = str(uuid.uuid4())
    # Simulate a checkpoint that crosses the per-request limit after several batches.
    row = {"quote": "evidence " * 62000}
    for rid in items:
        delta = {"_map_batch": {rid: row}, "_run_id": run, "_attempt": job["attempt"]}
        assert w.put(checkpoint, json=delta).status_code == 204
    stale = {**delta, "_attempt": 0}
    assert w.put(checkpoint, json=stale).status_code == 409
    with owner.connect() as c:
        saved = c.execute(text("SELECT checkpoint FROM job WHERE id = :i"), {"i": job["job_id"]}).scalar_one()
    assert saved.pop("_run_id") == run and saved == {rid: row for rid in items}
    bad = [result(job, ram["requirement_id"], "compliant", SHEET[0], ver="unverified", vid=ds)]
    assert post_result(w, job, bad).status_code == 422                                               # compliant needs a verified quote
    ok = [result(job, ram["requirement_id"], "compliant", SHEET[0], vid=ds), result(job, sso["requirement_id"], "insufficient_evidence"),
          result(job, eng["requirement_id"], "non_compliant", SHEET[1], vid=ds)]
    assert post_result(w, job, ok).status_code == 202
    got = {r["requirement_id"]: r for r in desk.get(f"/api/v1/tenders/{tid}/compliance-results").json()}
    assert all(contracts.errors("compliance-result", r) == [] for r in got.values())
    assert got[ram["requirement_id"]]["status"] == "compliant" and got[eng["requirement_id"]]["status"] == "non_compliant"

    # Review: only pre-sales and managers; corrections need a reason; compliant needs evidence
    r_ram, r_sso = got[ram["requirement_id"]], got[sso["requirement_id"]]
    rv = lambda c, r, body: c.post(f"/api/v1/compliance-results/{r['result_id']}/review", json=body, headers={"If-Match": str(r["row_version"])})  # noqa: E731
    assert rv(desk, r_ram, {"action": "approve"}).status_code == 403
    assert rv(pre, r_sso, {"action": "correct", "status": "compliant", "reason_code": "bad_evidence"}).status_code == 409
    assert rv(pre, r_sso, {"action": "correct", "remark": "Complied as given in brochure", "reason_code": "other"}).status_code == 201
    assert rv(pre, r_ram, {"action": "approve"}).status_code == 201
    assert rv(pre, r_ram, {"action": "approve"}).status_code == 409                                    # stale row version

    # OEM sign-off: requested, then confirmed with the OEM's reply attached to the tender
    oem = {"result_ids": [r_ram["result_id"]], "action": "confirm"}
    assert pre.post("/api/v1/compliance-results/oem", json={**oem, "action": "request"}).json()["oem_state"] == "pending"
    assert pre.post("/api/v1/compliance-results/oem", json=oem).status_code == 422
    reply = upload(desk, tid, pdf_bytes(f"{tid}-oem"), name="oem-reply.pdf", doc_type="oem_confirmation").json()["document_version_id"]
    assert pre.post("/api/v1/compliance-results/oem", json={**oem, "document_version_id": reply}).json()["oem_state"] == "confirmed"

    # A second mapping with the same answer keeps the approval and the OEM state
    desk.post(f"/api/v1/tenders/{tid}/compliance-runs", json={"subject_type": "product", "subject_id": prod["product_id"]})
    w, job2 = lease_mapping(app, org)
    again = [result(job2, ram["requirement_id"], "compliant", SHEET[0], vid=ds), result(job2, sso["requirement_id"], "insufficient_evidence"),
             result(job2, eng["requirement_id"], "non_compliant", SHEET[1], vid=ds)]
    assert post_result(w, job2, again).status_code == 202
    got = {r["requirement_id"]: r for r in desk.get(f"/api/v1/tenders/{tid}/compliance-results").json()}
    assert got[ram["requirement_id"]]["review_status"] == "approved" and got[ram["requirement_id"]]["oem_state"] == "confirmed"
    assert got[sso["requirement_id"]]["review_status"] == "corrected"          # same answer, same (no) quote: the correction carries over

    # Scoring: an unverified rule blocks it; the RFP p.35 example gives 83.3, 92.2, 97.3
    sc = {"method": "qcbs", "commercial_weight": 0.30, "rule_requirement_id": rule["requirement_id"], "ours": "AAA",
          "bidders": [{"name": "AAA", "technical": 75, "price": 120}, {"name": "BBB", "technical": 80, "price": 100},
                      {"name": "CCC", "technical": 90, "price": 110}]}
    assert desk.post(f"/api/v1/tenders/{tid}/score-scenarios", json=sc).status_code == 409
    q = next(x for x in desk.get(f"/api/v1/tenders/{tid}/reviews").json() if x["requirement_id"] == rule["requirement_id"])
    desk.post("/api/v1/reviews", json={"target_id": rule["requirement_id"], "action": "approve"}, headers={"If-Match": str(q["row_version"])})
    assert viewer.post(f"/api/v1/tenders/{tid}/score-scenarios", json=sc).status_code == 403
    s = desk.post(f"/api/v1/tenders/{tid}/score-scenarios", json=sc).json()
    assert [(b["name"], round(b["score"], 1), b["rank"]) for b in s["bidders"]] == [("AAA", 83.3, "H-3"), ("BBB", 92.2, "H-2"), ("CCC", 97.3, "H-1")]
    assert s["price_to_win"] is not None and s["price_to_win"] < 100                  # AAA needs a lower price than BBB's to rank first

    # Exports: the sheet in tender order with a warning for the brochure remark; JSON validated against the schemas
    from openpyxl import load_workbook
    assert viewer.post(f"/api/v1/tenders/{tid}/exports/compliance_xlsx").status_code == 403
    x = desk.post(f"/api/v1/tenders/{tid}/exports/compliance_xlsx")
    assert x.status_code == 200 and int(x.headers["x-export-rows"]) == 3 and int(x.headers["x-export-warnings"]) >= 2
    ws = load_workbook(io.BytesIO(x.content))["Compliance"]
    body = [[c.value for c in r] for r in ws.iter_rows(min_row=4)]
    assert [r[1] for r in body] == [ram["text"], sso["text"], eng["text"]] and body[0][4] == "Complied" and body[0][9] == "Reviewed"
    assert "brochure" in " ".join(str(c.value) for r in load_workbook(io.BytesIO(x.content))["Warnings"].iter_rows() for c in r)
    only = desk.post(f"/api/v1/tenders/{tid}/exports/compliance_xlsx?only_reviewed=true")
    assert int(only.headers["x-export-rows"]) == 2                                   # approved and corrected; the engine row is unreviewed
    d = desk.post(f"/api/v1/tenders/{tid}/exports/compliance_docx")
    from docx import Document
    assert len(Document(io.BytesIO(d.content)).tables[0].rows) == 4
    j = desk.post(f"/api/v1/tenders/{tid}/exports/json_bundle").json()
    assert len(j["compliance_results"]) == 3 and len(j["requirements"]) == 4 and j["tender"]["tender_id"] == tid
    with owner.begin() as c:
        n = c.execute(text("SELECT count(*) FROM audit_event WHERE action = 'export.create' AND entity_id = :t"), {"t": tid}).scalar()
    assert n == 4
