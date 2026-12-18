# ADR-006: Docling as primary parser behind an adapter

- **Status:** Proposed
- **Validation status:** Provisional; E-01 run 3 Nov 2026 on one tender (experiments/reports/E-01.md); Gate 3 review pending
- **Date:** 2 November 2026
- **Supersedes:** None

## Context

Stakeholder suggested Docling. Tables decide success.

## Problem

Parser choice.

## Options

- Docling
- pdfplumber hybrid
- Marker
- MinerU
- PyMuPDF
- Unstructured

## Decision

Docling first for layout and tables, with a mandatory per-page coverage guard: if Docling recovers under 0.8 of a page's text-layer body words, merge pdfplumber text for that page and flag it. Docling OCR mode is not used.

## Rationale

MIT code, active, table support, DOCX support. Marker weights, MinerU and PyMuPDF have licence issues.

## Trade-offs

Measured: 0.16 s per page on the RTX 4050 (1.4 GB GPU memory), 5 to 28 s per page on CPU. Docling silently dropped body text on 5 of 214 RFP pages, including an eligibility clause (p. 80); pdfplumber lost the scoring-table marks. The guard costs one extra 0.3 s per page pass.

## Consequences

CDR normaliser isolates the choice.
