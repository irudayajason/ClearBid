# ADR-011: Hybrid retrieval with reranking

- **Status:** Proposed
- **Validation status:** Provisional; E-06 not run
- **Date:** 2 November 2026
- **Supersedes:** None

## Context

Evidence includes exact terms and paraphrase.

## Problem

Finding evidence.

## Options

- Vector only
- Keyword only
- Hybrid + rerank

## Decision

FTS + vector + RRF + cross-encoder.

## Rationale

Exact values and semantic matches both matter.

## Trade-offs

Added latency and a further model.

## Consequences

Rerank can be disabled on weak hardware.
