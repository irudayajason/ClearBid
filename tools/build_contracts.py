"""Generates contracts/schemas/*.schema.json. Run from the repository root.

The schemas are the source of truth for the Team 1 / Team 2 boundary.
Changing this file changes a shared contract: follow contracts/VERSIONING.md.
"""
import json
from pathlib import Path

BASE = "https://tender-platform.local/contracts/v1/"
OUT = Path("contracts/schemas")
uuid = {"type": "string", "format": "uuid"}
ts = {"type": "string", "format": "date-time"}
sha = {"type": "string", "pattern": "^[a-f0-9]{64}$"}
ver = {"type": "string", "pattern": r"^\d+\.\d+\.\d+$"}
text = {"type": "string", "minLength": 1}
conf = {"type": "number", "minimum": 0, "maximum": 1}
bbox = {"type": "array", "items": {"type": "number"}, "minItems": 4, "maxItems": 4,
        "description": "x0, y0, x1, y1 in PDF points, origin top-left"}


def enum(*v):
    return {"type": "string", "enum": list(v)}


def obj(req, props, **kw):
    return {"type": "object", "additionalProperties": False, "required": req, "properties": props, **kw}


def ref(n):
    return {"$ref": f"{n}.schema.json"}


def arr(i, **kw):
    return {"type": "array", "items": i, **kw}


def nul(s):
    return {"anyOf": [s, {"type": "null"}]}


CATEGORY = enum("metadata", "eligibility", "emd", "bom", "scope", "technical", "commercial",
                "proof", "submission", "scoring", "legal", "other")
REVIEW = enum("pending", "approved", "corrected", "rejected")
STATUS = enum("compliant", "partially_compliant", "non_compliant", "insufficient_evidence", "not_applicable")
DOC_TYPE = enum("bid_document", "rfp", "annexure", "prebid_reply", "corrigendum", "commercial_template",
                "product_document", "company_document", "oem_confirmation", "other")
JOB_TYPE = enum("parse_document", "extract_requirements", "reconcile_requirements", "assess_eligibility",
                "index_documents", "map_compliance", "generate_checklist", "evaluate_pack",       # evaluate_pack: 1.13.0, D-014
                "triage_document")                                                          # 1.14.0, D-016
JOB_STATE = enum("queued", "leased", "running", "succeeded", "failed", "cancelled")

S = {}
S["evidence-reference"] = obj(
    ["document_version_id", "page", "quote", "verification"],
    {"document_version_id": uuid, "page": {"type": "integer", "minimum": 1}, "bbox": nul(bbox),
     "block_id": nul(text), "table_id": nul(text), "row": nul({"type": "integer", "minimum": 0}),
     "quote": text, "verification": enum("verbatim", "normalized", "ocr_fuzzy", "human", "unverified"),
     "source_url": nul({"type": "string", "format": "uri"})})
S["document-metadata"] = obj(
    ["document_version_id", "document_id", "tender_id", "organization_id", "doc_type", "filename",
     "sha256", "mime_type", "size_bytes", "version_no", "uploaded_at"],
    {"document_version_id": uuid, "document_id": uuid, "tender_id": nul(uuid), "organization_id": uuid,
     "doc_type": DOC_TYPE, "filename": text, "sha256": sha, "mime_type": text,
     "size_bytes": {"type": "integer", "minimum": 1}, "version_no": {"type": "integer", "minimum": 1},
     "supersedes_version_id": nul(uuid), "effective_at": nul(ts), "source_url": nul({"type": "string"}),
     "uploaded_at": ts})
S["tender"] = obj(
    ["tender_id", "organization_id", "title", "state", "created_at"],
    {"tender_id": uuid, "organization_id": uuid, "reference": nul({"type": "string"}), "title": text,
     "buyer": nul({"type": "string"}), "portal": enum("gem", "buyer_site", "other"),
     "state": enum("draft", "processing", "analysis_ready", "go_no_go_pending", "no_go", "in_preparation",
                   "final_review", "ready_to_submit", "submitted", "won", "lost", "withdrawn", "cancelled"),
     "prebid_at": nul(ts), "submission_at": nul(ts), "opening_at": nul(ts), "created_at": ts,
     "archived_at": nul(ts)})                                                      # 1.6.0, D-006
