# Running Tests

These commands define the expected repository interface. They will work once Phase 2 creates the code repository.

```bash
make test-unit
```

```bash
make test-contract
```

```bash
make test-integration
```

```bash
make test-e2e
```

```bash
make eval PACK=current SET=dev
```

```bash
make bench DOC=fixtures/pdf/rfp_full.pdf
```

```bash
make ci
```

**Record results** by updating `rtm/RTM.csv` through the CI job, never by hand. A run counts only if done on a clean checkout. AI metrics must store the run manifest and dataset version.

**Documentation checks work today:**

```bash
python tools/build_contracts.py
```

```bash
python tools/build_artifacts.py
```

```bash
python tools/build_work_packages.py
```

```bash
python tools/check_consistency.py
```
