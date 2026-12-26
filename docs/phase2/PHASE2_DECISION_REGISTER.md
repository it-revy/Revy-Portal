# PHASE 2: CONSOLIDATED DECISION, RESOLUTION & RISK REGISTER

**Document ID:** `PHASE2_DECISION_REGISTER.md`  
**Phase:** Phase 2 — Technical Architecture & Implementation Design (Design Only)  
**Status:** Final Phase 2 Revision — All RBAC, Activation Conflict & Strict Entity/Action Audit Fixes Verified (`DEC-01`–`DEC-07`, `BR-001`–`BR-005`, `UQ-01`–`UQ-03`)

---

## 1. Approved Business Decisions & Requirements Matrix

| ID | Rule / Requirement | Status | Source Verification Across `docs/phase2/` |
|---|---|---|---|
| `DEC-01` | One quotation number per Opportunity (`QT-00025`); sequential immutable versions (`V1, V2, V3...`); multiple Drafts allowed | Confirmed & Locked | Lifecycle, ER (`uq_crm_opp_quotations_opp_rev`), API Contracts |
| `DEC-02` | Every activated quotation version issues a new PI (`REVY/PI/{FY}/{0001}`, `lifecycle_origin='ACTIVATION'`); direct PI edit/manual revision forbidden (`403`); standalone `LEGACY` PIs with `quotation_id IS NULL` preserved and rendered from stored snapshots; `ON DELETE RESTRICT` enforced on `crm_proforma_invoices` (`quotation_id`, `opportunity_id`, `account_id`) FKs | Confirmed & Locked | Lifecycle, ER (`uq_crm_pi_quotation_id_activation`), Security (`trg_pi_master_immutable`) |
| `DEC-03` | Single `FinancialCalculator` + active `TaxConfiguration`; zero GST/discount calc in Draft; compute at activation preserving `quotation.currency` and freeze in PI snapshot; foreign currency never auto-exempt | Confirmed & Locked | Lifecycle Sec. 4.2, API Sec. 4.6, Implementation Phase 5 |
| `DEC-04` / `BR-001` | Parent Account inheritance: (1) Initial parent copies missing structured Office/Billing/Shipping fields only; (2) Parent replacement preserves existing child addresses; (3) Explicit `addressSync=true` confirmation copies Parent structured addresses; historical PIs/locked quotes unchanged | Confirmed & Locked | Tech Arch, API Sec. 2.1, Implementation Phase 4, Test `SEC-07` |
| `DEC-05` / `BR-002` | Structured Office, Billing, Shipping fields + legacy text preserved (`NOT_REVIEWED` default / `PARTIALLY_RECONCILED` / `VERIFIED`; never auto-promoted to `VERIFIED`); only `Draft` quotations editable (`Activated`/`Deactivated` immutable) | Confirmed & Locked | ER Sec. 2.1–2.3, Security Sec. 4 |
| `DEC-06` / `BR-003` | Max 1 `Activated` (`is_active=true`) quotation & max 1 active PI per Opportunity; standardized **`409 ACTIVE_QUOTATION_EXISTS`** conflict (nullable `activeQuotation*` fields AND nullable `activePiId`/`activePiNumber`/`activePiStatus`/`activePiLifecycleOrigin` supporting all 3 conflict scenarios, explicit `CRM_ADMIN` `/proforma-invoices/{pi_id}/reconcile-deactivate` for orphaned active PIs, and explicit separate `/deactivate` + `/activate` when an active quotation exists); **RBAC:** all Sales roles (`CRM_SALES_MANAGER`, `CRM_SALES_EXECUTIVE`, `CRM_SALES_COORDINATOR`) can create/edit Drafts, activate/deactivate quotations, and view/print PIs; `CRM_FINANCE_MANAGER` is read-only on quotations & PIs | Confirmed & Locked | Lifecycle Sec. 1.2, 2.2 & 4.1, API Sec. 4.5–4.6 & 5, Security Sec. 2, Test `TC-ACT` & `SEC-08` |
| `DEC-07` / `BR-004` / `BR-005` | Opportunity advances to `PI Issued` on activation; CRM-scoped append-only `audit_logs` (strict paired `(action, entity_type)` historical backfill before `trg_audit_logs_append_only`) restricted strictly to **`CRM_ADMIN` only** (`require_crm_audit_viewer`, preventing silent Global Admin `*` broadening without explicit `CRM_ADMIN`) | Confirmed & Locked | Security Sec. 2–3, Migration 2, Test `SEC-02`, `SEC-03` & `SEC-08` |

---

## 2. Resolved Technical Questions (`UQ-01` – `UQ-03`)