S["processing-job"] = obj(
    ["job_id", "job_type", "organization_id", "tender_id", "state", "attempt", "input", "pack_version", "schema_version"],
    {"job_id": uuid, "job_type": JOB_TYPE, "organization_id": uuid, "tender_id": nul(uuid), "state": JOB_STATE,
     "attempt": {"type": "integer", "minimum": 1, "maximum": 3}, "idempotency_key": {"type": "string"},
     "input": obj([], {"document_version_ids": arr(uuid), "requirement_ids": arr(uuid),
                       "options": {"type": "object"}}),
     "pack_version": ver, "schema_version": ver, "lease_expires_at": nul(ts), "checkpoint": nul({"type": "object"})})
S["processing-status"] = obj(
    ["job_id", "state", "stage", "progress"],
    {"job_id": uuid, "state": JOB_STATE, "stage": text, "progress": {"type": "number", "minimum": 0, "maximum": 1},
     "message": nul({"type": "string"}), "worker_id": nul({"type": "string"}), "updated_at": ts,
     # 1.8.0 (D-008): what the job is for and how long it took. Set by the hub; workers do not send them.
     "job_type": JOB_TYPE, "document_version_ids": arr(uuid), "created_at": ts,
     "started_at": nul(ts), "finished_at": nul(ts)})
S["run-manifest"] = obj(
    ["run_id", "job_id", "started_at", "finished_at", "pack_version", "components", "hardware"],
    {"run_id": uuid, "job_id": uuid, "started_at": ts, "finished_at": ts, "pack_version": ver,
     "components": arr(obj(["role", "name", "version"], {"role": text, "name": text, "version": text,
                                                         "config_hash": nul({"type": "string"})})),
     "hardware": obj(["worker_id"], {"worker_id": text, "gpu": nul({"type": "string"}),
                                     "vram_mb": nul({"type": "integer"}), "ram_mb": nul({"type": "integer"})}),
     "metrics": {"type": "object"}})
block = obj(["block_id", "type", "page", "order", "text"],
            {"block_id": text, "type": enum("heading", "paragraph", "list_item", "caption", "formula", "form_field",
                                            "figure", "header", "footer"),
             "page": {"type": "integer", "minimum": 1}, "order": {"type": "integer", "minimum": 0}, "bbox": nul(bbox),
             "text": {"type": "string"}, "section_path": arr({"type": "string"}), "confidence": nul(conf)})
cell = obj(["row", "col", "text"], {"row": {"type": "integer", "minimum": 0}, "col": {"type": "integer", "minimum": 0},
                                    "rowspan": {"type": "integer", "minimum": 1}, "colspan": {"type": "integer", "minimum": 1},
                                    "text": {"type": "string"}, "page": {"type": "integer"}, "bbox": nul(bbox),
                                    "is_header": {"type": "boolean"}})
table = obj(["table_id", "pages", "n_rows", "n_cols", "cells"],
            {"table_id": text, "pages": arr({"type": "integer"}, minItems=1), "n_rows": {"type": "integer"},
             "n_cols": {"type": "integer"}, "cells": arr(cell), "continuation_confidence": nul(conf),
             "section_path": arr({"type": "string"})})
page = obj(["page", "width", "height", "text_source", "quality"],
           {"page": {"type": "integer", "minimum": 1}, "width": {"type": "number"}, "height": {"type": "number"},
            "rotation": {"type": "integer"}, "text_source": enum("native", "ocr", "vision", "none"),
            "quality": obj(["score", "flags"], {"score": conf, "flags": arr({"type": "string"})})})
S["canonical-document"] = obj(
    ["schema_version", "document_version_id", "sha256", "parser", "pages", "blocks", "tables", "coverage"],
    {"schema_version": ver, "document_version_id": uuid, "sha256": sha,
     "parser": obj(["name", "version"], {"name": text, "version": text, "config_hash": nul({"type": "string"})}),
     "pages": arr(page, minItems=1), "blocks": arr(block), "tables": arr(table),
     "cross_references": arr(obj(["from_block", "target_text"], {"from_block": text, "target_text": text,
                                                                  "resolved_block": nul({"type": "string"})})),
     "coverage": obj(["pages_total", "pages_ok", "failed_pages"],
                     {"pages_total": {"type": "integer"}, "pages_ok": {"type": "integer"},
                      "failed_pages": arr({"type": "integer"})})})
