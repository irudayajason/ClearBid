# Risk Register

Probability and impact: L, M, H. Status: Open unless stated.

| ID | Type | Description | P | I | Mitigation | Owner | Status |
|---|---|---|---|---|---|---|---|
| R-01 | Technical | Local model on 6 GB VRAM cannot reach recall or time target | H | H | E-03, E-04; 12 GB+ path; more rules; approved-cloud option | Nahyan | Open |
| R-02 | Technical | Parser breaks tables, damaging compliance | M | H | E-01, validators, fallback parser, review flags | Darshan | Open |
| R-03 | Technical | Hallucinated content reaches users | M | H | Quote verification, abstention, review | Nahyan | Open |
| R-04 | Technical | Missed disqualifying condition | M | H | Exhaustive pass, coverage report, recall measurement | Nahyan | Open |
| R-05 | Technical | OCR corrupts numbers | M | H | Number check, low confidence, mandatory review | Darshan | Open |
| R-06 | Data | No ground truth or completed bids | H | H | Label supplied package; ask for past bids | Nahyan | Open |
| R-07 | Data | Sample bias, no goods tender | H | H | Collect 30 to 40 varied tenders from public portals | Darshan | Open |
| R-08 | Data | No product datasheets | M | M | Public datasheets for test; ask OEM contacts | Nahyan | Open |
| R-09 | Delivery | R1 too large for 90 days | H | H | Cut line, milestone reviews, early stakeholder scope call | Jason | Open |
| R-10 | Delivery | Student availability varies | M | M | Small tasks, mocks, documented handoffs | Mithun | Open |
| R-11 | Delivery | AI agents make inconsistent changes | M | M | Agent rules, contract tests, CI | Mithun | Open |
| R-12 | Delivery | Integration delayed | M | H | Milestones every two to three weeks | Mithun | Open |
| R-13 | Business | Customer is unclear | M | H | Decide at T-002 | Jason | Open |
| R-14 | Business | Reviewers distrust or skip tool | M | H | Fast evidence view, usability trials | Jason | Open |
| R-15 | Business | Company evidence not maintained | M | M | Low-effort upload, expiry alerts | Jason | Open |
| R-16 | Business | Source precedence wrong | M | H | Human resolution, stakeholder guidance | Nahyan | Open |
| R-17 | Operational | Hub failure or no always-on machine | M | H | Backups, restore drill, laptop hub fallback | Mithun | Open |
| R-18 | Operational | Laptop thermal throttling | M | M | Monitor throughput, overnight runs on power | Darshan | Open |
| R-19 | Operational | Handover after students leave | M | H | Runbooks, owner decision | Mithun | Open |
| R-20 | Security | Tender pricing leaks | L | H | Roles, encryption, audit | Mithun | Open |
| R-21 | Security | Malicious document or prompt injection | M | M | Sandboxing, data-only prompts, tests | Darshan | Open |
| R-22 | Legal | Licence violation | L | H | Licence scan, ADR review | Mithun | Open |
| R-23 | Legal | Confidential tenders in the dataset | M | M | Keep private, de-identify bidder names | Nahyan | Open |
| R-24 | Technical | Open-source dependency changes behaviour | M | M | Pinned versions, regression | Darshan | Open |
