# Phase 3 — PostgreSQL Trigger Validation Report

**Verification Classification:** **Verified by real PostgreSQL 18.6** (`test_pg_phase3_full_security_and_lifecycle.py::TestStage3PostgresTriggers`).
Every Phase 3 database trigger installed by migrations `c2d3e4f5a6b7` and `e4f5a6b7c8d9` was exercised with real `INSERT`, `UPDATE`, `DELETE`, and transaction `COMMIT` statements under both `revy_app_user` and `revy_migration_owner`.

## Trigger Test Matrix (All 9 Triggers Enabled: `tgenabled = 'O'`)

| Trigger Name | Target Table | Positive Test (Expected Allowed) | Negative Test(s) (Expected Blocked) | Verified PG Outcome / SQLSTATE |
| :--- | :--- | :--- | :--- | :--- |
| `trg_audit_logs_append_only` | `audit_logs` | `INSERT` non-protected audit row (`CRM_ACCOUNT_CREATED`) as `revy_app_user` succeeds | `UPDATE audit_logs SET details=...` and `DELETE FROM audit_logs` attempted even as `revy_migration_owner` | **Blocked (`42501`)** — `audit_logs is append-only` |
| `trg_audit_logs_provenance` | `audit_logs` | `revy_app_user` inserts regular action (`CRM_ACCOUNT_CREATED`); `fn_activate_quotation` (`SECURITY DEFINER`) inserts `CRM_QUOTATION_ACTIVATED` | `revy_app_user` directly `INSERT`s `CRM_QUOTATION_ACTIVATED`, `CRM_QUOTATION_DEACTIVATED`, `CRM_PROFORMA_INVOICE_DEACTIVATED`, `CRM_ORPHANED_PI_RECONCILED_DEACTIVATED` | **Blocked (`42501`)** — `must originate from SECURITY DEFINER function` |
| `trg_quotation_insert_guard` | `crm_opportunity_quotations` | Direct `INSERT` with `status='Draft'`, `is_active=false`, zeroed financial/tax/discount totals, SQL `NULL` snapshots succeeds | Direct `INSERT` with `status='Activated'` / `is_active=true`, or non-zero `cgst_amount` / `discount_amount` / metadata | **Blocked (`42501`)** — guard raises on non-Draft / pre-calculated taxes |
| `trg_quotation_immutable` | `crm_opportunity_quotations` | `UPDATE` mutable metadata (`reference_name`, `subtotal`, `amount`) on `Draft` quotation succeeds | `UPDATE` setting tax (`cgst_amount`) on Draft; direct `UPDATE` by `revy_app_user` setting `status='Activated'`; `DELETE` on `Activated` quotation (direct & cascaded from `crm_opportunities`) | **Blocked (`42501`)** — Draft tax/lifecycle fields & non-Draft deletes rejected |
| `trg_quotation_item_immutable` | `crm_opportunity_quotation_items` | `INSERT` line item referencing `Draft` quotation succeeds | `INSERT` new item referencing an `Activated` quotation | **Blocked (`42501`)** — `Quotation items are immutable when quotation status=Activated` |
| `trg_quotation_transition_integrity` | `crm_opportunity_quotations` | `fn_activate_quotation` & `fn_deactivate_quotation` pass deferred `CONSTRAINT TRIGGER` at `COMMIT` | Privileged `revy_migration_owner` forces `Draft -> Activated` without `'ACTIVATION'` PI/audit, OR `Activated -> Deactivated` while active PI remains | **Blocked at `COMMIT` (`42501`)** — `Activation/Deactivation transition integrity failure` |
| `trg_pi_master_immutable` | `crm_proforma_invoices` | Deactivation through `fn_deactivate_quotation` / `fn_reconcile_deactivate_pi` succeeds (`is_active -> false`) | Direct `UPDATE pi_number` and `DELETE FROM crm_proforma_invoices` (even as `revy_migration_owner`) | **Blocked (`42501`)** — PI master fields & deletes rejected |
| `trg_pi_revision_immutable` | `crm_proforma_invoice_revisions` | Initial revision row `INSERT`ed atomically via `fn_activate_quotation` succeeds | Direct `UPDATE grand_total` on `crm_proforma_invoice_revisions` | **Blocked (`42501`)** — `crm_proforma_invoice_revisions is append-only` |
| `trg_pi_item_immutable` | `crm_proforma_invoice_items` | Snapshot line items `INSERT`ed atomically via `fn_activate_quotation` succeed | Direct `DELETE FROM crm_proforma_invoice_items` | **Blocked (`42501`)** — `crm_proforma_invoice_items is append-only` |

## Additional Referential Integrity Behavior Observed on Real PG

- **Cascade + Trigger Ordering on Active Quotations:** Attempting `DELETE FROM crm_opportunities` when an `Activated` quotation exists triggers PostgreSQL's `ON DELETE CASCADE` on `crm_opportunity_quotations` first, which fires `trg_quotation_immutable` (`42501: Cannot delete non-Draft quotation`).
- **`ON DELETE RESTRICT` (`fk_crm_pi_opportunity_restrict`, `fk_crm_pi_account_restrict`):** Tested with a `LEGACY` Proforma Invoice (`quotation_id = NULL`). Deleting the parent `crm_opportunities` row raises **`23001` (`restrict_violation`)** directly from `ON DELETE RESTRICT` on PostgreSQL; deleting `accounts` fails restrict/FK (`23001`/`23503`).