S["extracted-requirement"] = obj(
    ["requirement_id", "tender_id", "category", "text", "modality", "sources", "confidence", "review_status", "run_id"],
    {"requirement_id": uuid, "tender_id": uuid, "category": CATEGORY, "subcategory": nul({"type": "string"}),
     "attribute": nul({"type": "string"}), "text": text,
     "normalized": nul(obj(["operator"], {"operator": enum("eq", "gte", "lte", "gt", "lt", "between", "exists", "text"),
                                          "value": {}, "value_max": {}, "unit": nul({"type": "string"}),
                                          "date_anchor": nul({"type": "string"})})),
     "modality": enum("mandatory", "preferred", "informational", "unknown", "not_stated"),
     "disqualifying": {"type": "boolean"}, "marks": nul({"type": "number"}),
     "proof_required": arr({"type": "string"}), "response_scheme": nul({"type": "string"}),
     "order_key": nul({"type": "string"}), "sources": arr(ref("evidence-reference")),
     "confidence": conf, "needs_review": {"type": "boolean"}, "review_status": REVIEW, "run_id": uuid,
     "found_by": nul(arr(enum("rules", "model", "gem_fields"))),       # 1.5.0, D-005
     "amended_by": nul(arr(uuid))})                                     # 1.9.0, D-010: amendments that touch this item (hub sets it)
S["amendment"] = obj(                                                    # 1.9.0, D-010 (FR-22)
    ["amendment_id", "tender_id", "document_version_id", "kind", "refers_to", "amended_text", "sources", "confidence", "run_id"],
    {"amendment_id": uuid, "tender_id": uuid, "document_version_id": uuid, "serial": nul({"type": "string"}),
     "kind": enum("clause_change", "date_change", "other"),
     "refers_to": obj([], {"page": nul({"type": "integer", "minimum": 1}), "clause": nul({"type": "string"})}),
     "existing_text": nul({"type": "string"}), "amended_text": text,
     "normalized": nul(obj(["operator"], {"operator": enum("eq", "text"), "value": {}, "unit": nul({"type": "string"}),
                                          "field": nul(enum("submission_at", "opening_at", "prebid_at"))})),
     "sources": arr(ref("evidence-reference"), minItems=1), "confidence": conf, "run_id": uuid,
     "status": enum("open", "acknowledged"), "note": nul({"type": "string", "maxLength": 2000}),
     "row_version": {"type": "integer", "minimum": 1},
     "affected": arr(obj(["requirement_id", "basis", "score"], {"requirement_id": uuid,
                                                                "basis": enum("text", "clause", "page_text", "page"), "score": conf}))})
S["conflict-record"] = obj(
    ["conflict_id", "tender_id", "attribute", "severity", "values", "status"],
    {"conflict_id": uuid, "tender_id": uuid, "attribute": text, "severity": enum("critical", "major", "minor"),
     "values": arr(obj(["value", "source"], {"value": {}, "source": ref("evidence-reference")}), minItems=2),
     "status": enum("open", "resolved", "raised_prebid"), "resolution": nul({"type": "string"})})
S["checklist-item"] = obj(                                                  # 1.7.0, D-007 (FR-31, FR-32)
    ["checklist_item_id", "tender_id", "group", "name", "sources", "status", "run_id"],
    {"checklist_item_id": uuid, "tender_id": uuid, "group": enum("bid_documents", "eligibility_proof", "money"),
     "name": text, "serial": nul({"type": "string"}), "form_ref": nul({"type": "string"}),
     "for_requirement": nul({"type": "string"}), "sources": arr(ref("evidence-reference"), minItems=1),
     "status": enum("pending", "in_progress", "done", "not_applicable"), "owner": nul({"type": "string", "maxLength": 100}),
     "note": nul({"type": "string", "maxLength": 2000}), "order_key": nul({"type": "string"}),
     "needs_review": {"type": "boolean"}, "run_id": uuid, "row_version": {"type": "integer", "minimum": 1},
     "updated_at": nul(ts)})
