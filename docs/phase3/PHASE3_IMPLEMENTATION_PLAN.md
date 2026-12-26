# PHASE 3: IMPLEMENTATION PLAN (AUTHORIZED WAVE 1 ONLY)

**Document ID:** `PHASE3_IMPLEMENTATION_PLAN.md`  
**Phase:** Phase 3 — Database Migrations Only (`P3-DEC-01`, `P3-DEC-02`, `P3-DEC-03` Option A APPROVED; Deployment Safety APPROVED)  
**Implementation Status:** **NOT STARTED — Held Pending 75-Pair Audit Evidence (`P3-T02`), Runtime Role Separation Review & Explicit Execution Authorization**

---

## 1. Scope Notice, Resolved Conflicts & Remaining Blockers

- Only **Wave 1 (`P3-T00-PRE`, `P3-T01` – `P3-T04`, `P3-T05-GATE`)** falls within Phase 3. Application source code, Waves 2–6, and production execution are out of scope.
- **Migration Files Status:** Verified `backend/migrations/versions/` contains up to `a4b5c6d7e8f9` only; none of `b1c2d3e4f5a6`, `c2d3e4f5a6b7`, `d3e4f5a6b7c8`, or `e4f5a6b7c8d9` exist yet (all four remain planned).
- **Section A Conflicts Resolved:** Reconciled across `PHASE3_SCOPE.md` and `docs/phase2/` (`PHASE2_DATABASE_ER_DESIGN.md`, `PHASE2_MIGRATION_PLAN.md`, `PHASE2_API_CONTRACTS.md`, `PHASE2_DECISION_REGISTER.md`, `PHASE2_IMPLEMENTATION_PLAN.md`): Accounts default strictly to `'NOT_REVIEWED'` (`NOT_REVIEWED`, `PARTIALLY_RECONCILED`, `VERIFIED`; never auto-`'VERIFIED'`), and `crm_proforma_invoices` enforces `ON DELETE RESTRICT` across `quotation_id`, `opportunity_id`, and `account_id` while keeping `quotation_id` nullable for standalone `'LEGACY'` PIs.
- **Hard Blocker on `P3-T02`:** Only **15** of 75 audit `(action, entity_type)` pairs have `file:line` & `recordId` evidence documented in `PHASE2_SECURITY_RBAC_DESIGN.md`; **60** pairs lack per-action source-evidence citations. **`P3-T02` stays blocked until all 75 pairs pass Section 4 evidence collection without inventing evidence.**

---

## 2. Ordered Phase 3 Tasks (`P3-T00-PRE`, `P3-T01` – `P3-T04`, `P3-T05-GATE`)

