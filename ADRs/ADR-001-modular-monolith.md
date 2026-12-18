# ADR-001: Use a modular monolith

- **Status:** Proposed
- **Validation status:** Not applicable; reviewed by reasoning
- **Date:** 2 November 2026
- **Supersedes:** None

## Context

Four students must deliver a multi-module product in about 90 days.

## Problem

Service granularity.

## Options

- Microservices
- Modular monolith
- Plain monolith

## Decision

One deployable API with enforced module boundaries, plus separate workers.

## Rationale

Fewer moving parts, one transaction boundary and simple debugging. Heavy AI load is already isolated by workers.

## Trade-offs

Modules scale together.

## Consequences

Import-linter rules are mandatory. A module can be extracted later.
