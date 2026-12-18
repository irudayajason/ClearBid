"""Writes contract examples, taken from the Bank of Baroda sample, into contracts/examples/."""
import json
from pathlib import Path

O = "11111111-1111-4111-8111-111111111111"
T = "22222222-2222-4222-8222-222222222222"
V1 = "33333333-3333-4333-8333-333333333331"
V2 = "33333333-3333-4333-8333-333333333332"
RUN = "44444444-4444-4444-8444-444444444444"
JOB = "55555555-5555-4555-8555-555555555555"
RQ = "66666666-6666-4666-8666-666666666666"
HASH = "a" * 64
TS = "2026-07-01T10:00:00Z"
ev_gem = {"document_version_id": V1, "page": 1, "bbox": None, "block_id": "b-1-22", "table_id": None, "row": None,
          "quote": "MSE Relaxation for Years of Experience and Turnover No", "verification": "normalized", "source_url": None}
ev_rfp = {"document_version_id": V2, "page": 77, "bbox": [72.0, 410.0, 300.0, 470.0], "block_id": "b-77-9", "table_id": "t-elig",
          "row": 7, "quote": "average annual turnover of Rs. 12 Crore (MSE / Start-ups – Rs. 7.50 Crores)",
          "verification": "verbatim", "source_url": None}
req = {"requirement_id": RQ, "tender_id": T, "category": "eligibility", "subcategory": "financial", "attribute": "turnover.mse",
       "text": "The Bidder must have registered average annual turnover of Rs. 12 Crore (MSE / Start-ups – Rs. 7.50 Crores)",
       "normalized": {"operator": "gte", "value": 75000000, "value_max": None, "unit": "INR", "date_anchor": "FY 2022-23 to FY 2024-25"},
       "modality": "mandatory", "disqualifying": True, "marks": None, "proof_required": ["Audited financial statements", "CA certificate"],
       "response_scheme": "yes_no", "order_key": "B.1", "sources": [ev_rfp], "confidence": 0.92, "needs_review": True,
       "review_status": "pending", "run_id": RUN, "found_by": ["rules", "model"]}
conf = {"conflict_id": "77777777-7777-4777-8777-777777777777", "tender_id": T, "attribute": "turnover.mse", "severity": "critical",
        "values": [{"value": "No relaxation", "source": ev_gem}, {"value": "Rs 7.50 Crore", "source": ev_rfp}],
        "status": "open", "resolution": None}
chk = {"checklist_item_id": "cccccccc-cccc-4ccc-8ccc-cccccccccccc", "tender_id": T, "group": "bid_documents",
       "name": "Integrity pact", "serial": "16", "form_ref": "Annexure 20", "for_requirement": None,
       "sources": [{**ev_rfp, "page": 73, "table_id": "t-72-6", "row": 18, "block_id": None, "quote": "Integrity pact"}],
       "status": "in_progress", "owner": "Bid desk", "note": None, "order_key": "0073.0016", "needs_review": True, "run_id": RUN,
       "row_version": 2, "updated_at": TS}
comp = {"result_id": "88888888-8888-4888-8888-888888888888", "requirement_id": RQ,
        "subject": {"type": "company", "id": O}, "status": "insufficient_evidence", "response_code": None, "evidence": [],
        "remark_draft": "", "reasoning": "No audited statement found in selected documents", "confidence": 0.2,
        "needs_review": True, "review_status": "pending", "run_id": RUN}
job = {"job_id": JOB, "job_type": "parse_document", "organization_id": O, "tender_id": T, "state": "leased", "attempt": 1,
       "idempotency_key": "parse-" + V2, "input": {"document_version_ids": [V2], "requirement_ids": [], "options": {}},
       "pack_version": "0.1.0", "schema_version": "1.0.0", "lease_expires_at": TS, "checkpoint": None}
cdr = {"schema_version": "1.0.0", "document_version_id": V2, "sha256": HASH,
       "parser": {"name": "docling", "version": "2.145.0", "config_hash": None},
       "pages": [{"page": 27, "width": 612, "height": 792, "rotation": 0, "text_source": "native", "quality": {"score": 0.97, "flags": []}}],
       "blocks": [{"block_id": "b-27-1", "type": "heading", "page": 27, "order": 1, "bbox": None,
                   "text": "Table A - Technical and Functional Compliance Criteria", "section_path": ["2. Evaluation process"], "confidence": 0.9}],
       "tables": [{"table_id": "t-table-a", "pages": [27, 28], "n_rows": 2, "n_cols": 4,
                   "cells": [{"row": 0, "col": 0, "text": "Sr", "is_header": True},
                             {"row": 1, "col": 0, "text": "1", "page": 27},
                             {"row": 1, "col": 1, "text": "Does the solution support explicit, purpose-specific lawful consent capture prior to any personal data processing?", "page": 27}],
                   "continuation_confidence": 0.93, "section_path": ["2. Evaluation process"]}],
       "cross_references": [{"from_block": "b-27-1", "target_text": "Annexure 12", "resolved_block": None}],
       "coverage": {"pages_total": 214, "pages_ok": 214, "failed_pages": []}}
