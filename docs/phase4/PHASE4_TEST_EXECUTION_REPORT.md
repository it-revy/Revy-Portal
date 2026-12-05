# Phase 4 — Test Execution & Failure Reconciliation Report

**Execution Date:** 2026-12-05  
**Scope:** Post-edit backend unit/integration/regression suites (`task-609`, `task-621`), frontend static lint & build (`step-529`), and isolated headless Chrome `158.0.8127.91` interactive browser E2E (`task-266`).

---

## 1. Test Execution Summary

| Test Run | Command | Environment | Date / Time | Passed | Failed | Skipped | Warnings | Duration | Notes |
|---|---|---|---|---:|---:|---:|---:|---:|---|
| **Targeted Phase 3 & `WP-4.0` Security Suite** | `.\.venv\Scripts\python.exe -m pytest backend/tests/test_phase4_wp40_security_hardening.py backend/tests/test_phase3_commercial_and_security.py backend/tests/test_centralized_system_roles.py backend/tests/test_pg_fail_closed_and_isolation.py backend/tests/test_pg_phase3_full_security_and_lifecycle.py backend/tests/test_config_precedence.py -q --tb=short` | Windows, Python 3.10, `TESTING=1` SQLite + offline PG guards (`RUN_PG_INTEGRATION_TESTS` unset) | 2026-12-05 15:28 IST | **47** | **0** | **14** | 11 | 12.73s | **Verified (Post-Edit `task-609`):** Includes all `4` `WP-4.0` tests (with signature magic-byte & paired-MIME checks); `14` PG-gated tests skipped offline. |
| **Full Backend Test Suite** | `.\.venv\Scripts\python.exe -m pytest backend/tests -q --tb=no` | Windows, Python 3.10, `TESTING=1` SQLite (`test_isolated_suite.db`) | 2026-12-05 15:30 IST | **301** | **40** | **14** | 12 | 113.79s | **Verified (Post-Edit `task-621`, `0` new regressions):** Exact same `40` pre-existing/retired failures as baseline. |
| **Frontend Lint (`oxlint`)** | `cd frontend; npm run lint` | Node `v20.20.2`, `oxlint 1.81.0` (`122` files) | 2026-12-05 15:23 IST | **122 files** | **0 errors** | 0 | 318 | 252ms | **Verified (`step-529`):** `318` pre-existing warnings, `0` errors. |
| **Frontend Production Build** | `cd frontend; npm run build` | Vite `v8.3.0`, React `19.2.8` | 2026-12-05 15:23 IST | **2036 modules** | **0** | 0 | 0 | 1.05s | **Verified (`step-529`):** Clean production bundle (`1,440.32 kB` JS, `63.57 kB` CSS). |
| **Local Isolated Chrome 158 Headless E2E** | `.\.venv\Scripts\python.exe ...\scratch\run_browser_e2e.py` | Chrome `158.0.8127.91` (`--headless=new`, isolated `--user-data-dir`), Vite `:18300`, Uvicorn `:18500`, isolated SQLite DB | 2026-12-05 14:34 IST | **7** | **0** | 0 | 0 | 45s | **Verified (Local Isolated Stack Only):** `E2E-AUTH-01`, `E2E-COMM-01..04`, `E2E-ACC-01`, `E2E-RBAC-AUDIT-01` passed (`0` console/page/`5xx` errors). |
| **Live Neon Runtime & Browser E2E** | `uvicorn` + Chrome E2E as `revy_app_user` on Neon | Neon PG `18.7` (`ep-bold-mud-b5210bnt-pooler`) | 2026-12-05 | — | — | — | — | — | **Pending / Blocked (`BLK-01`):** `backend/.env` still uses `neondb_owner` and omits `MIGRATION_DATABASE_URL`. |

---

## 2. Complete 40-Failure Reconciliation Table (`task-621` vs `PHASE3_REGRESSION_ANALYSIS.md`)

All `40` failures observed in post-edit run `task-621` (`40 failed, 301 passed, 14 skipped, 12 warnings`) match the pre-existing baseline in [PHASE3_REGRESSION_ANALYSIS.md](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/docs/phase3/PHASE3_REGRESSION_ANALYSIS.md). **`0` failures are caused by `WP-4.0` changes.**

