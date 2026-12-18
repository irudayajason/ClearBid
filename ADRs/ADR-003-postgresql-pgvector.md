# ADR-003: PostgreSQL with pgvector and full-text search

- **Status:** Proposed
- **Validation status:** Provisional; E-07 tests FTS quality
- **Date:** 2 November 2026
- **Supersedes:** None

## Context

SRS listed SQL Server Express as a candidate.

## Problem

Relational, search and vector needs for a small team.

## Options

- PostgreSQL + pgvector
- SQL Server Express
- SQLite
- Dedicated vector database

## Decision

PostgreSQL 18 and pgvector.

## Rationale

Open source, one store, RLS, transactions with metadata filters.

## Trade-offs

Search tuning is less rich than dedicated engines.

## Consequences

Retrieval stays behind an interface.
