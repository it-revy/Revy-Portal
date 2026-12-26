# Phase 4 — Formal Start Authorization & Decision Gate

**Authorization Verdict:** **`PHASE4_BLOCKED_PENDING_BUSINESS_APPROVAL`**  
*(Do **not** commence Phase 4 application coding or database migrations until the required approvals and `WP-4.0` runtime `.env` credentials below are signed off.)*

---

## 1. Phase 3 Completion Summary

- Phase 3 implementation (`Workstreams A–H` plus schema-drift resolution revision `f5a6b7c8d9e0`) is verified locally and against isolated local PostgreSQL 18.6:
  - **ORM / Alembic Parity:** `71/71` PostgreSQL tables matching SQLAlchemy ORM `Base.metadata` (`f5a6b7c8d9e0 (head)`, 0 branches).
  - **PostgreSQL 18.6 Security & Backup Verification:** `42/42` PG tests passed; all `9` immutability/append-only triggers (`'O'`), `3` `SECURITY DEFINER` routines (`search_path` shadowing immune), `revy_migration_owner`/`revy_app_user` least-privilege grants across `71` tables, and `pg_dump`/`pg_restore` parity verified.
  - **Remaining Phase 3 External / Environment Gates:** Shared Neon (`ep-bold-mud-b5210bnt*`, PG `18.7`) is **verified** at `f5a6b7c8d9e0` (`71/71` tables owned by `revy_migration_owner`, `revy_app_user` grants, `9` triggers `'O'`, `3` `SECURITY DEFINER` routines), **but** `backend/.env` still uses `neondb_owner` and omits `MIGRATION_DATABASE_URL` (`Blocked` on runtime `.env` credentials). Chrome DevTools interactive E2E remains **`Not verified`** (`DevToolsActivePort ENOENT` re-confirmed `2026-12-05`).

## 2. Phase 4 Objective

Deliver post-Commercial operational execution modules (Laboratory/LIMS handoff, Product/Inventory Management, Consultancy milestone workflows, Statutory GST Billing/Payments, and Historical Reporting Snapshots) **only after** shared Neon cutover, interactive UI E2E completion, and formal business sign-off on gating policies `D-01` through `D-14`.

## 3. Approved Phase 4 Scope

- **Approved Implementation Scope:** **NONE** (`No Phase 4 functional or operational work package is currently approved for coding`).

## 4. Unapproved / Gated Candidate Scope

1. Operational Runtime `.env` Hardening (`revy_app_user` + `MIGRATION_DATABASE_URL` in `backend/.env` + Neon PITR backup), Interactive Browser E2E, & Pre-Existing Legacy Test Reconciliation (`WP-4.0`).
2. Phase 5B — Laboratory & LIMS Commercial Handoff (`WP-4.1`, gated on `D-01`, `D-03`, `D-06`).
3. Phase 5C — Product Orders & Inventory Management (`WP-4.2`, gated on `D-01`, `D-07`).
4. Consultancy Engagement Activation & Assignment (`WP-4.3`, gated on `D-02`).
5. Phase 5D — Commercial Billing, Statutory Tax Invoicing & Payments (`WP-4.4`, gated on `D-09`, `D-10`).
6. Cross-Module Hardening & Historical Revenue Snapshots (`WP-4.5`, gated on `D-11..D-14` reconciliation).

## 5. Decision Status Summary (`D-01` through `D-14`)

Full multi-attribute table recorded in [PHASE4_DEPENDENCY_REGISTER.md](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/docs/phase4/PHASE4_DEPENDENCY_REGISTER.md):
- **`D-01`, `D-02`, `D-03`, `D-06`, `D-07`, `D-09`, `D-10`:** Pending leadership/finance/lab policy approval & master datasets.
- **`D-04`, `D-05`, `D-08`:** Unassigned / absent from all repository decision registers (confirm N/A).
- **`D-11`, `D-12`:** Spec-vs-Code discrepancy flagged (`7`-stage live Opportunity pipeline & `P3-DEC-01..07` vs `.gsd/SPEC.md` `6`-stage proposal & `D-12.2` Manager sharing approval) — requires leadership ratification.
- **`D-13`, `D-14`:** Pending CFO / Head of Sales approval on historical revenue snapshot retention & Won/Lost reopening restatement rules.

## 6. Required Stakeholders & Approvals

- **Database Owner / Tech Lead:** Configure permanent `revy_app_user` (`DATABASE_URL`) and `revy_migration_owner` (`MIGRATION_DATABASE_URL`) credentials in `backend/.env` and verify Neon startup (`f5a6b7c8d9e0` already applied).
- **Managing Director / Head of Sales:** `D-01` (`PO Received` automation boundary), `D-02` (consultancy governance), `D-11`/`D-12` Spec-vs-Code reconciliation, `D-14` reopening policy.
- **R&D Head / Lab Admin:** `D-03` sample receipt protocol, `D-06` 3-tier lab approval & bench worksheet schemas.
- **Head of Commercial / Operations:** `D-07` canonical `ims_products` SKU Master & MOQ dataset.
- **CFO / Finance Controller:** `D-09`/`D-10` statutory tax invoicing series, HSN/SAC & UTR reconciliation rules; `D-13` snapshot & FX reporting policy.
- **QA Lead:** Interactive browser E2E (`Chrome DevTools`) & pre-existing legacy suite triage (`P4-OPS-04`).

## 7. Technical Dependencies

- `backend/.env` switched from `neondb_owner` to least-privilege `revy_app_user` (`DATABASE_URL`) + `revy_migration_owner` (`MIGRATION_DATABASE_URL` on direct non-pooler host), with Neon `f5a6b7c8d9e0` (`71/71` tables) runtime boot verified.
- Physical table isolation preserving `crm_proforma_invoices` immutability (`trg_pi_*`) completely separate from future `billing_*` tables.
- Interactive E2E verification harness (`Chrome DevTools` / Playwright) operational against isolated PG 18.6.

## 8. Phase 4 Entry Criteria

1. Phase 3 Closure Sign-off accepted ([PHASE3_FINAL_CLOSURE_AND_SIGNOFF.md](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/docs/phase3/PHASE3_FINAL_CLOSURE_AND_SIGNOFF.md)).
2. Target Phase 4 scope explicitly selected and signed off (`WP-4.0` minimum before any `WP-4.1..4.5`).
3. Relevant blocking decisions (`D-01..D-14`) approved or formally excluded from the authorized Phase 4 increment.
4. Written stakeholder authorization recorded below.

## 9. Phase 4 Exit Criteria *(For Authorized Increment Only)*

1. All authorized Phase 4 Alembic revisions verified upgrade/downgrade on isolated PostgreSQL (`0` ORM/Alembic schema drift).
2. Least-privilege `revy_app_user` ACLs, triggers, concurrency safety (`Barrier`), and backup/restore parity verified on PostgreSQL.
3. Zero regressions in Phase 3 security/commercial/RBAC/audit suites (`test_phase3_commercial_and_security.py`, `test_pg_fail_closed_and_isolation.py`, `test_pg_phase3_full_security_and_lifecycle.py`).
4. Clean frontend build (`0` lint errors) + interactive browser E2E evidence for all new UI flows.

## 10. Explicit Authorization Statement

```text
PHASE 4 START AUTHORIZATION STATUS: NOT GRANTED (APPROVAL PENDING)
- Code changes, migrations downstream of f5a6b7c8d9e0, and shared Neon modifications remain STRICTLY PROHIBITED.
- Stakeholder sign-off on Scope + Decisions D-01..D-14 + Neon Cutover Authorization is required prior to execution.
```
