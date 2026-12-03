# PHASE 3: DEPENDENCY MAP (AUTHORIZED WAVE 1 & DEFERRED ROADMAP)

**Document ID:** `PHASE3_DEPENDENCY_MAP.md`  
**Phase:** Phase 3 — Database Migrations Only (`P3-DEC-01` Option A Approved)

---

## 1. Authorized Phase 3 Dependency Chain (Wave 1: `P3-T01` – `P3-T04`)

```mermaid
flowchart LR
    H[Baseline Head a4b5c6d7e8f9] --> T1[P3-T01: b1c2d3e4f5a6 Account Addresses & ck_accounts_no_self_parent]
    T1 --> T2[P3-T02: c2d3e4f5a6b7 Audit Cols + 75-Pair Backfill + trg_audit_logs_append_only]
    T2 --> T3[P3-T03: d3e4f5a6b7c8 Quotation Lifecycle, Snapshots & Idempotency]
    T3 --> T4[P3-T04: e4f5a6b7c8d9 Nullable PI quotation_id, is_active DEFAULT false & Immutability Triggers]
    T4 --> GATE[PostgreSQL Migration, Trigger & Backward-Compatibility Gate DATABASE_URL]
```

> **Downstream Deferral (`P3-DEC-01` Option A):** Waves 2–6 (ORM model mappings, RBAC, `before_flush` listeners, `AccountService`, `FinancialCalculator`, `CommercialLifecycleService`, `/reconcile-deactivate`, frontend React UI, and application regression repairs) depend on this Phase 3 schema baseline **but are excluded from Phase 3** and await separate future authorization.

---

## 2. Intra-Wave Schema, Constraint & Trigger Dependencies

| Migration Task | Prerequisite Tables / Columns | Internal Execution Order Criticality | Compatibility Check Needed Before Any Existing App Exposure |
|---|---|---|---|
| **`P3-T01` (`b1c2d3e4f5a6`)** | `accounts`, `users` | Pre-check for self-parent/cycle anomalies before adding `ck_accounts_no_self_parent` | Additive nullable/defaulted columns; compatible with existing `Account` queries & writes |
| **`P3-T02` (`c2d3e4f5a6b7`)** | `audit_logs`, `accounts`, `contacts`, `leads`, `lead_communications`, `crm_opportunities`, `crm_proforma_invoices`, `users` | Step 2A (add cols/indexes) → Step 2B-1 (NULL `entity_type` evidence) → Step 2B-2 (75-pair match strictly on eligible `NULL`/`''`/`'BREAKFAST'`) → **last:** Step 2C (`trg_audit_logs_append_only`) | App writes use `INSERT` only (`AuditRepository.create`); verify zero `UPDATE`/`DELETE audit_logs` paths exist in legacy app before enabling trigger |
| **`P3-T03` (`d3e4f5a6b7c8`)** | `crm_opportunity_quotations`, `crm_opportunity_quotation_items`, `crm_opportunities`, `users` | Normalize legacy statuses and ensure at most 1 `is_active = true` per Opportunity **before** creating `uq_crm_opp_one_active_quotation`; cast `quantity` cleanly to `NUMERIC(18,4)` | Legacy app sets `status` strings (`SUBMITTED`, `APPROVED`, `REJECTED`, `SUPERSEDED`); verify `Draft`/`Activated`/`Deactivated` triggers in `P3-T04` tolerate or block legacy transitions cleanly per Deployment Safety Rule 1 |
| **`P3-T04` (`e4f5a6b7c8d9`)** | `crm_proforma_invoices`, `crm_proforma_invoice_revisions`, `crm_proforma_invoice_items`, `crm_opportunity_quotations` | Drop `NOT NULL` on `quotation_id`, add `is_active DEFAULT false` & `lifecycle_origin`, run deterministic `'LEGACY'` + max-1 `is_active = true` backfill **before** creating `uq_crm_pi_one_active_per_opp`, `uq_crm_pi_quotation_id_activation`, & `trg_pi_master_immutable` | **Critical Compatibility Note:** Because `trg_pi_master_immutable` & `trg_pi_revision_immutable` reject legacy `PUT /proforma-invoices/{id}` / `POST .../revisions` SQL updates, existing legacy app code calling those retired endpoints MUST NOT be exposed against a migrated DB without either coordinated Wave 2–4 app deployment or tested compatibility guarantees |
