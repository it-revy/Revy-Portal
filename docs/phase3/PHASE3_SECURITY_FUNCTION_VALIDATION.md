# Phase 3 — `SECURITY DEFINER` Function Security Validation

**Verification Classification:** **Verified by real PostgreSQL 18.6** (`test_pg_phase3_full_security_and_lifecycle.py::TestStage4SecurityDefinerValidation`).

## 1. Inspected Catalog & Hardening Properties (`pg_catalog.pg_proc`)

Queried directly from `pg_catalog.pg_proc` inside isolated `revy_migration_owner`-owned schema:

| Function Name | Owner (`proowner`) | `prosecdef` | Explicit Safe `search_path` (`proconfig`) | `PUBLIC` `EXECUTE` ACL | `revy_app_user` `EXECUTE` ACL | Dynamic `EXECUTE` SQL | Schema-Qualified References |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `fn_activate_quotation` | `revy_migration_owner` | `true` | `search_path=pg_catalog, "<schema>"` | `false` (Revoked) | `true` (Granted) | None | Verified via `pg_get_functiondef(oid)` |
| `fn_deactivate_quotation` | `revy_migration_owner` | `true` | `search_path=pg_catalog, "<schema>"` | `false` (Revoked) | `true` (Granted) | None | Verified via `pg_get_functiondef(oid)` |
| `fn_reconcile_deactivate_pi` | `revy_migration_owner` | `true` | `search_path=pg_catalog, "<schema>"` | `false` (Revoked) | `true` (Granted) | None | Verified via `pg_get_functiondef(oid)` |

## 2. Dynamic `search_path` Shadowing Attack Test (Passed)

- **Attack Setup:** Superuser created a decoy schema `evil_shadow_<hex>` containing identically named spoof tables (`crm_opportunity_quotations`, `crm_proforma_invoices`, `audit_logs`) with full write grants to `revy_app_user`.
- **Execution:** `revy_app_user` set `SET LOCAL search_path TO "evil_shadow_<hex>", "<real_schema>", pg_catalog` before invoking `fn_activate_quotation`.
- **Verified Outcome:** `fn_activate_quotation` overrode the caller's session `search_path` with its pinned `SET search_path = pg_catalog, "<real_schema>"` and schema-qualified identifiers:
  - Decoy `evil_shadow_<hex>.crm_proforma_invoices` row count remained **`0`**.
  - Decoy `evil_shadow_<hex>.audit_logs` row count remained **`0`**.
  - Target `"<real_schema>".crm_proforma_invoices` received the activated PI row cleanly.
  - Decoy schema was dropped on cleanup.

## 3. Lifecycle Integrity Inside Controlled Functions (Real PG 18.6)

- **`fn_activate_quotation`:** Atomically locks quotation (`FOR UPDATE`) and parent opportunity (`FOR UPDATE`), verifies Draft state, checks for competing active quotation/PI, transitions quotation to `Activated`, writes `crm_proforma_invoices` (`ACTIVATION`), `crm_proforma_invoice_revisions` (Rev 1 snapshot), `crm_proforma_invoice_items`, and authentic `CRM_QUOTATION_ACTIVATED` audit row within one transaction before `trg_quotation_transition_integrity` validates at `COMMIT`.
- **`fn_deactivate_quotation`:** Atomically transitions quotation `Activated -> Deactivated`, deactivates linked active PI (`is_active -> false`, preserves `status='Issued'`), and emits `CRM_PROFORMA_INVOICE_DEACTIVATED` + `CRM_QUOTATION_DEACTIVATED` audit rows.
- **`fn_reconcile_deactivate_pi`:** Covered in SQLite tests + catalog/ACL/signature validation on PG 18.6 (runtime negative path for blank reason and active-linked-quotation guard defined cleanly in PL/pgSQL with `42501`).