| Test | Previous Status | Current Status | Failure Category | Action | Evidence |
|---|---|---|---|---|---|
| `test_breakfast_master_workflow.py::test_previous_day_response_isolation` | Failed (shared SQLite) | **Failed** (`403 == 200`) | Invalid fixture / persistent SQLite pollution | **Pending** fixture isolation (`WP-4.0` QA) | Passed `7/7` on fresh seeded DB (`PHASE3_REGRESSION_ANALYSIS.md` Group A); `breakfast/` untouched in `WP-4.0` |
| `test_breakfast_master_workflow.py::test_end_to_end_reported_scenario` | Failed (shared SQLite) | **Failed** (`403 == 200`) | Invalid fixture / persistent SQLite pollution | **Pending** fixture isolation (`WP-4.0` QA) | Same (`PHASE3_REGRESSION_ANALYSIS.md` Group A) |
| `test_breakfast_master_workflow.py::test_submit_endpoint_configuration_and_validation` | Failed (shared SQLite) | **Failed** (`403 == 400`) | Invalid fixture / persistent SQLite pollution | **Pending** fixture isolation (`WP-4.0` QA) | Same (`PHASE3_REGRESSION_ANALYSIS.md` Group A) |
| `test_crm_core_services_and_apis.py::test_lead_creation_and_field_validations` | Failed | **Failed** | Pre-existing failure (Lead `'New'` vs `'Enquiry'`/`'Open'`) | **Awaiting approval** (`D-11` / Lead policy) | `PHASE3_REGRESSION_ANALYSIS.md` Group E |
| `test_crm_core_services_and_apis.py::test_lead_views_search_and_pagination` | Failed | **Failed** | Pre-existing failure (Lead `'New'` status) | **Awaiting approval** (`D-11` / Lead policy) | `PHASE3_REGRESSION_ANALYSIS.md` Group E |
| `test_crm_deep_audit.py::test_audit_lead_unqualification_and_qualification_rules` | Failed | **Failed** | Pre-existing failure (`'Dormant'` casing regex) | **Pending** (`WP-4.0` test hygiene) | `PHASE3_REGRESSION_ANALYSIS.md` Group E |
| `test_crm_deep_audit.py::test_audit_opportunity_won_lost_reopen_and_rbac` | Failed | **Failed** | Pre-existing failure (expects `'Negotiate'` vs 7-stage `'Negotiation'`) | **Awaiting approval** (`D-11`) | `PHASE3_REGRESSION_ANALYSIS.md` Group E |
| `test_crm_form_enhancements_and_bugfixes.py::test_next_follow_up_date_only_persistence` | Failed | **Failed** | Pre-existing failure (nurturing `+5d` date offset) | **Pending** (`WP-4.0` triage) | `PHASE3_REGRESSION_ANALYSIS.md` Group E |
| `test_crm_lead_nurturing.py::test_auto_initialization_on_lead_create` | Failed | **Failed** | Pre-existing failure (`'Overdue' == 'Pending'`) | **Pending** (`WP-4.0` triage) | `PHASE3_REGRESSION_ANALYSIS.md` Group E |
| `test_crm_lead_nurturing.py::test_customer_response_pauses_nurturing` | Failed | **Failed** | Pre-existing failure (`'New' == 'Negotiation'`) | **Pending** (`WP-4.0` triage) | `PHASE3_REGRESSION_ANALYSIS.md` Group E |
| `test_crm_lead_nurturing.py::test_complete_end_to_end_scenario` | Failed | **Failed** | Pre-existing failure (`'Overdue' == 'Pending'`) | **Pending** (`WP-4.0` triage) | `PHASE3_REGRESSION_ANALYSIS.md` Group E |
| `test_crm_lead_redesign_and_qualification.py::test_qualification_rejects_incompatible_account_contact` | Failed | **Failed** | Pre-existing failure (`'New' == 'Open'`) | **Awaiting approval** (`D-11` / Lead policy) | `PHASE3_REGRESSION_ANALYSIS.md` Group E |
| `test_crm_phase1_reengineering.py::test_create_lead_with_company_only` | Failed | **Failed** | Pre-existing failure (Lead `displayName` format) | **Pending** (`WP-4.0` triage) | `PHASE3_REGRESSION_ANALYSIS.md` Group E |
| `test_crm_phase4_pipeline.py::test_opportunity_initial_state_and_defaults` | Failed | **Failed** | Pre-existing failure (6-stage vs 7-stage funnel) | **Awaiting approval** (`D-11`) | `PHASE3_REGRESSION_ANALYSIS.md` Group E (`model.py#L169`) |
| `test_crm_phase4_pipeline.py::test_pipeline_summary_endpoint` | Failed | **Failed** | Pre-existing failure (6-stage vs 7-stage funnel) | **Awaiting approval** (`D-11`) | `PHASE3_REGRESSION_ANALYSIS.md` Group E |
| `test_crm_phase4_pipeline.py::test_opportunity_stage_progression` | Failed | **Failed** | Pre-existing failure (6-stage vs 7-stage funnel) | **Awaiting approval** (`D-11`) | `PHASE3_REGRESSION_ANALYSIS.md` Group E |
| `test_crm_phase4_pipeline.py::test_opportunity_won_outcome` | Failed | **Failed** | Pre-existing failure (6-stage vs 7-stage funnel) | **Awaiting approval** (`D-11`) | `PHASE3_REGRESSION_ANALYSIS.md` Group E |
| `test_crm_phase4_pipeline.py::test_opportunity_lost_outcome_requires_loss_reason` | Failed | **Failed** | Pre-existing failure (6-stage vs 7-stage funnel) | **Awaiting approval** (`D-11`) | `PHASE3_REGRESSION_ANALYSIS.md` Group E |
| `test_crm_phase5a_sales_hub.py::test_six_stage_funnel_and_outcome_rules` | Failed | **Failed** | Pre-existing failure (6-stage vs 7-stage funnel) | **Awaiting approval** (`D-11`) | `PHASE3_REGRESSION_ANALYSIS.md` Group E |
| `test_crm_phase5a_sales_hub.py::test_lost_outcome_requires_loss_reason` | Failed | **Failed** | Pre-existing failure (6-stage vs 7-stage funnel) | **Awaiting approval** (`D-11`) | `PHASE3_REGRESSION_ANALYSIS.md` Group E |
| `test_crm_phase5a_sales_hub.py::test_opportunity_reopening_controls` | Failed | **Failed** | Pre-existing failure (6-stage & `CRM_SALES_MANAGER` reopen) | **Awaiting approval** (`D-11`, `D-14`) | `PHASE3_REGRESSION_ANALYSIS.md` Group E (`service.py#L5481`) |
| `test_crm_phase5a_sales_hub.py::test_quotation_full_lifecycle_and_mismatch` | Failed | **Failed** | Retired workflow test (`'v1'`, `/submit`, `/approve`, `/share`) | **Awaiting approval** (`D-12`) | `403 ROUTE_RETIRED` (`router.py#L1238`); covered by `test_phase3_commercial_and_security.py` |
| `test_crm_phase5a_sales_hub.py::test_revenue_metrics_currency_grouping` | Failed | **Failed** | Pre-existing failure (6-stage Opp creation payload) | **Awaiting approval** (`D-11`, `D-13`) | `PHASE3_REGRESSION_ANALYSIS.md` Group E |
| `test_crm_qualification_fix_and_mapping.py::test_qualification_transaction_rollback_on_failure` | Failed | **Failed** | Pre-existing failure (Lead `'New'` status) | **Awaiting approval** (`D-11` / Lead policy) | `PHASE3_REGRESSION_ANALYSIS.md` Group E |
| `test_crm_qualification_fix_and_mapping.py::test_postgresql_qualification_without_outer_join_error` | Failed | **Failed** | Environment-related failure (dials Neon offline without isolation) | **Pending** (`WP-4.0` PG isolation refactor) | `test_crm_qualification_fix_and_mapping.py#L470-L568` |
| `test_crm_sales_funnel_automation.py::test_seeded_funnel_metrics_and_ratios` | Failed | **Failed** | Invalid fixture (expects static `50` Leads) | **Pending** (`WP-4.0` fixture fix) | `PHASE3_REGRESSION_ANALYSIS.md` Group D |
| `test_crm_sales_hub_stabilization.py::test_new_lead_defaults_to_enquiry` | Failed | **Failed** | Pre-existing failure (Lead `'New'` vs `'Enquiry'`) | **Awaiting approval** (`D-11` / Lead policy) | `PHASE3_REGRESSION_ANALYSIS.md` Group E |
| `test_crm_sales_hub_stabilization.py::test_six_approved_lead_statuses_accepted` | Failed | **Failed** | Pre-existing failure (Lead lifecycle statuses) | **Awaiting approval** (`D-11` / Lead policy) | `PHASE3_REGRESSION_ANALYSIS.md` Group E |
| `test_crm_sales_hub_stabilization.py::test_unapproved_lead_status_rejected` | Failed | **Failed** | Pre-existing failure (Lead lifecycle statuses) | **Awaiting approval** (`D-11` / Lead policy) | `PHASE3_REGRESSION_ANALYSIS.md` Group E |
| `test_crm_sales_hub_stabilization.py::test_dormant_reactivation_and_audit_history` | Failed | **Failed** | Pre-existing failure (Lead lifecycle statuses) | **Awaiting approval** (`D-11` / Lead policy) | `PHASE3_REGRESSION_ANALYSIS.md` Group E |
| `test_crm_sales_hub_stabilization.py::test_lead_qualification_decoupled_status` | Failed | **Failed** | Pre-existing failure (Lead lifecycle statuses) | **Awaiting approval** (`D-11` / Lead policy) | `PHASE3_REGRESSION_ANALYSIS.md` Group E |
| `test_crm_sales_hub_stabilization.py::test_multiple_opportunities_per_lead` | Failed | **Failed** | Pre-existing failure (6-stage vs 7-stage Opp) | **Awaiting approval** (`D-11`) | `PHASE3_REGRESSION_ANALYSIS.md` Group E |
| `test_crm_sales_hub_stabilization.py::test_opportunity_closure_records_actor_and_reason` | Failed | **Failed** | Pre-existing failure (6-stage vs 7-stage Opp) | **Awaiting approval** (`D-11`, `D-14`) | `PHASE3_REGRESSION_ANALYSIS.md` Group E |
| `test_crm_schema_enhancements.py::test_opportunity_won_lost_reopen_workflow` | Failed | **Failed** | Pre-existing failure (`Invalid stage 'Close'`) | **Awaiting approval** (`D-11`, `D-14`) | `PHASE3_REGRESSION_ANALYSIS.md` Group E |
| `test_login_and_full_workflow.py::test_5_user_management_workflow` | Failed | **Failed** | Pre-existing failure (`isEnabled=False` payload key mismatch) | **Pending** (`WP-4.0` users/test triage) | `test_login_and_full_workflow.py#L152-L165`; `users/` untouched |
| `test_opportunity_kanban_spec.py::test_stage_outcome_combined_validation_rules` | Failed | **Failed** | Pre-existing failure (6-stage vs 7-stage Opp) | **Awaiting approval** (`D-11`) | `PHASE3_REGRESSION_ANALYSIS.md` Group E |
| `test_opportunity_kanban_spec.py::test_backward_stage_movement_permissions` | Failed | **Failed** | Pre-existing failure (6-stage & manual stage hopping) | **Awaiting approval** (`D-11`) | `PHASE3_REGRESSION_ANALYSIS.md` Group E |
| `test_opportunity_kanban_spec.py::test_reopen_closed_opportunity_authoritative_rule` | Failed | **Failed** | Pre-existing failure (6-stage & `CRM_SALES_MANAGER` reopen) | **Awaiting approval** (`D-11`, `D-14`) | `PHASE3_REGRESSION_ANALYSIS.md` Group E |
| `test_role_assignment_security_and_director_analytics.py::test_bf_manager_can_assign_permitted_roles` | Failed | **Failed** | Pre-existing failure (`BMS_EMPLOYEE` vs `BMS_BF_MANAGER`) | **Pending** (`WP-4.0` role/test triage) | `PHASE3_REGRESSION_ANALYSIS.md` Group B |
| `test_user_centric_architecture.py::test_user_centric_architecture_complete` | Failed | **Failed** | Pre-existing failure (`isEnabled=False`) | **Pending** (`WP-4.0` users/test triage) | `PHASE3_REGRESSION_ANALYSIS.md` Group B |

