"""Rows to contract payloads (tender, document-metadata, processing-job, processing-status)."""


def _iso(v):
    return v.isoformat().replace("+00:00", "Z") if v is not None else None


def tender(r: dict) -> dict:
    return {"tender_id": str(r["id"]), "organization_id": str(r["organization_id"]), "reference": r["reference"],
            "title": r["title"], "buyer": r["buyer"], "portal": r["portal"], "state": r["state"],
            "prebid_at": _iso(r["prebid_at"]), "submission_at": _iso(r["submission_at"]), "opening_at": _iso(r["opening_at"]),
            "created_at": _iso(r["created_at"]), "archived_at": _iso(r.get("archived_at"))}


def document_version(r: dict) -> dict:
    return {"document_version_id": str(r["id"]), "document_id": str(r["document_id"]),
            "tender_id": str(r["tender_id"]) if r["tender_id"] else None, "organization_id": str(r["organization_id"]),
            "doc_type": r["doc_type"], "filename": r["filename"], "sha256": r["sha256"], "mime_type": r["mime_type"],
            "size_bytes": r["size_bytes"], "version_no": r["version_no"],
            "supersedes_version_id": str(r["supersedes_version_id"]) if r["supersedes_version_id"] else None,
            "effective_at": _iso(r["effective_at"]), "source_url": r["source_url"], "uploaded_at": _iso(r["uploaded_at"])}


def job(r: dict) -> dict:
    return {"job_id": str(r["id"]), "job_type": r["job_type"], "organization_id": str(r["organization_id"]),
            "tender_id": str(r["tender_id"]) if r["tender_id"] else None, "state": r["state"], "attempt": r["attempt"],
            "idempotency_key": r["idempotency_key"], "input": r["input"], "pack_version": r["pack_version"],
            "schema_version": r["schema_version"], "lease_expires_at": _iso(r["lease_expires_at"]), "checkpoint": r["checkpoint"]}


def status(r: dict) -> dict:
    return {"job_id": str(r["id"]), "state": r["state"], "stage": r["stage"] or r["state"], "progress": float(r["progress"]),
            "message": r["message"], "worker_id": r["lease_owner"], "updated_at": _iso(r["updated_at"]),
            "job_type": r["job_type"], "document_version_ids": list((r["input"] or {}).get("document_version_ids") or []),
            "created_at": _iso(r["created_at"]), "started_at": _iso(r.get("started_at")), "finished_at": _iso(r.get("finished_at"))}