man = {"run_id": RUN, "job_id": JOB, "started_at": TS, "finished_at": TS, "pack_version": "0.1.0",
       "components": [{"role": "parser", "name": "docling", "version": "2.145.0", "config_hash": None}],
       "hardware": {"worker_id": "darshan-laptop", "gpu": "RTX 4050 Laptop", "vram_mb": 6141, "ram_mb": 15974}, "metrics": {}}
res = {"job_id": JOB, "attempt": 1, "outcome": "succeeded", "manifest": man, "canonical_document": cdr}
fb = {"feedback_id": "99999999-9999-4999-8999-999999999999", "organization_id": O, "target_type": "requirement", "target_id": RQ,
      "action": "correct", "before": {"value": 75000000}, "after": {"value": 75000000, "note": "Confirmed"}, "reason_code": "none",
      "comment": None, "reviewer_id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa", "run_id": RUN, "share_scope": "organization", "created_at": TS}
err = {"type": "https://tender-platform.local/errors/conflict-state", "title": "Critical conflict open", "status": 409,
       "code": "E_CONFLICT_STATE", "detail": "Resolve turnover.mse first", "trace_id": "abc", "retryable": False, "errors": []}
ten = {"tender_id": T, "organization_id": O, "reference": "GEM/2026/B/7721392", "title": "Enterprise Data Privacy Governance Platform",
       "buyer": "Bank of Baroda", "portal": "gem", "state": "analysis_ready", "prebid_at": "2026-07-06T09:30:00Z",
       "submission_at": "2026-07-20T09:30:00Z", "opening_at": "2026-07-20T10:00:00Z", "created_at": TS, "archived_at": None}
dm = {"document_version_id": V2, "document_id": "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb", "tender_id": T, "organization_id": O, "doc_type": "rfp",
      "filename": "RFP-DPDP-29-25.pdf", "sha256": HASH, "mime_type": "application/pdf", "size_bytes": 1971917, "version_no": 1,
      "supersedes_version_id": None, "effective_at": None, "source_url": None, "uploaded_at": TS}
st = {"job_id": JOB, "state": "running", "stage": "table_merge", "progress": 0.4, "message": None, "worker_id": "darshan-laptop", "updated_at": TS,
      "job_type": "parse_document", "document_version_ids": [V1], "created_at": TS, "started_at": TS, "finished_at": None}
V3 = "33333333-3333-4333-8333-333333333333"
amd = {"amendment_id": "dddddddd-dddd-4ddd-8ddd-dddddddddddd", "tender_id": T, "document_version_id": V3, "serial": "4",
       "kind": "clause_change", "refers_to": {"page": 77, "clause": "4.2"},
       "existing_text": "average annual turnover of Rs. 12 Crore (MSE / Start-ups - Rs. 7.50 Crores)",
       "amended_text": "average annual turnover of Rs. 10 Crore (MSE / Start-ups - Rs. 6 Crores)", "normalized": None,
       "sources": [{"document_version_id": V3, "page": 2, "bbox": [40.0, 300.0, 560.0, 340.0], "block_id": None, "table_id": "t-2-1", "row": 4,
                    "quote": "average annual turnover of Rs. 10 Crore (MSE / Start-ups - Rs. 6 Crores)", "verification": "verbatim", "source_url": None}],
       "confidence": 0.9, "run_id": RUN, "status": "open", "note": None, "row_version": 1,
       "affected": [{"requirement_id": RQ, "basis": "text", "score": 0.93}]}
dsum = {"document_version_id": V1, "tender_id": T, "pages_total": 6, "pages_read": 6, "detected_type": "bid_document",
        "type_basis": "rules", "type_reason": "GeM bid layout: 'Bid Number' and 'Bid End Date/Time' on page 1",
        "facts": [{"field": "reference", "label": "Bid Number", "value": "GEM/2026/B/7721392", "normalized": None, "page": 1,
                   "quote": "Bid Number: GEM/2026/B/7721392"},
                  {"field": "submission_at", "label": "Bid End Date/Time", "value": "20-07-2026 15:00:00", "normalized": "2026-07-20T15:00:00",
                   "page": 1, "quote": "Bid End Date/Time 20-07-2026 15:00:00"}],
        "ai_summary": {"text": "GeM bid by Bank of Baroda for an enterprise data privacy governance platform, with turnover and experience criteria.",
                       "key_points": ["Average turnover of Rs. 12 Crore (MSE Rs. 7.50 Crore)", "Pre-bid meeting before submission"],
                       "provider": "sarvam", "model": "sarvam-105b", "generated_at": TS},
        "ai_note": None, "run_id": RUN}
EX = {"document-summary": dsum, "amendment": amd, "evidence-reference": ev_rfp, "extracted-requirement": req, "conflict-record": conf, "checklist-item": chk, "compliance-result": comp, "processing-job": job,
      "canonical-document": cdr, "run-manifest": man, "job-result": res, "feedback-correction": fb, "error": err, "tender": ten,
      "document-metadata": dm, "processing-status": st}
Path("contracts/examples").mkdir(parents=True, exist_ok=True)
for k, v in EX.items():
    Path(f"contracts/examples/{k}.example.json").write_text(json.dumps(v, indent=2, ensure_ascii=False), encoding="utf-8")
print(len(EX), "examples")
