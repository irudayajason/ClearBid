# Agent Development Rules

1. Work on one task ID at a time. State the requirement IDs it serves.
2. Change only allowed paths in the owner's work package.
3. Do not change `contracts/`, ADRs, numbered documents, migrations of another owner, or CI without human approval.
4. Do not add a dependency without checking its licence. AGPL, non-commercial or unclear licences are refused in runtime paths.
5. Do not change architecture to finish a task. If the design blocks you, stop and describe the problem.
6. Follow existing patterns. Keep modules behind their service interfaces.
7. Handle errors using stable codes from Document 06.
8. Never log document text, prices or secrets.
9. Never put secrets or client documents in git.
10. Never fabricate results, benchmarks or test output.
11. Keep diffs small and explain why, not only what.

**Stop and ask a human when:** a shared schema must change; a requirement seems wrong; security or permissions are affected; a test must be weakened; data could be lost; or two documents disagree.