| Task ID | Feature | Planned Database Migration / Verification DDL | Planned Downgrade / Irreversibility | Preconditions / Blockers | Verification Tests (`DATABASE_URL` Isolated Schema) |
|---|---|---|---|---|---|
| **`P3-T00-PRE`** | Fail-Closed Guard, Schema Inspection & 75-Pair Audit Evidence | Verify `alembic current`/`heads` == `a4b5c6d7e8f9`; inspect schema & legacy row counts cleanly; populate 75-Pair Audit Source-Evidence Artifact (`backend/app/crm/*.py`, `audit/*`) | Read-only pre-flight (no DDL) | Authorization to begin pre-flight evidence collection | `FAIL-CLOSED-01` (10 cases, 0 DB connections), `ISOL-01` ownership/OID checks |
| **`P3-T01`** | Accounts Structured Addresses (`NOT_REVIEWED`), Legacy Preservation & Self-Parent Check | `b1c2d3e4f5a6` (`down_revision = 'a4b5c6d7e8f9'`): add Office/Billing/Shipping structured cols, `address_reconciliation_status VARCHAR(30) NOT NULL DEFAULT 'NOT_REVIEWED'`, notes/timestamps; preserve legacy address text 100%; conservative backfill (`'NOT_REVIEWED'` or `'PARTIALLY_RECONCILED'` only when non-ambiguous fields exist; zero auto-`'VERIFIED'`); `ck_accounts_no_self_parent`, `ck_accounts_addr_recon_status IN ('NOT_REVIEWED', 'PARTIALLY_RECONCILED', 'VERIFIED')` | Dev schema `downgrade()` drops checks/indexes/new cols (prod prohibited) | Explicit Wave 1 implementation auth | `MIG-01` |
| **`P3-T02`** | Verified Conservative Audit Classification & Append-Only Trigger | `c2d3e4f5a6b7` (`down_revision = 'b1c2d3e4f5a6'`): add `actor_user_id`, `entity_type`, `version_reference`, `reason`, `ix_audit_logs_application_ts`; Step 2B-1 NULL-`entity_type` `target_record_id` resolver + Step 2B-2 verified `(action, entity_type)` backfill strictly on eligible `(NULL, '', 'BREAKFAST')`; Step 2C `trg_audit_logs_append_only` (`prevent_audit_log_mutation()`) | Dev schema `downgrade()` drops trigger/fn/indexes/cols. *Prod CRM backfill requires PITR `T0`* | `P3-T01` + **Complete 75-Pair Audit Source-Evidence Artifact** (Hard Blocker for unverified 60 pairs) | `MIG-02` (`SEC-02B`, `SEC-03` 5 cases including `'PLATFORM'`..`'OTHER_APP'` preservation) |
| **`P3-T03`** | Quotation Version Lineage, Snapshots & Idempotency Schema | `d3e4f5a6b7c8` (`down_revision = 'c2d3e4f5a6b7'`): add `reference_name`, `parent_version_id`, `selected_address_type`, `address_snapshot`, `kind_attention_*`, `activated_*`, `deactivated_*`, `deactivation_reason`, `activation_idempotency_key`; quotation items `sr_no`, `notes`, `NUMERIC(18,4)` `quantity`; `uq_crm_opp_quotations_opp_rev`, `uq_crm_opp_one_active_quotation`, `uq_opp_quote_activation_idem` | Dev schema `downgrade()` reverts cols/indexes. *Precision narrowing (`NUMERIC` → `Integer`) is lossy* | `P3-T02` | `MIG-03` |
| **`P3-T04`** | Legacy PI (`ON DELETE RESTRICT`), `is_active DEFAULT false` & Controlled Trigger Auth | `e4f5a6b7c8d9` (`down_revision = 'd3e4f5a6b7c8'`): alter `crm_proforma_invoices.quotation_id` nullable with **`ON DELETE RESTRICT`**, alter `opportunity_id` & `account_id` FKs to **`ON DELETE RESTRICT`**; add `is_active DEFAULT false`, `lifecycle_origin`, `issued_at`, `deactivated_*`, revision snapshots; deterministic `'LEGACY'` + max-1 active backfill; partial UKs & checks; install DB functions (`fn_activate_quotation`, `fn_deactivate_quotation`) + triggers (`trg_pi_master_immutable`, `trg_pi_revision_immutable`, `trg_pi_item_immutable`, state-aware `trg_quotation_immutable` + deferred commit check `trg_quotation_transition_integrity`, `trg_quotation_item_immutable`) | Dev schema `downgrade()` drops triggers/fns/UKs/checks/cols & reverts FKs in ephemeral test schema only. *Prod requires PITR `T0`* | `P3-T03` + Trigger Authorization security review (Sec. 3) + Wave 1 auth | `MIG-04`, `DB-IMM-PI`, `DB-IMM-Q` (14 positive/negative trigger & spoof tests) |
| **`P3-T05-GATE`** | Safety Verification, Rollback, Cleanup & Compatibility Gate | Execute `a4b5c6d7e8f9` → `e4f5a6b7c8d9`, validate constraints/indexes/triggers, test dev `downgrade`, verify OID/owner-checked `DROP SCHEMA ... CASCADE`, document compatibility matrix & sanitized logs | Ephemeral `test_p3_<hex_run_id>` schema only | `P3-T01`–`P3-T04` | `ISOL-01`, `COMPAT-01` |

---

## 3. Controlled Quotation Trigger Authorization Architecture (Not Implemented)

### 3.1 Table & Function Ownership and Runtime Privilege Matrix

True database authorization requires separating object ownership (`revy_migration_owner`) from the non-owner runtime application role (`revy_app_user`). Because Neon single-role connections (`neondb_owner`) own the tables directly, Sections 3.1–3.4 specify the target least-privilege model alongside its explicit single-role/owner enforcement boundaries:

