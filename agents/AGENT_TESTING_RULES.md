# Agent Testing Rules

1. Write or identify the test before implementing critical logic: money, dates, scoring, quotes, permissions, state machines, leases.
2. Each requirement has catalogue tests in `testing/TEST_CATALOGUE.md`. Implement those IDs and put the ID in the test name.
3. Include negative cases.
4. Never delete, skip or loosen a test to get a pass without human approval.
5. Run the relevant `make` targets from `testing/RUNNING_TESTS.md`, and report real output.
6. Do not call an LLM in unit tests. Use the fake client.
7. Any parser, prompt, rule, model or pack change needs AI regression, with results compared to the active pack.
8. Do not use the locked test set for tuning.
9. Do not add unverified AI output to fixtures or datasets.
10. State clearly what was not tested.
