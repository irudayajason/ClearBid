# ADR-005: Team boundary is the worker API and JSON Schemas

- **Status:** Proposed
- **Validation status:** Contracts generated and example-validated; not yet integration tested
- **Date:** 2 November 2026
- **Supersedes:** None

## Context

Teams must work independently.

## Problem

Coupling between platform and intelligence.

## Options

- Worker HTTP API
- Shared Python package calls
- Shared database

## Decision

Versioned HTTP and JSON Schemas; Team 2 ships a standalone CLI.

## Rationale

Either side can use mocks or fixtures.

## Trade-offs

Serialisation work and large payloads.

## Consequences

Contract changes follow VERSIONING.md.
