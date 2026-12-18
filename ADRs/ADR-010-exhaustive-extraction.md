# ADR-010: Exhaustive window pass for extraction; retrieval only for evidence

- **Status:** Proposed
- **Validation status:** Provisional; E-05 part 1 run 3 Nov 2026: top-10 retrieval reaches 30% of obligation sentences, exhaustive 100% (experiments/reports/E-05.md); part 2 needs labels
- **Date:** 2 November 2026
- **Supersedes:** None

## Context

Requirements hide outside expected sections.

## Problem

How to find all requirements.

## Options

- Exhaustive pass
- RAG-only
- Section-only

## Decision

Read every window; use retrieval for evidence lookup.

## Rationale

Retrieval cannot find what no query asks for.

## Trade-offs

Slower and more tokens.

## Consequences

Triage must stay fast with a cheaper first pass.
