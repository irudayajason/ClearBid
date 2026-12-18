"""Compliance sheet and structured exports (P5, FR-30, FR-40, decision D-012).

The sheet lists each requirement that has a compliance result, in tender order, with response code, remark, evidence
file and page. Unreviewed rows are kept but marked DRAFT (or left out with only_reviewed). Remarks are checked for
phrases evaluators reject, such as "as given in brochure": each one is a warning in the file and in X-Export-Warnings.
The JSON bundle holds the tender's contract objects and is validated against the published schemas before it leaves.
"""
import io
import re
from datetime import datetime, timezone

from .db import rows

BANNED = ["as given in brochure", "as per brochure", "refer brochure", "refer to brochure", "refer datasheet", "refer to datasheet",
          "as per datasheet", "noted", "will comply", "shall comply later", "as per oem", "to be confirmed", "tbd", "complied as per"]
COLUMNS = ["Sr", "Requirement", "Category", "Mandatory", "Response", "Remark", "Evidence file", "Page", "Evidence quote", "Review"]
CODE = {"compliant": "Complied", "partially_compliant": "Partly complied", "non_compliant": "Not complied",
        "insufficient_evidence": "No evidence", "not_applicable": "Not applicable"}


def sheet_rows(c, tender_id: str, only_reviewed: bool = False) -> list[dict]:
    rs = rows(c, """SELECT q.id AS requirement_id, q.text, q.category, q.modality, q.order_key, r.id AS result_id, r.status, r.remark,
                      r.review_status, r.reviewed_value, r.oem_state,
                      (SELECT e.page FROM evidence_ref e WHERE e.owner_type = 'compliance_result' AND e.owner_id = r.id ORDER BY e.id LIMIT 1) AS page,
                      (SELECT e.quote FROM evidence_ref e WHERE e.owner_type = 'compliance_result' AND e.owner_id = r.id ORDER BY e.id LIMIT 1) AS quote,
                      (SELECT v.filename FROM evidence_ref e JOIN document_version v ON v.id = e.document_version_id
                       WHERE e.owner_type = 'compliance_result' AND e.owner_id = r.id ORDER BY e.id LIMIT 1) AS file
                    FROM compliance_result r JOIN requirement q ON q.id = r.requirement_id
                    WHERE r.tender_id = :t AND NOT r.is_superseded AND NOT q.is_superseded AND r.review_status <> 'rejected'
                    ORDER BY q.order_key NULLS LAST, q.created_at, r.created_at""", t=tender_id)
    out = []
    for r in rs:
        reviewed = r["review_status"] in ("approved", "corrected")
        if only_reviewed and not reviewed:
            continue
        rv = r["reviewed_value"] or {}
        status = rv.get("status") or r["status"]
        out.append({"sr": len(out) + 1, "requirement_id": str(r["requirement_id"]), "result_id": str(r["result_id"]), "requirement": r["text"],
                    "category": r["category"], "mandatory": "Yes" if r["modality"] == "mandatory" else "No", "status": status,
                    "response": CODE.get(status, status), "remark": rv.get("remark") or r["remark"] or "", "file": r["file"] or "",
                    "page": r["page"], "quote": (r["quote"] or "")[:500], "review": "Reviewed" if reviewed else "DRAFT - not reviewed",
                    "oem": r["oem_state"]})
    return out


def warnings(rs: list[dict]) -> list[str]:
    out = []
    for r in rs:
        low = r["remark"].lower()
        for b in BANNED:
            if re.search(r"(?<![a-z])" + re.escape(b) + r"(?![a-z])", low):
                out.append(f"Row {r['sr']}: the remark says \"{b}\"; evaluators reject it. Quote the document and page instead.")
        if r["status"] == "compliant" and not r["quote"]:
            out.append(f"Row {r['sr']}: complied without an evidence quote.")
    drafts = sum(1 for r in rs if r["review"] != "Reviewed")
    if drafts:
        out.append(f"{drafts} row(s) are not reviewed and are marked DRAFT.")
    return out


def _values(r):
    return [r["sr"], r["requirement"], r["category"], r["mandatory"], r["response"], r["remark"], r["file"], r["page"], r["quote"], r["review"]]


def xlsx(tender: dict, rs: list[dict], warns: list[str]) -> bytes:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font
    wb = Workbook()
    ws = wb.active
    ws.title = "Compliance"
    ws.append([f"Compliance sheet: {tender['title']}" + ("  (DRAFT: contains unreviewed rows)" if any(r["review"] != "Reviewed" for r in rs) else "")])
    ws.append([f"Reference {tender.get('reference') or 'not stated'}; exported {datetime.now(timezone.utc).strftime('%d %b %Y %H:%M UTC')}"])
    ws.append(COLUMNS)
    for cell in ws[3]:
        cell.font = Font(bold=True)
    ws["A1"].font = Font(bold=True, size=13)
    for r in rs:
        ws.append(_values(r))
    for col, width in zip("ABCDEFGHIJ", (5, 60, 12, 10, 14, 40, 28, 6, 50, 18)):
        ws.column_dimensions[col].width = width
    for row in ws.iter_rows(min_row=4):
        for cell in row:
            cell.alignment = Alignment(wrap_text=True, vertical="top")
    w = wb.create_sheet("Warnings")
    w.append(["Warnings"])
    for x in warns or ["None"]:
        w.append([x])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def docx(tender: dict, rs: list[dict], warns: list[str]) -> bytes:
    from docx import Document
    d = Document()
    d.add_heading(f"Compliance sheet: {tender['title']}", level=1)
    d.add_paragraph(f"Reference {tender.get('reference') or 'not stated'}. Exported {datetime.now(timezone.utc).strftime('%d %b %Y %H:%M UTC')}.")
    if any(r["review"] != "Reviewed" for r in rs):
        d.add_paragraph("DRAFT: this sheet contains rows that have not been reviewed.")
    t = d.add_table(rows=1, cols=len(COLUMNS))
    t.style = "Table Grid"
    for i, h in enumerate(COLUMNS):
        t.rows[0].cells[i].text = h
    for r in rs:
        cells = t.add_row().cells
        for i, v in enumerate(_values(r)):
            cells[i].text = "" if v is None else str(v)
    if warns:
        d.add_heading("Warnings", level=2)
        for x in warns:
            d.add_paragraph(x, style="List Bullet")
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()
