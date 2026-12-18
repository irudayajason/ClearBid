# ADR-004: Python FastAPI backend and React TypeScript frontend

- **Status:** Proposed
- **Validation status:** Not applicable
- **Date:** 2 November 2026
- **Supersedes:** None

## Context

Team 2 uses Python and contracts use JSON Schema.

## Problem

Application stack.

## Options

- FastAPI + React
- Django + React
- Next.js full stack

## Decision

FastAPI, SQLAlchemy, React, Vite.

## Rationale

Shared Pydantic types and an evidence viewer needing rich client work.

## Trade-offs

No free admin site as in Django.

## Consequences

Build a small admin area.
