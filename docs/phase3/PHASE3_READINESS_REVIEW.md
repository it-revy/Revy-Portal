# PHASE 3: READINESS REVIEW, CONFLICT RECONCILIATION & EXECUTION BLOCKERS

**Document ID:** `PHASE3_READINESS_REVIEW.md`  
**Phase:** Phase 3 — Database Migrations Only (`P3-DEC-01`, `P3-DEC-02`, `P3-DEC-03` Option A APPROVED; Deployment Safety APPROVED)  
**Implementation Status:** **NOT STARTED — Held Pending 75-Pair Audit Evidence (`P3-T02`), Runtime Role Separation Review & Explicit Wave 1 Authorization**

---

## 1. Accepted Phase 3 Technical Corrections & Decisions

- **`P3-DEC-01` Option A (APPROVED):** Wave 1 DB migrations (`b1c2d3e4f5a6` → `e4f5a6b7c8d9`) + PG safety verification only; Waves 2–6 excluded.
- **`P3-DEC-02` Option A (APPROVED & Corrected):** Reuse existing non-production `DATABASE_URL` (`postgresql`, host `ep-bold-mud-b5210bnt-pooler.c-7.us-east-2.aws.neon.tech`, db `neondb`); dialect-safe isolated PG engine (`NullPool`, `connect_args={}`); strict OID + owner-verified ephemeral schema `test_p3_<hex_run_id>` (`CREATE SCHEMA` without `IF NOT EXISTS`); dual independent 10-case fail-closed target validation (`FAIL-CLOSED-01`).
- **`P3-DEC-03` Option A (APPROVED):** Conservative backfill limited to `(NULL, whitespace/empty, 'BREAKFAST')`, preserving `'PLATFORM'`, `'AUTH'`, `'LMS'`, `'IMS'`, `'FINANCE'`, `'HR'`, `'OTHER_APP'`, executing strictly before `trg_audit_logs_append_only`.
- **Reconciled Design & Trigger Authorization Security Review:**
  - **Historical PI Relationship:** `ON DELETE RESTRICT` on `crm_proforma_invoices.quotation_id`, `opportunity_id`, and `account_id` (preserving standalone legacy `quotation_id IS NULL` PIs & snapshot-based HTML rendering).
  - **State-Aware Quotation Trigger Authorization (`PHASE3_IMPLEMENTATION_PLAN.md` Sec. 3):** Requires strict **role separation** (`revy_migration_owner` table/function owner vs non-owner runtime `revy_app_user`), column-level `REVOKE UPDATE` on protected lifecycle/financial quotation columns, `REVOKE INSERT/UPDATE/DELETE` on PI tables, `SECURITY DEFINER` controlled functions (`fn_activate_quotation`, `fn_deactivate_quotation` with `REVOKE ALL FROM PUBLIC`, `GRANT EXECUTE ... TO revy_app_user`, locked `SET search_path = pg_catalog, <schema>`), `BEFORE UPDATE/DELETE` column freeze (`IS NOT DISTINCT FROM` + `current_user = 'revy_migration_owner'`), and secondary `DEFERRABLE INITIALLY DEFERRED` structural checks. **Explicit Unresolved Limit:** Deferred existence checks alone do **not** defeat spoofed manual PI + audit inserts if the runtime role owns the tables or holds direct `INSERT`+`UPDATE` privileges; connecting as a superuser or single-role table owner (`neondb_owner`) bypasses `REVOKE`/trigger `current_user` checks and can disable triggers unless a separate least-privilege `revy_app_user` runtime role is provisioned.
  - **Address Reconciliation Defaults:** `NOT_REVIEWED` (default), `PARTIALLY_RECONCILED`, `VERIFIED`; 100% legacy text preserved; zero automatic `'VERIFIED'` promotion.

---

## 2. Section A Documentation Reconciliation Log (APPLIED)

