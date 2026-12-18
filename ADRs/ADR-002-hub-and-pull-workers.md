# ADR-002: Hub system of record with pull-based workers

- **Status:** Proposed
- **Validation status:** Not yet tested; hub hardware unconfirmed
- **Date:** 2 November 2026
- **Supersedes:** None

## Context

Users are on separate laptops. GPU machines may sleep or leave. The stakeholder wants local operation.

## Problem

How to share authoritative data while using capable laptops for AI.

## Options

- Hub + pull workers
- Database per laptop with sync
- Hub runs everything
- Paid cloud

## Decision

One hub holds all data. Workers pull jobs over HTTPS.

## Rationale

Single source of truth; no inbound ports on laptops; jobs survive absence.

## Trade-offs

Hub is a single point of failure; laptop workers give uneven throughput.

## Consequences

Needs a hub machine, backups and worker tokens.