S["compliance-result"] = obj(
    ["result_id", "requirement_id", "subject", "status", "evidence", "remark_draft", "confidence", "needs_review",
     "review_status", "run_id"],
    {"result_id": uuid, "requirement_id": uuid,
     "subject": obj(["type", "id"], {"type": enum("product", "solution", "company"), "id": uuid}),
     "status": STATUS, "response_code": nul({"type": "string"}), "evidence": arr(ref("evidence-reference")),
     "remark_draft": {"type": "string"}, "reasoning": nul({"type": "string"}), "confidence": conf,
     "needs_review": {"type": "boolean"}, "review_status": REVIEW, "run_id": uuid,
     # 1.11.0, D-012: the hub adds the reviewer's value, OEM sign-off (FR-37) and staleness (Document 07 section 7)
     "reviewed_value": nul(obj([], {"status": STATUS, "remark": {"type": "string", "maxLength": 2000}})),
     "oem_state": enum("none", "pending", "confirmed"), "oem_document_version_id": nul(uuid), "stale": {"type": "boolean"},
     "row_version": {"type": "integer", "minimum": 1}},
    **{"allOf": [{"if": {"properties": {"status": {"const": "compliant"}}},
                  "then": {"properties": {"evidence": {"minItems": 1}}}}]})
S["feedback-correction"] = obj(
    ["feedback_id", "organization_id", "target_type", "target_id", "action", "reason_code", "reviewer_id",
     "run_id", "created_at"],
    {"feedback_id": uuid, "organization_id": uuid,
     "target_type": enum("requirement", "compliance_result", "table", "conflict"), "target_id": uuid,
     "action": enum("approve", "correct", "reject", "add_missing"), "before": {}, "after": {},
     "reason_code": enum("none", "wrong_value", "wrong_category", "missed_item", "false_item", "bad_evidence",
                         "parse_error", "ocr_error", "other"),
     "comment": nul({"type": "string"}), "reviewer_id": uuid, "run_id": nul(uuid),
     "share_scope": enum("organization", "de_identified_global"), "created_at": ts})
S["error"] = obj(
    ["type", "title", "status", "code"],
    {"type": {"type": "string"}, "title": text, "status": {"type": "integer"}, "code": text,
     "detail": nul({"type": "string"}), "trace_id": nul({"type": "string"}), "retryable": {"type": "boolean"},
     "errors": arr({"type": "object"})},
    description="RFC 9457 problem document")
S["document-summary"] = obj(                                               # 1.14.0, D-016: the upload fast lane
    ["document_version_id", "pages_total", "pages_read", "type_basis", "facts", "ai_summary", "run_id"],
    {"document_version_id": uuid, "tender_id": nul(uuid), "pages_total": {"type": "integer", "minimum": 0},
     "pages_read": {"type": "integer", "minimum": 0},
     "detected_type": nul(DOC_TYPE), "type_basis": enum("rules", "model", "none"), "type_reason": nul({"type": "string", "maxLength": 300}),
     # Facts come from code, each with the page and the exact line it was read from. The hub fills empty tender fields only.
     "facts": arr(obj(["field", "label", "value", "page", "quote"],
                      {"field": enum("reference", "buyer", "title", "submission_at", "opening_at", "prebid_at", "emd_amount",
                                     "estimated_value", "contract_period", "quantity", "item_category"),
                       "label": text, "value": text, "normalized": nul({"type": "string"}), "page": {"type": "integer", "minimum": 1},
                       "quote": text})),
     # Written by a model, shown labelled as AI, never used for a decision or a count.
     "ai_summary": nul(obj(["text", "key_points", "provider", "model", "generated_at"],
                           {"text": {"type": "string", "minLength": 1, "maxLength": 1500},
                            "key_points": arr({"type": "string", "maxLength": 300}, maxItems=6),
                            "provider": text, "model": text, "generated_at": ts})),
     "ai_note": nul({"type": "string", "maxLength": 300}),
     "run_id": uuid})
S["job-result"] = obj(
    ["job_id", "attempt", "outcome", "manifest"],
    {"job_id": uuid, "attempt": {"type": "integer"}, "outcome": enum("succeeded", "failed"),
     "manifest": ref("run-manifest"), "canonical_document": ref("canonical-document"),
     "requirements": arr(ref("extracted-requirement")), "conflicts": arr(ref("conflict-record")),
     "checklist": arr(ref("checklist-item")),                                          # 1.7.0, D-007
     "amendments": arr(ref("amendment")),                                              # 1.9.0, D-010
     "document_summary": ref("document-summary"),                                     # 1.14.0, D-016
     "compliance_results": arr(ref("compliance-result")), "error": ref("error")})

OUT.mkdir(parents=True, exist_ok=True)
for name, sch in S.items():
    doc = {"$schema": "https://json-schema.org/draft/2020-12/schema", "$id": BASE + name + ".schema.json",
           "title": name, **sch}
    (OUT / f"{name}.schema.json").write_text(json.dumps(doc, indent=2), encoding="utf-8")
print(len(S), "schemas written")
