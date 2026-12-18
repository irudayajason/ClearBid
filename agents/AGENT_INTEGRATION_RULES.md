# Agent Integration Rules

1. The boundary between teams is `contracts/`. Use generated types; never hand-copy shapes.
2. Team 1 tests with the mock worker. Team 2 tests with the CLI and fake hub. Neither waits for the other.
3. Every result must validate against the schemas before leaving a worker and on arrival at the hub.
4. Handle unknown optional fields as VERSIONING.md describes.
5. Respect leases, heartbeats and idempotency. Never write directly to the database from a worker.
6. Contract change steps: propose in a pull request, update schema source, examples and changelog, run contract tests both sides, and get one approver from each team. Major changes also need an ADR.
7. Integrate at the milestones in Document 10, and do not save integration for the end.
8. Report contract defects rather than working around them locally.
9. Keep version compatibility: workers declare `schema_version`, and the hub refuses a mismatch with a clear error.