| Object | Type | Target Owner | Runtime Role (`revy_app_user`) Direct Privileges | Controlled Access Path & Rationale |
|---|---|---|---|---|
| `crm_opportunity_quotations` | Table | `revy_migration_owner` | `SELECT`, `INSERT`; column-restricted `UPDATE` on `Draft`-editable fields ONLY (`REVOKE UPDATE (status, is_active, activated_at, activated_by_id, activation_idempotency_key, deactivated_at, deactivated_by_id, deactivation_reason)`); `DELETE` revoked (`BEFORE DELETE` blocks non-`Draft` or all direct deletes per policy) | Protected lifecycle & activation columns cannot be updated directly by `revy_app_user`; state transitions execute only via `fn_activate_quotation` / `fn_deactivate_quotation` |
| `crm_opportunity_quotation_items` | Table | `revy_migration_owner` | `SELECT`, `INSERT`, `UPDATE`, `DELETE` (gated by `trg_quotation_item_immutable` checking parent `status = 'Draft'`) | Draft line-item authoring allowed; `Activated`/`Deactivated` mutations raise `42501` |
| `crm_proforma_invoices` | Table | `revy_migration_owner` | **`SELECT` ONLY** (`REVOKE INSERT, UPDATE, DELETE` from `revy_app_user`; legacy preview/creation flows use approved service procedures or controlled functions after Wave 4–6 refactor) | Prevents direct spoofing of fake `'ACTIVATION'` PI rows or unauthorized edits/deletes outside `fn_activate_quotation` / `fn_deactivate_quotation` |
| `crm_proforma_invoice_revisions` | Table | `revy_migration_owner` | **`SELECT` ONLY** (`REVOKE INSERT, UPDATE, DELETE` from `revy_app_user`; append-only `trg_pi_revision_immutable`) | Prevents forged PI revision rows alongside unauthorized quotation updates |
| `crm_proforma_invoice_items` | Table | `revy_migration_owner` | **`SELECT` ONLY** (`REVOKE INSERT, UPDATE, DELETE` from `revy_app_user`; append-only `trg_pi_item_immutable`) | Prevents forged PI item rows outside `fn_activate_quotation` |
| `audit_logs` | Table | `revy_migration_owner` | **`SELECT`**, narrow `INSERT` via app audit logger (or **`REVOKE INSERT`** for security-critical lifecycle actions if routed via `SECURITY DEFINER`); **`REVOKE UPDATE, DELETE`** + `trg_audit_logs_append_only` | **Critical caveat:** if `revy_app_user` retains direct `INSERT` on `audit_logs`, `audit_logs` row presence alone cannot prove authorized lifecycle execution unless coupled with revoked PI `INSERT` + `SECURITY DEFINER` caller identity (`current_user`) |
| `accounts` | Table | `revy_migration_owner` | `SELECT`, `INSERT`, `UPDATE` (no `DELETE` on accounts with PIs — `ON DELETE RESTRICT` from `crm_proforma_invoices.account_id`) | Protects structured/legacy addresses and historical PI FK integrity |
| `crm_opportunities` | Table | `revy_migration_owner` | `SELECT`, `INSERT`, `UPDATE` (no `DELETE` on opportunities with PIs — `ON DELETE RESTRICT` from `crm_proforma_invoices.opportunity_id`) | Protects commercial history and historical PI FK integrity |
| `fn_activate_quotation(...)` | Function (`SECURITY DEFINER`) | `revy_migration_owner` | `REVOKE ALL ON FUNCTION ... FROM PUBLIC`; `GRANT EXECUTE ... TO revy_app_user`; **`SET search_path = pg_catalog, <schema>`** | Executes `Draft -> Activated`, atomic PI + revision + item insert, and `CRM_QUOTATION_ACTIVATED` audit under `current_user = 'revy_migration_owner'` |
| `fn_deactivate_quotation(...)` | Function (`SECURITY DEFINER`) | `revy_migration_owner` | `REVOKE ALL ON FUNCTION ... FROM PUBLIC`; `GRANT EXECUTE ... TO revy_app_user`; **`SET search_path = pg_catalog, <schema>`** | Executes `Activated -> Deactivated` (deactivation metadata only), linked PI deactivation, and audit writes under `current_user = 'revy_migration_owner'` |
| `prevent_audit_log_mutation()` & `fn_trg_*` | Trigger Functions (`SECURITY INVOKER` or locked `search_path`) | `revy_migration_owner` | Not directly callable cleanly (`REVOKE EXECUTE FROM PUBLIC` where applicable; internal trigger invocation only) | `BEFORE`/`AFTER` triggers enforce structural immutability, `current_user` provenance, and commit-time consistency |