---

## 3. Browser E2E Verification Evidence (Local Isolated Stack vs. Live Neon)

1. **Local Isolated SQLite + Vite + Uvicorn + Headless Chrome `158.0.8127.91` (`task-266`, `2026-12-05`):** **`7/7` PASSED** (`0` console errors, `0` page errors, `0` HTTP `5xx` responses):
   - `E2E-AUTH-01` (PASSED): `salesexec` sign-in -> `/portal`.
   - `E2E-COMM-01` (PASSED): `/crm/commercial` rendered `OPP-E2E-001`.
   - `E2E-COMM-02` (PASSED): `QuotationFormPage` added `WWT-001` and saved `Create Draft V1`.
   - `E2E-COMM-03` (PASSED): `Activate & Generate PI` -> `ActivationConfirmModal` (`Confirm Activation`) issued `REVY/PI/...`.
   - `E2E-COMM-04` (PASSED): Read-only PI view verified (`0` edit/revision mutation buttons).
   - `E2E-ACC-01` (PASSED): `/crm/accounts` 2-tab `Structured Addresses` modal verified.
   - `E2E-RBAC-AUDIT-01` (PASSED): `IT_ADMIN` without explicit `CRM_ADMIN` blocked (`CRM Admin Access Required`); explicit `CRM_ADMIN` viewed `CRM_QUOTATION_ACTIVATED`.
2. **Live Neon Browser E2E (`revy_app_user`):** **`Pending` / `Blocked` on `BLK-01`** (cannot run until Database Owner sets `revy_app_user` in `backend/.env`).
