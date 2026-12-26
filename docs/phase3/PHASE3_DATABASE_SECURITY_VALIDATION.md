# Phase 3 — Database Security Validation Report (Triggers, Constraints & `SECURITY DEFINER`)

**Status Classification:**
- Local PostgreSQL 18.6 Security Controls (`f5a6b7c8d9e0`, `71/71` tables): **`VERIFIED_POSTGRESQL`**
- Shared Neon Provisioning / Execution: **`BLOCKED_SHARED_NEON`** (`REQUIRES_OWNER_APPROVAL`)

---

## 1. Security Control Matrix

| Control Domain | Objects Validated | Verification Method | Status |
| :--- | :--- | :--- | :--- |
| Audit & Commercial Immutability Triggers (`tgenabled = 'O'`) | All `9` triggers (`trg_audit_logs_*`, `trg_quotation_*`, `trg_pi_*`) | Positive + negative DML & deferred `COMMIT` probes on PG 18.6 | **`VERIFIED_POSTGRESQL`** |
| Referential Integrity (`ON DELETE RESTRICT`) | `fk_crm_pi_opportunity_restrict`, `fk_crm_pi_account_restrict` | Legacy PI parent delete SQL probes (`23001` / `23503`) on PG 18.6 | **`VERIFIED_POSTGRESQL`** |
| `SECURITY DEFINER` Lifecycle Routines | `fn_activate_quotation`, `fn_deactivate_quotation`, `fn_reconcile_deactivate_pi` | `pg_proc` ownership (`revy_migration_owner`), `prosecdef=true`, pinned `search_path`, `PUBLIC` revoke, dynamic `search_path` `evil_shadow_<hex>` spoofing test (`0` rows written to shadow schema) | **`VERIFIED_POSTGRESQL`** |
| Runtime `init_db()` & Revision Gate | `verify_alembic_schema()` as `revy_app_user`, `init_db()` | PG 18.6 test + live Uvicorn `:5000` startup check (`['f5a6b7c8d9e0']`) | **`VERIFIED_POSTGRESQL`** |
| Shared Neon Execution | `provision_db_roles.sql` on `ep-bold-mud-b5210bnt*` | Not executed under mandatory safety rules | **`BLOCKED_SHARED_NEON`** |

---

## 2. Verified Live PostgreSQL 18.6 Trigger Behavior (All 9 Enabled `'O'`)

| Trigger Name | Target Table | Allowed Path | Tamper Probe Blocked (`42501`) |
| :--- | :--- | :--- | :--- |
| `trg_audit_logs_append_only` | `audit_logs` | Non-protected `INSERT` as `revy_app_user` | `UPDATE`/`DELETE` even as `revy_migration_owner` |
| `trg_audit_logs_provenance` | `audit_logs` | `fn_activate_quotation` emits `CRM_QUOTATION_ACTIVATED` | Direct `revy_app_user` `INSERT` spoofing protected lifecycle actions |
| `trg_quotation_insert_guard` | `crm_opportunity_quotations` | Draft `INSERT` (`status='Draft'`, zero tax/discount, SQL `NULL` snapshots) | Direct `INSERT` with `status='Activated'` or non-zero tax/discount |
| `trg_quotation_immutable` | `crm_opportunity_quotations` | Updating Draft metadata fields | Draft tax edit; direct `status='Activated'`; `DELETE` on `Activated` quotation |
| `trg_quotation_item_immutable` | `crm_opportunity_quotation_items` | `INSERT` on `Draft` quotation | `INSERT` referencing `Activated` quotation |
| `trg_quotation_transition_integrity` | `crm_opportunity_quotations` | `fn_activate_quotation` / `fn_deactivate_quotation` transaction `COMMIT` | Privileged direct transition without matching `'ACTIVATION'` PI/audit or active PI remaining |
| `trg_pi_master_immutable` | `crm_proforma_invoices` | Deactivation via `fn_deactivate_quotation` / `fn_reconcile_deactivate_pi` | Direct `UPDATE pi_number` or `DELETE` even as `revy_migration_owner` |
| `trg_pi_revision_immutable` | `crm_proforma_invoice_revisions` | `INSERT` via `fn_activate_quotation` | Direct `UPDATE grand_total` |
| `trg_pi_item_immutable` | `crm_proforma_invoice_items` | `INSERT` via `fn_activate_quotation` | Direct `DELETE FROM crm_proforma_invoice_items` |
