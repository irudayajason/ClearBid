# ADR-008: Explicit state machines instead of a workflow engine

- **Status:** Proposed
- **Validation status:** Not applicable
- **Date:** 2 November 2026
- **Supersedes:** None

## Context

R1 workflow is manual.

## Problem

Workflow technology.

## Options

- Code state machines
- Temporal
- Camunda

## Decision

State tables and guards in the workflow module.

## Rationale

Small state space; auditable; easy to test.

## Trade-offs

Long-running orchestration is hand-built.

## Consequences

Reconsider if R2 needs configurable routing or many timers.
