"""P4-04 (contract 1.9.0, decision D-010, FR-22): corrigendum amendments linked to the items they touch, date changes
applied by a person, and a new document version that supersedes the old one's items with a listed difference."""
import uuid

from sqlalchemy import text

from conftest import login, make_org, pdf_bytes
from helpers import cdr, ex, requirement, submit
from test_documents_and_audit import upload
from test_identity_and_isolation import new_tender

TURNOVER_12 = "The bidder should have average annual turnover of Rs. 12 Crore in the last three financial years"
TURNOVER_10 = "The bidder should have average annual turnover of Rs. 10 Crore in the last three financial years"
VALIDITY = "The bid shall remain valid for 90 days from the last date of submission"
SUPPORT = "The bidder shall provide on-site support for 2 years after go-live"


def amendment(tid, vid, kind="clause_change", **kw):
    a = ex("amendment")
    for k in ("status", "note", "row_version", "affected"):
        a.pop(k)
    a.update(amendment_id=str(uuid.uuid4()), tender_id=tid, document_version_id=vid, kind=kind, run_id=str(uuid.uuid4()), **kw)
    a["sources"] = [{**a["sources"][0], "document_version_id": vid, "quote": a["amended_text"]}]
    return a


def test_amendments_versions_and_date_change(app, owner, contracts):
    org = make_org(owner, {"desk": ["bid_desk"], "viewer": ["viewer"]})
    desk, viewer = login(app, org["users"]["desk"]), login(app, org["users"]["viewer"])
    tid = new_tender(desk)["tender_id"]
    v1 = upload(desk, tid, pdf_bytes(f"{tid}-rfp1"), doc_type="rfp").json()["document_version_id"]
    r12 = requirement(tid, v1, TURNOVER_12, page=77, subcategory="4 Eligibility > 4.2 Financial criteria")
    rval = requirement(tid, v1, VALIDITY, page=34, subcategory="6 Bid > 6.1 Validity")
    rsup = requirement(tid, v1, SUPPORT, page=50, subcategory="7 Support > 7.3 On-site support")
    submit(app, org, {"canonical_document": cdr(v1), "requirements": [r12, rval, rsup]}, "parse_document")

    corr = upload(desk, tid, pdf_bytes(f"{tid}-corr"), name="corrigendum-1.pdf", doc_type="corrigendum").json()["document_version_id"]
    a_text = amendment(tid, corr, existing_text=TURNOVER_12, amended_text=TURNOVER_10, refers_to={"page": 77, "clause": "4.2"})
    a_clause = amendment(tid, corr, existing_text=None, amended_text="The bidder shall provide on-site support for 3 years",
                         refers_to={"page": None, "clause": "7.3"})
    a_date = amendment(tid, corr, kind="date_change", existing_text=None,
                       amended_text="last date of bid submission is extended to 15.03.2026 at 3:00 PM", refers_to={"page": None, "clause": None},
                       normalized={"operator": "eq", "value": "2026-03-15T15:00:00", "unit": "IST", "field": "submission_at"})
    assert all(contracts.errors("amendment", a) == [] for a in (a_text, a_clause, a_date))
    submit(app, org, {"canonical_document": cdr(corr), "amendments": [a_text, a_clause, a_date]}, "parse_document")

    got = {a["amendment_id"]: a for a in desk.get(f"/api/v1/tenders/{tid}/amendments").json()}
    assert all(contracts.errors("amendment", a) == [] for a in got.values())
    assert [(l["requirement_id"], l["basis"]) for l in got[a_text["amendment_id"]]["affected"]][0] == (r12["requirement_id"], "text")
    assert [(l["requirement_id"], l["basis"]) for l in got[a_clause["amendment_id"]]["affected"]] == [(rsup["requirement_id"], "clause")]
    assert got[a_date["amendment_id"]]["affected"] == [] and all(a["status"] == "open" for a in got.values())
    reqs = {r["requirement_id"]: r for r in desk.get(f"/api/v1/tenders/{tid}/requirements").json()}
    assert reqs[r12["requirement_id"]]["amended_by"] == [a_text["amendment_id"]] and reqs[rval["requirement_id"]]["amended_by"] is None
    assert all(contracts.errors("extracted-requirement", r) == [] for r in reqs.values())

    url = f"/api/v1/amendments/{a_date['amendment_id']}/acknowledge"
    assert viewer.post(url, json={"status": "acknowledged"}).status_code == 403
    assert desk.post(f"/api/v1/amendments/{a_text['amendment_id']}/acknowledge", json={"apply_date": True}).status_code == 422
    r = desk.post(url, json={"status": "acknowledged", "note": "Portal shows the same date", "apply_date": True, "row_version": 1})
    assert r.status_code == 200 and r.json()["status"] == "acknowledged" and r.json()["row_version"] == 2
    assert desk.post(url, json={"status": "open", "row_version": 1}).status_code == 409
    assert desk.get(f"/api/v1/tenders/{tid}").json()["submission_at"] == "2026-03-15T09:30:00Z"     # 15:00 IST
    with owner.begin() as c:
        ev = c.execute(text("SELECT before, after FROM audit_event WHERE action = 'tender.date_change' AND entity_id = :t"), {"t": tid}).all()
    assert len(ev) == 1 and ev[0][0] == {"submission_at": None} and ev[0][1]["amendment_id"] == a_date["amendment_id"]

    # Version 2 of the RFP: v1's items are superseded, the difference is listed, amendments link to the new items
    v2 = upload(desk, tid, pdf_bytes(f"{tid}-rfp2"), doc_type="rfp", supersedes_version_id=v1).json()["document_version_id"]
    assert desk.get(f"/api/v1/document-versions/{v2}/changes").json()["counts"] == {"changed": 0, "added": 0, "removed": 3}
    n10 = requirement(tid, v2, TURNOVER_10, page=77, subcategory="4 Eligibility > 4.2 Financial criteria")
    nval = requirement(tid, v2, VALIDITY, page=34, subcategory="6 Bid > 6.1 Validity")
    nnew = requirement(tid, v2, "The bidder shall submit a data protection impact assessment", page=60, subcategory="8 Privacy")
    submit(app, org, {"canonical_document": cdr(v2), "requirements": [n10, nval, nnew]}, "parse_document")
    current = {r["requirement_id"] for r in desk.get(f"/api/v1/tenders/{tid}/requirements").json()}
    assert current == {n10["requirement_id"], nval["requirement_id"], nnew["requirement_id"]}
    d = desk.get(f"/api/v1/document-versions/{v2}/changes").json()
    assert d["counts"] == {"changed": 1, "added": 1, "removed": 1} and d["unchanged"] == 1
    assert d["changed"][0]["before"]["requirement_id"] == r12["requirement_id"] and d["removed"][0]["requirement_id"] == rsup["requirement_id"]
    assert desk.get(f"/api/v1/document-versions/{v1}/changes").status_code == 404           # first version
    with owner.begin() as c:
        sup = c.execute(text("SELECT count(*) FROM requirement WHERE tender_id = :t AND superseded_by_version = :v"), {"t": tid, "v": v2}).scalar()
    assert sup == 3                                                                          # flagged, not deleted
    got = {a["amendment_id"]: a for a in desk.get(f"/api/v1/tenders/{tid}/amendments").json()}
    assert [l["requirement_id"] for l in got[a_text["amendment_id"]]["affected"]][0] == n10["requirement_id"]
    assert got[a_clause["amendment_id"]]["affected"] == []                                   # clause 7.3 is gone from v2
