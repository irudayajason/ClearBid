# ADR-007: Page-level OCR routing with RapidOCR and Tesseract

- **Status:** Proposed
- **Validation status:** Provisional; E-02 run 3 Nov 2026 (experiments/reports/E-02.md); pass criterion not met (6 of 7 key fields); Tesseract not yet run
- **Date:** 2 November 2026
- **Supersedes:** None

## Context

GEM-SIDBI has no text layer.

## Problem

Text recovery.

## Options

- RapidOCR
- Tesseract
- PaddleOCR
- Vision model

## Decision

Triage per page; RapidOCR applied directly to pages without a text layer; Tesseract as second opinion on low-confidence lines (not yet measured). Not Docling OCR mode, which scored 2 of 7 key fields against 6 of 7.

## Rationale

Apache-2.0, local, CPU-capable.

## Trade-offs

Numbers need extra verification.

## Consequences

OCR values get lower confidence.
