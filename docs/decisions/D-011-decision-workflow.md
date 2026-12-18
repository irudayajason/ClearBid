# D-011 Decision workflow: lifecycle, eligibility and go/no-go (P6a)

| Field | Value |
|---|---|
| Date | 30 Nov 2026 |
| Status | Accepted (built and tested) |
| Contract | 1.10.0 (minor): `GET /tenders/{id}/transitions`, `POST /tenders/{id}/transitions` (now implemented, If-Match required), `GET /tenders/{id}/eligibility`, `GET /tenders/{id}/brief`, `POST /tenders/{id}/decision` (now implemented), `GET`/`POST /company/evidence`, `POST /company/evidence/{id}`; component `CompanyEvidence`. No JSON Schema changed |
| Requirements | FR-18, FR-25, FR-26 (records part), FR-27, FR-28; Document 07 sections 4 and 8; ADR-008 |

## Problem

Tenders reached "Ready for review" and stopped. Nothing recorded who asked for a decision, who decided, on what facts, or whether the tender was then prepared, submitted, won or lost. The stakeholder's question "data not found" (R2 9:17) had no answer: no company facts existed to compare criteria with.

## Decision

1. **Lifecycle (Document 07 section 4) as a table of moves.** Each move has a permission and guards. A blocked move is listed with what blocks it.

   | Move | Who | Guard |
   |---|---|---|
   | analysis_ready → go_no_go_pending | tender.advance (Bid Desk, Manager) | A document has been read |
   | go_no_go_pending → in_preparation or no_go | decision.record (Manager), only through `POST /decision` | See 4 |
   | no_go → go_no_go_pending | decision.record | None |
   | in_preparation → final_review | tender.advance | Every checklist item done or not applicable (the waiver) |
   | final_review → ready_to_submit | bid.approve (Manager) | No unreviewed "may reject" item; no open critical conflict |
   | final_review → in_preparation | bid.approve | A reason |
   | ready_to_submit → submitted | tender.advance | The portal's submission reference |
   | submitted → won or lost; withdraw; cancel | tender.advance; withdraw is decision.record | A reason to withdraw or cancel |

   Moves need `If-Match` with the tender's row version. They are stored in `tender_transition` (append-only) and audited (`tender.transition`).
2. **Company evidence records (FR-26, records part).** A record is one fact with its validity:
   - turnover or net worth for a financial year (amount in rupees);
   - incorporation date; registrations; certificates with an end date;
   - purchase orders and completion certificates (amount, date, client);
   - staff count.

   Records are retired, never deleted, and every change is audited. Documents and products attached to records come with P5 (D-012).
3. **Eligibility by fixed rules (FR-27).**
   - Each eligibility requirement is matched to one check by its words: turnover, net worth, years in existence, certificates, past orders or staff.
   - Its threshold comes from the reviewer's corrected value, else the normalised value, else the money or years in the quote.
   - The result is met, not_met, data_not_found or needs_review, with a reason. Specific rules:
     - turnover is the average of the last N recorded years (the lowest with "each");
     - the MSE or start-up relaxation applies only when an MSE or start-up registration is recorded;
     - age is counted in full years on the submission date;
     - an expired certificate is not_met;
     - no orders at all is data_not_found;
     - orders that meet value and date still need a person to confirm "similar work".
   - A rejected requirement is skipped.
4. **Brief and decision (FR-28).** The brief lists:
   - blockers: open critical conflicts, mandatory criteria not met, a passed submission date;
   - gaps: mandatory criteria unknown, unread pages;
   - deadlines, review, checklist and amendment progress, and past decisions.

   Only a Manager records go or no-go, with a rationale.
   - A go is refused while a critical conflict is open (FR-25), with no override.
   - A go is refused while a mandatory criterion is not met or unknown, unless an override reason of at least 10 characters is given.

   The brief at that moment is stored as the decision's snapshot. Decisions are append-only (database trigger).
5. **Closed states** (won, lost, withdrawn, cancelled, no_go) are shown read-only. Write protection on closed tenders arrives with retention in P6b (D-013).

## Consequences and limits

- The eligibility rules cover the common Indian tender criteria. Anything else is needs_review, never met. Their accuracy is not measured; it needs labelled eligibility items (E-04 labels).
- `score_estimate` in the brief stays null until the scoring calculator (P5, D-012) has verified rules.
- The product table is created here because evidence records can name a product. Its API and UI come with P5.
