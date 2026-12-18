# ADR-009: Local LLM through an OpenAI-compatible adapter

- **Status:** Proposed
- **Validation status:** Provisional; E-03 run 3 Nov 2026 (experiments/reports/E-03.md); E-04 blocked on labels
- **Date:** 2 November 2026
- **Supersedes:** None

## Context

RTX 4050 with 6 GB VRAM is the only confirmed GPU.

## Problem

Model and runtime.

## Options

- Ollama
- llama.cpp server
- vLLM
- Paid API

## Decision

Adapter with Ollama in development. Development model: Gemma 4 E4B (fits 6 GB, 83 tokens/s, full RFP about 21 minutes projected); second candidate Granite 4.1 8B; Qwen 3.5 9B kept for a 12-16 GB GPU test; Phi-4 mini dropped (empty output, one 900 s timeout).

## Rationale

Swap without code changes; works on Windows, Linux and Mac.

## Trade-offs

Speed is adequate on 6 GB only for models that fit entirely; 35-58% of model quotes failed verbatim checks, and temperature 0 was not deterministic. Accuracy unknown until E-04.

## Consequences

If E-03 fails, hardware or scope must change.