| Document & Exact Line(s) | Previous Conflicting Wording | Reconciled Wording Applied | Verification & Alignment |
|---|---|---|---|
| `docs/phase3/PHASE3_SCOPE.md:26` | `Address reconciliation columns (address_reconciliation_status VARCHAR(30) NOT NULL DEFAULT 'CLEAN', ...)` | `address_reconciliation_status VARCHAR(30) NOT NULL DEFAULT 'NOT_REVIEWED'` (`NOT_REVIEWED`, `PARTIALLY_RECONCILED`, `VERIFIED`; zero auto-`VERIFIED`) | Aligned with `P3-T01` & `MIG-01` |
| `docs/phase3/PHASE3_SCOPE.md:36` | `crm_proforma_invoices: alter quotation_id nullable (ON DELETE SET NULL), ...` | Nullable `quotation_id` with `ON DELETE RESTRICT` across `quotation_id`, `opportunity_id`, & `account_id` FKs (`LEGACY` `quotation_id IS NULL` preserved) | Aligned with `P3-T04` & `MIG-04` |
| `docs/phase2/PHASE2_DATABASE_ER_DESIGN.md:144,151` | `'CLEAN' \| 'CLEAN', 'NEEDS_RECONCILIATION', 'RECONCILED'`; `CHECK (... IN ('CLEAN', ...))` | `'NOT_REVIEWED' \| 'NOT_REVIEWED', 'PARTIALLY_RECONCILED', 'VERIFIED'`; `CHECK (... IN ('NOT_REVIEWED', 'PARTIALLY_RECONCILED', 'VERIFIED'))` | Aligned across ER & API docs |
| `docs/phase2/PHASE2_DATABASE_ER_DESIGN.md:200-201` | `FK -> crm_opportunity_quotations.id (ON DELETE SET NULL)` | `FK -> crm_opportunity_quotations.id (ON DELETE RESTRICT)` + explicit `opportunity_id` & `account_id` `ON DELETE RESTRICT` row | Aligned with `invoice_model.py` migration target |
| `docs/phase2/PHASE2_MIGRATION_PLAN.md:28-30,198` | `DEFAULT 'CLEAN'`; `ALTER COLUMN quotation_id DROP NOT NULL + FK ON DELETE SET NULL` | `DEFAULT 'NOT_REVIEWED'` (conservative backfill); `quotation_id`, `opportunity_id`, & `account_id` FKs `ON DELETE RESTRICT` (snapshot-rendered `LEGACY` PIs preserved) | Aligned with Migrations 1 & 4 SQL specs |
| `docs/phase2/PHASE2_API_CONTRACTS.md:67`, `PHASE2_DECISION_REGISTER.md:14,17`, `PHASE2_IMPLEMENTATION_PLAN.md:18,21` | `NEEDS_RECONCILIATION` / `RECONCILED`; `SET NULL` | `NOT_REVIEWED` / `PARTIALLY_RECONCILED` / `VERIFIED`; `ON DELETE RESTRICT` across `quotation_id`, `opportunity_id`, `account_id` | Zero residual Section A conflicts |

---

## 3. Audit Source-Evidence Status (`P3-T02` Hard Blocker)

- **Complete 75-Pair Artifact Completed ([PHASE3_AUDIT_SOURCE_EVIDENCE.md](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/docs/phase3/PHASE3_AUDIT_SOURCE_EVIDENCE.md)):** Every one of the **75** pairs in `verified_crm_audit_map` was traced directly to `backend/app/crm/*.py` (`0` missing action strings).
- **Root Cause of `60 / 75` Historical DB Proof Gap (`UNVERIFIED`):** `AuditService.log()` (`audit/service.py:37-40`, `repository.py:12-49`) persists **only** `recordId`/`target_record_id`/`orderId`/`requestId` into `target_record_id` (`15` pairs), while silently dropping all custom ID keys (`leadId`, `opportunity_id`, `quotation_id`, `milestone_id`, `proforma_invoice_id`, `settings_id`, `userId`, `catalogue_service._audit` `entity`/`entity_id`) for the remaining **60** pairs (`target_record_id = NULL` and no historical `entity_type` column). Under `P3-DEC-03` Option A (zero action-only inference), those 60 historical `'BREAKFAST'` mappings remain intentionally unclassified during Migration 2.
- **Migration 2 Communication Table Reference Reconciled:** Step 2B-1 SQL (`PHASE2_MIGRATION_PLAN.md:63`), `PHASE2_SECURITY_RBAC_DESIGN.md:64`, and `PHASE3_DEPENDENCY_MAP.md:28` have now been updated to canonical table **`lead_communications`** (`backend/app/crm/model.py:342`).

---

## 4. Exact Per-Migration Blockers (`P3-T01` – `P3-T04`)

| Migration Task | Exact Blockers Holding Execution Authorization |
|---|---|
| **All (`P3-T00-PRE`–`P3-T05-GATE`)** | 1. Separate explicit Wave 1 implementation authorization not yet granted.<br>2. All four migration scripts (`b1c2d3e4f5a6`–`e4f5a6b7c8d9`) remain planned only.<br>3. Deployment Safety Gate 9 requires verified PostgreSQL backup + WAL/PITR checkpoint `T0` & separate authorization before any non-test execution. |
| **`P3-T01` (`b1c2d3e4f5a6`)** | Explicit Wave 1 implementation authorization (`PHASE3_SCOPE.md` & `docs/phase2/` conflicts resolved to `'NOT_REVIEWED'`). |
| **`P3-T02` (`c2d3e4f5a6b7`)** | 1. Formal sign-off on [PHASE3_AUDIT_SOURCE_EVIDENCE.md](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/docs/phase3/PHASE3_AUDIT_SOURCE_EVIDENCE.md) (`75/75` source emitters, `15` `recordId`-proven incl. `lead_communications.id`, `60` `UNVERIFIED` / `NULL_RECORD_ID` preserved as `'BREAKFAST'` under `P3-DEC-03`).<br>2. `P3-T01` completion + explicit Wave 1 auth. |
| **`P3-T03` (`d3e4f5a6b7c8`)** | Blocked downstream of `P3-T01` & `P3-T02`. |
| **`P3-T04` (`e4f5a6b7c8d9`)** | Blocked downstream of `P3-T03`; explicit decision/provisioning required for separate `revy_migration_owner` vs non-owner `revy_app_user` runtime DB role (`neondb_owner` single-role bypass documented in `PHASE3_IMPLEMENTATION_PLAN.md` Sec. 3.4) + explicit Wave 1 auth (`ON DELETE RESTRICT` conflict resolved). |
