# Assumptions and Open Questions

## Assumptions

| ID | Assumption | If false | Owner |
|---|---|---|---|
| A-01 | A 13-week plan fits team availability | Reduce R1 by cut line | Jason |
| A-02 | Partners accept a laptop or small server locally | Revisit deployment | Mithun |
| A-03 | A machine can act as an always-on hub | Laptop hub during work hours | Mithun |
| A-04 | Stakeholder supplies more tenders | Team collects public tenders | Darshan |
| A-05 | The team has lawful access to samples | Replace samples | Nahyan |
| A-06 | Local-only is a preference, with optional approved cloud later | Cloud path removed | Jason |
| A-07 | Fixed roles match real organisations | Adjust matrix | Mithun |
| A-08 | English-only analysis is enough for R1 | Add language work | Nahyan |
| A-09 | Hub is reachable from all laptops by LAN or VPN | Add VPN instructions | Mithun |

## Open questions

| ID | Question | Blocks | Owner | Gate |
|---|---|---|---|---|
| O-01 | Who operates the product: partner, distributor, or both? | Tenancy, roles | Jason | 1 |
| O-02 | Which R1 scope is agreed? | Plan | Jason | 1 |
| O-03 | Which accuracy targets are accepted? | Release gates | Nahyan | 1 |
| O-04 | Which document prevails when GeM and RFP disagree? Is the MSE relaxation resolved by addendum? | Reconciliation guidance | Nahyan | 1 |
| O-05 | Can we get completed past bids and company document samples? | Ground truth | Nahyan | 1 |
| O-06 | Hub machine and deployment model? | Deployment | Mithun | 2 |
| O-07 | Real approval steps; is login mandatory? | Workflow | Mithun | 2 |
| O-08 | Is any cloud LLM allowed? | LLM path | Nahyan | 3 |
| O-09 | Which tender types matter first? | Dataset | Darshan | 1 |
| O-10 | How often are scanned tenders seen? | OCR depth | Darshan | 1 |
| O-11 | Retention rules? | Data policy | Mithun | 2 |
| O-12 | Exact hardware per team member? | Task allocation | Mithun | 1 |
| O-13 | Hours per week per person, and kickoff date? | Schedule | Jason | 1 |
| O-14 | Git host and CI? | Foundation | Mithun | 4 |
| O-15 | Who owns support after delivery? | Operations | Jason | 7 |
| O-16 | Does the source of "90 to 95% automation" exist? | SRS traceability | Jason | 1 |

## Gate status

| Gate | Name | Status | Unresolved |
|---|---|---|---|
| 1 | Requirements baseline | Open | O-01 to O-05, O-09, O-10, O-12, O-13, O-16 |
| 2 | Architecture baseline | Open | O-06, O-07, O-11 |
| 3 | Technology selection | Open, no benchmarks run | O-08, E-01 to E-07 |
| 4 | Contract and team boundary | Open | O-14 |
| 5 | Verification baseline | Open | Dataset |
| 6 | Implementation readiness | Open | Gates 1 to 5 |
| 7 | Release readiness | Not started | O-15 |

**No gate has been approved.**