### 3.2 Why Deferred Existence Checks Alone Do NOT Prove Authorized Execution

- A `DEFERRABLE INITIALLY DEFERRED` constraint trigger (`trg_quotation_transition_integrity`) checks only **commit-time row existence** (`crm_proforma_invoices` + `audit_logs` rows present for `NEW.id`).
- **Critical Spoof Threat:** If a runtime role holds **both** direct `UPDATE` privilege on `crm_opportunity_quotations` (including `status`, `is_active`, `activated_at`, `activation_idempotency_key`) **and** direct `INSERT` privilege on `crm_proforma_invoices`, `crm_proforma_invoice_revisions`, and `audit_logs`, a rogue SQL caller in the same transaction could:
  1. Execute direct `UPDATE crm_opportunity_quotations SET status = 'Activated', is_active = true, ...`, AND
  2. Manually `INSERT` forged rows into `crm_proforma_invoices`, `crm_proforma_invoice_revisions`, and `audit_logs`, AND
  3. Commit cleanly past the deferred existence check!
- Therefore, **deferred existence checks are strictly secondary structural invariants — they do NOT prove authorized transition execution**. Proof of authorized execution rests on combining:
  1. **Least-privilege separation:** `revy_app_user` (non-owner) has **column-level `REVOKE UPDATE`** on protected lifecycle/financial quotation columns and **`REVOKE INSERT, UPDATE, DELETE`** on `crm_proforma_invoices`, `crm_proforma_invoice_revisions`, and `crm_proforma_invoice_items`.
  2. **`SECURITY DEFINER` Execution Gate:** `fn_activate_quotation` and `fn_deactivate_quotation` run as `revy_migration_owner`, and `trg_quotation_immutable` / `trg_pi_master_immutable` reject any `Draft -> Activated` or `Activated -> Deactivated` transition when `current_user <> 'revy_migration_owner'` (`SQLSTATE 42501`), **making bare SQL updates and manual PI+audit row spoofing both impossible for `revy_app_user`**.
  3. **Locked `search_path` Security:** Every `SECURITY DEFINER` function explicitly sets `SET search_path = pg_catalog, <schema>` (omitting `public` unless objects reside in `<schema>`), executes `REVOKE ALL FROM PUBLIC`, validates all parameters (`NULL` checks, quotation/opportunity UUID linkage, `FOR UPDATE` row locks), and avoids dynamic SQL to eliminate `search_path` shadowing or privilege escalation risks.

### 3.3 State-Aware Triggers & Deferred Commit Check (Defense-in-Depth Mechanics)

1. **`BEFORE UPDATE OR DELETE` (`trg_quotation_immutable`):**
   - When transition touches protected lifecycle columns (`status` leaving `'Draft'`, `is_active`, `activated_*`, `activation_idempotency_key`, `deactivated_*`, `deactivation_reason`) or modifies `crm_proforma_invoices` deactivation columns (`is_active: true -> false`), requires elevated context (`current_user = 'revy_migration_owner'` — strictly distinct from `revy_app_user`; no user-settable `SET LOCAL myapp.*` session GUC bypass).
   - `Draft -> Draft`: allows header/commercial/snapshot edits for Drafts (blocks rewriting `id`, `quotation_number`, `opportunity_id`, `revision_number`, `parent_version_id`, `created_at`, `created_by_id`).
   - `Draft -> Activated`: enforces `OLD.is_active = false`, `NEW.is_active = true`, `NEW.activated_at IS NOT NULL`, `NEW.activation_idempotency_key IS NOT NULL`, immutable identity/lineage columns.
   - `Activated -> Deactivated`: enforces `OLD.is_active = true`, `NEW.is_active = false`, `NEW.deactivated_at IS NOT NULL`, and **strict `IS NOT DISTINCT FROM`** on every non-deactivation column.
   - Rejects `Activated -> Activated`/`Draft`, all `Deactivated` edits/deletes, and non-`Draft` deletes with `SQLSTATE 42501`.
