# ADR-014: One organisation per deployment with RLS from day one

- **Status:** Proposed
- **Validation status:** Not yet tested
- **Date:** 2 November 2026
- **Supersedes:** None

## Context

Customer model is unknown and client data must stay isolated.

## Problem

Tenancy.

## Options

- Shared multi-tenant
- One deployment per organisation
- No isolation

## Decision

Deploy per organisation; keep organization_id and RLS.

## Rationale

Strong isolation and a future path.

## Trade-offs

Each customer needs a deployment.

## Consequences

Distributor multi-partner use needs review (O-01).