| Question ID | Topic | Final Approved Resolution | Cross-Document Status |
|---|---|---|---|
| **`UQ-01`** | **PI Number Format** | Preserve `REVY/PI/{FY}/{0001}` (`ProformaInvoiceService.get_next_pi_number()`); sequence allocated only inside committed quotation activation (`DEC-02` + Master Prompt Sec. 13). | Aligned across all 9 docs |
| **`UQ-02`** | **Tax Mode, Omitted/Ambiguous Config, State Mismatch, Discounts, Currency & Rounding** | **1. Tax Config:** Omitted `taxConfigurationId` resolves unique active config for `taxType` (`0` active -> `422 TAX_CONFIGURATION_NOT_FOUND`; `>1` active -> `422 AMBIGUOUS_TAX_CONFIGURATION`; explicit `EXEMPT` allowed at `0%`). **2. State Mismatch:** Contradiction between `address_snapshot.gstin`, `address_snapshot.state`, Company GSTIN `24`, and `taxType` rejects with `422 GSTIN_STATE_MISMATCH` unless `confirmStateMismatch=true` (audited). **3. Currency:** Inherit `quotation.currency` + `crm_currencies.symbol`; **foreign currency is NEVER automatically treated as `EXEMPT`**. **4. Discounts & Rounding:** Zero GST/discount in Draft; optional per-line `discountAmount` (`0 <= disc <= gross`) at activation using `ROUND_HALF_UP` (2 decimals). | Aligned across all 9 docs |
| **`UQ-03`** | **Deactivation Reason** | Optional `reason` on `POST /crm/quotations/{id}/deactivate`; stored in `deactivation_reason` and `audit_logs.reason` when supplied, defaulting to `"Deactivated by user"` if omitted. Always runs in its own separate transaction prior to replacement activation. | Aligned across all 9 docs |

**Remaining Unresolved Questions:** **None.** All product, lifecycle, RBAC, migration, and schema design decisions are resolved and internally consistent across all nine Phase 2 documents.

---

## 3. Remaining Risks Register (Post-Review)

| Risk ID | Risk Description | Severity | Mitigation & Residual Gate |
|---|---|---|---|
| `RISK-01` | Production DB contains legacy PIs with `quotation_id IS NULL`, >1 historical PI per `quotation_id`, or an orphaned active PI without an active quotation | Medium | Migration 4 preserves nullable `quotation_id`, sets `is_active DEFAULT false`, tags existing rows `'LEGACY'`, deterministically marks at most 1 latest `Issued` PI `is_active = true` per Opportunity, and enforces 1:1 strictly `WHERE lifecycle_origin = 'ACTIVATION'`; `/activate` returns nullable quotation metadata + active PI metadata (`409 ACTIVE_QUOTATION_EXISTS`) with explicit `CRM_ADMIN` `/proforma-invoices/{pi_id}/reconcile-deactivate` procedure (`TC-ACT`, `SEC-04`) |
| `RISK-02` | Legacy pre-Migration 2 `audit_logs` rows whose backend emitter did not pass `recordId` (`catalogue_service.py`, `nurturing_service.py`, etc.) have `entity_type IS NULL` and `target_record_id IS NULL` | Low | Because Migration 2 strictly requires **both** verified `action` and canonical `entity_type` (never inferring from `action` alone), rows lacking DB `target_record_id` proof remain conservative (`BREAKFAST`) during automated backfill; staging dry-run reports counts (`SELECT action, count(*)`) for optional DBA sign-off prior to `trg_audit_logs_append_only` |
| `RISK-03` | Legacy `accounts.gst_number` or `address_snapshot` contains malformed/partial GSTIN or state text | Low | Mismatch validator falls back cleanly to `state` comparison when GSTIN is absent and supports audited `confirmStateMismatch=true` override (`SEC-06`) |
| `RISK-04` | Existing duplicate `/quotations/current` routes (`router.py` vs `catalogue_router.py`) and 3 pre-existing failing tests break callers if refactored abruptly | Medium | Consolidated cleanly in Phase 6 while repairing all 3 baseline test failures in Phase 8 (`test_quotation_save_single_current`, `test_proforma_invoice_preview_no_sequence_consumed`, `test_opportunity_won_lost_reopen_workflow`) |
| `RISK-05` | Production cutover outage or bad data state if PITR snapshot window is unverified | Medium | Mandatory pre-deploy PostgreSQL snapshot + WAL/PITR timestamp `T0` verification and staging dry-run prior to Phase 9 execution (`PHASE2_MIGRATION_PLAN.md` Sec. 3) |