2. **`AFTER UPDATE` Deferred Constraint Trigger (`trg_quotation_transition_integrity`, `DEFERRABLE INITIALLY DEFERRED`):**
   - Structural backstop verifying at `COMMIT` time that every `Draft -> Activated` quote has matching `'ACTIVATION'` PI + audit rows and every `Activated -> Deactivated` quote has no remaining active PI and has `CRM_QUOTATION_DEACTIVATED` audit row.
3. **`crm_opportunity_quotation_items` (`trg_quotation_item_immutable`):**
   - `BEFORE INSERT OR UPDATE OR DELETE` permits changes **only** when parent `crm_opportunity_quotations.status = 'Draft'` (`42501` otherwise).

### 3.4 Unresolved Enforcement Limits Under Single-Role / Superuser / Table-Owner Connections

> [!CAUTION]
> **Explicit Security Limit (Single-Role Neon `neondb_owner` / Superuser Bypass):**
> - In any PostgreSQL environment where the application or caller connects as a **superuser** or directly as the **table/function owner** (such as the current single-role Neon dev `DATABASE_URL` connecting as `neondb_owner` before provisioning separate `revy_migration_owner` + non-owner `revy_app_user` roles):
>   1. **Table Owner Bypasses `REVOKE`:** PostgreSQL column/table `REVOKE` restrictions have zero effect on the table owner (`neondb_owner`) or a superuser.
>   2. **`current_user` Check Matches Owner:** When connected as the table owner, direct SQL shares `current_user = 'revy_migration_owner'`, so `trg_quotation_immutable` cannot distinguish direct SQL from `fn_activate_quotation`.
>   3. **Manual PI + Audit Row Spoof Passes Deferred Checks:** Because the table owner holds direct `INSERT` on `crm_proforma_invoices`, `crm_proforma_invoice_revisions`, and `audit_logs`, an owner/superuser can manually `UPDATE crm_opportunity_quotations` and manually `INSERT` matching PI + audit rows in one transaction to satisfy `trg_quotation_transition_integrity`.
>   4. **Trigger Disabling:** A superuser or table owner can execute `ALTER TABLE ... DISABLE TRIGGER ALL` or `DROP TRIGGER`.
> - **Binding Requirement for Non-Bypassable Enforcement:** DB-level trigger authorization becomes an enforceable security boundary **only** when migrations run as `revy_migration_owner` (DDL role) and runtime application connections authenticate exclusively as a separate non-superuser, non-owner `revy_app_user` role (with superuser/owner credentials excluded from app `.env`/secrets). In Phase 3 (`DB-IMM-Q`), this boundary is verified explicitly in an isolated schema using both `revy_app_user` (restricted role tests) and documented owner-mode residual risk.

---

## 4. Audit Source-Evidence Collection Template (Required Before `P3-T02`)

Every one of the **75** pairs must have a verified entry before `P3-T02` authorization (no missing evidence invented):

| Action | Entity Type | Source File | Line Number | Payload Keys (`target_info` / state) | `target_record_id` Population | Entity Proof Level | Classification Justification |
|---|---|---|---|---|---|---|---|
| e.g. `CRM_ACCOUNT_CREATED` | `ACCOUNT` | `backend/app/crm/service.py` | `1107` | `recordId`, `accountId`, `name`, `details` | Populated (`acc.id` via `recordId`) | `DB_FK_PROVEN` (`accounts.id`) | Verified call creating Account; `target_record_id` joins `accounts.id` |
| *(Remaining 60 pairs)* | *TBD per check* | *Must verify exact file* | *Exact line* | *Exact keys* | *`NULL` vs UUID* | *`PROVEN` / `NULL_RECORD_ID` / `UNSUPPORTED`* | *Explicit source proof; zero action-only inference* |
