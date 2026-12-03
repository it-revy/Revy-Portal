# REVY CRM — Phase 2 Technical Architecture

> **Project:** REVY Portal — Enterprise CRM UI, Account, Quotation & Proforma Invoice Redesign  
> **Phase:** Phase 2 — Design Only (Zero Source/Migration/DB/Config Modifications)  
> **Baseline:** Alembic Head `a4b5c6d7e8f9` → Planned Linear Chain `b1c2d3e4f5a6` → `c2d3e4f5a6b7` → `d3e4f5a6b7c8` → `e4f5a6b7c8d9`  
> **Runtime Stack:** FastAPI + SQLAlchemy + PostgreSQL + React 19 + Vite  
> **Status:** Final Phase 2 Revision — Awaiting Explicit Approval Before Phase 3

---

## 1. Executive Summary

This specification defines the target architecture for extending the existing REVY Portal CRM module to deliver:
1. **Structured Account Addresses & Parent Inheritance (`DEC-04`, `BR-001`):** Office, Billing, and Shipping structured fields with hybrid legacy reconciliation, initial missing-field copy from Parent, preservation on Parent replacement unless `addressSync=true` is explicitly confirmed, and PostgreSQL advisory-locked circular hierarchy prevention.
2. **Unified Commercial Workspace:** Replaces duplicate standalone Collateral sidebar entries with a single `Commercial Workspace` (`Quotations` and `Proforma Invoices` tabs) displaying all Opportunities and full historical version grids.
3. **Dedicated Quotation Creation & Versioning Lifecycle (`DEC-01`, `DEC-05`, `DEC-06`):** Supports multiple simultaneous `Draft` versions per Opportunity (`QT-xxxxx V1, V2, V3...`), Services-only initial item selection, editable Quotation Reference Name, Kind Attention title dropdown, immutable Billing/Shipping `address_snapshot`, and Draft exclusion of GST/discount calculation.
4. **Atomic Quotation Activation & Explicit Conflict Handling (`DEC-02`, `DEC-03`, `DEC-06`, `DEC-07`):** Activating a quotation enforces explicit `409 ACTIVE_QUOTATION_EXISTS` confirmation when an active version already exists (requiring explicit separate deactivation first), validates items, snapshots, and `TaxConfiguration` (handling omitted, missing, ambiguous, and GSTIN/state mismatch cases cleanly without auto-exempting foreign currency), computes finalized financials via `FinancialCalculator` preserving `quotation.currency`, generates a new immutable `ProformaInvoice` (`REVY/PI/{FY}/{0001}` per `UQ-01`) with `is_active = true` (`DEFAULT false`) and `lifecycle_origin = 'ACTIVATION'`, and locks both the activated quotation and PI against direct edits or master tampering.
5. **Updated PI Template & Strict Snapshot Rendering:** Uses `PI NUMBER`, Quotation Reference Name, Kind Attention title, and stored snapshots (`address_snapshot`, `customer_snapshot`, `company_snapshot`, `financial_snapshot`, `terms_snapshot`) with zero fallback to live `Account`, `Service`, or `TaxConfiguration` data.
6. **CRM-Scoped Append-Only Audit Trail & Standardized RBAC:** Enforced at API (`GET /crm/audit-logs`), SQLAlchemy ORM (`before_flush`), and PostgreSQL trigger (`trg_audit_logs_append_only`) layers after strict paired `(action, entity_type)` historical classification. All Sales roles (`CRM_SALES_MANAGER`, `CRM_SALES_EXECUTIVE`, `CRM_SALES_COORDINATOR`) can create/edit Drafts, activate/deactivate quotations, and view/print PIs; `CRM_FINANCE_MANAGER` is read-only on quotations and PIs (`403` on create/edit/activate/deactivate); CRM audit log viewing is restricted strictly to `CRM_ADMIN` only via explicit `require_crm_audit_viewer` (Global Admins `IT_ADMIN`/`DIRECTOR` require explicit `CRM_ADMIN` assignment for CRM audit access rather than silent wildcard bypass).

---

## 2. Existing Architecture Re-Audit & Component Disposition

| Area | Existing Component | Verified Findings | Phase 2 Disposition |
|---|---|---|---|
| **Backend App Entry** | `backend/app/main.py` | Dual-mounts routers under `/api/v1` and `/api`; registers `crm_router` before `catalogue_router` | **Reuse**; keep dual-prefix mounting; consolidate duplicate quotation routes |
| **Account Model & Hierarchy** | `backend/app/crm/model.py` (`Account`), `service.py:1234-1246` | Legacy `address`, `city`, `state`, `country`, `billing_address`, `shipping_address`, `parent_account_id`; ancestor check in `service.py:1234` lacks concurrency locking | **Extend** additively with structured address columns + reconciliation status; serialize parent-hierarchy updates with `pg_advisory_xact_lock(hashtext('crm_account_hierarchy'))` + ordered `FOR UPDATE`; enforce `DEC-04` initial/replacement/`addressSync` rules |
| **Lead Qualification** | `backend/app/crm/service.py` (`qualify_lead`) & `LeadQualifyWizard.jsx` | Copies `lead.location` into legacy `account.address` when creating new Account | **Preserve** workflow; never copy `lead.location` into new structured Office/Billing/Shipping fields |
| **Opportunity Module** | `CrmOpportunitiesPage.jsx`, `CrmOpportunityDetailPage.jsx`, `Opportunity` | 7-stage pipeline (`Enquiry`, `Offer`, `Negotiation`, `PI Issued`, `Supply`, `Payment`, `Dormant`) + `Open`/`Won`/`Lost` outcomes | **Preserve** UI & funnel logic; advance stage to `PI Issued` on quotation activation (`DEC-07`) |
| **Quotation Routes** | `backend/app/crm/router.py` & `catalogue_router.py` | **Conflict:** Duplicate `/opportunities/{id}/quotations/current` (`router.py:1075` vs `catalogue_router.py:774`) and `.../save-current` (`router.py:1144` vs `catalogue_router.py:860`) | **Consolidate** into one authoritative `CommercialLifecycleService` owned by `router.py`; remove duplicate shadowed routes in `catalogue_router.py` |
| **Quotation Model** | `OpportunityQuotation` & `OpportunityQuotationItem` | `uq_crm_opportunity_quotations_num_rev`; lacks DB partial unique index for `is_active`, address snapshot, Kind Attention, `parent_version_id`, idempotency key; `quantity` is `Integer` | **Extend** additively with snapshot, lineage, activation/deactivation metadata, and idempotency columns + `uq_crm_opp_one_active_quotation` + API/ORM/DB immutability guards |
| **PI Models & Service** | `invoice_model.py`, `invoice_service.py`, `invoice_router.py` | `ProformaInvoice` (`REVY/PI/{FY}/{0001}`) + `ProformaInvoiceRevision`; direct edit/revision enabled; `render_stored_revision_html` reads live `pi.account`; `currency="INR"` hardcoded at lines `695,815`; `quotation_id` currently non-null in existing DDL | **Extend & Fix**: make `quotation_id` nullable for `LEGACY` standalone PIs while mandatory for `ACTIVATION` PIs; set `is_active BOOLEAN NOT NULL DEFAULT false` (activated explicitly to `true`); lock direct PI edit/revision (`403`) + DB `trg_pi_master_immutable`; fix snapshot rendering & currency propagation |
| **Financial Engine** | `backend/app/crm/financial_service.py` (`FinancialCalculator`) | Decimal `ROUND_HALF_UP` line-level tax & discount calculation using `TaxConfiguration` + `TaxRate` | **Reuse** exclusively at activation time; handle omitted/missing/ambiguous `TaxConfiguration` and GSTIN/state mismatches explicitly; never auto-exempt foreign currency; remove duplicate helpers in `invoice_service.py` |
| **Quotation Save Atomicity** | `catalogue_service.py:1371` (`save_current_quotation`) | **Defect:** Calls `add_item_to_quotation` which executes `db.commit()` per line item inside loop | **Fix** by using `db.flush()` per item and single atomic `db.commit()` |
| **PI Template** | `backend/app/templates/proforma_invoice.html` | Shows `INVOICE NO`, separate `Opportunity:` row, `Quotation Ref: QT-... - ` prefix, no Kind Attention title | **Update** per Master Prompt Sec. 13 while preserving company branding; reconcile `company_snapshot.bank` vs `bankDetails` in `InvoiceDetailPage.jsx:184` |
| **Permissions & RBAC** | `backend/app/crm/permissions.py`, `core/init_roles.py`, `core/init_modules.py` | `IT_ADMIN`, `DIRECTOR` (Global Admins `*` in `dependencies.py`) + `CRM_ADMIN`, `CRM_SALES_MANAGER`, `CRM_SALES_EXECUTIVE`, `CRM_SALES_COORDINATOR`, `CRM_FINANCE_MANAGER`; `crm.audit.view` missing | **Standardize** explicit CRM permissions (`crm.quotation.view`, `crm.quotation.write`, `crm.quotation.activate`, `crm.pi.view`, `crm.audit.view`): all Sales roles create/edit Drafts, activate/deactivate quotes, and view/print PIs; `CRM_FINANCE_MANAGER` is read-only; `/crm/audit-logs` uses explicit `require_crm_audit_viewer` (`CRM_ADMIN` only; no silent Global Admin wildcard broadening) |
| **Audit Trail** | `backend/app/audit/*` | `AuditLog.application` defaults to `"BREAKFAST"`; `GET /audit-logs` requires `breakfast.audit.view`; no `entity_type` column or DB/ORM append-only protection | **Extend** `AuditService` (`application="CRM"`, `actor_user_id`, `entity_type`, `version_reference`, `reason`); backfill historical rows requiring **both** verified historical action and matching canonical CRM `entity_type` before enabling `trg_audit_logs_append_only`; add `GET /crm/audit-logs` (`CRM_ADMIN` only) |
| **Frontend Navigation** | `CrmSidebar.jsx`, `App.jsx`, `CollateralPage.jsx` | Separate `Quotations` and `Invoices` sidebar items under `Collateral`; modal-based quotation creation; `CollateralPage` omits Opportunities without quotes | **Update** to unified `Commercial Workspace` nav entry + `/crm/commercial` + dedicated `QuotationFormPage.jsx` |

---

## 3. Target System Architecture

```mermaid
flowchart TB
    subgraph FE ["Frontend (React 19 + Vite)"]
        Nav[CrmSidebar.jsx: Commercial Workspace + Accounts + CRM Audit Logs]
        AccPage[CrmAccountsPage.jsx: 2-Tab Form + Address Sync + Reconciliation]
        CommWS[CommercialWorkspacePage.jsx: Quotations Tab & Proforma Invoices Tab]
        OppShell[OpportunityContextPanel + Version History Grids]
        QForm[QuotationFormPage.jsx: Dedicated Draft/Version Editor]
        ActDialog[ActivationConfirmModal & ActiveConflictModal]
        PIPage[InvoiceDetailPage.jsx: Locked Read-Only PI Viewer + Print]
        CrmAudit[CrmAuditLogsPage.jsx: CRM_ADMIN Only]
    end

    subgraph API ["Backend FastAPI Routers (/api/v1 & /api)"]
        CrmRouter[crm/router.py: Accounts, Contacts, Leads, Opps, Commercial Workspace, Quotations, Audit]
        CatRouter[crm/catalogue_router.py: Categories, Masters, Services, Packages ONLY]
        InvRouter[crm/invoice_router.py: PIs Read/Render, Preview, Company Settings]
    end

    subgraph SVC ["Backend Domain Services"]
        AccSvc[CrmService: Structured Addresses + DEC-04 Inheritance + Advisory-Locked Cycle Guard]
        QuoteSvc[CommercialLifecycleService: Draft CRUD, Versioning, Explicit Conflict Deactivate, Atomic Idempotent Activate]
        InvSvc[ProformaInvoiceService: Concurrency-Safe PI Generation + Strict Snapshot Rendering]
        FinCalc[FinancialCalculator: Single Authoritative Decimal GST Engine]
        AudSvc[AuditService: Append-Only Module-Tagged Audit]
    end

    subgraph DB ["PostgreSQL / SQLite (ORM + DB Immutability & Append-Only Guards)"]
        TAcc[(accounts)]
        TQuote[(crm_opportunity_quotations + items)]
        TPI[(crm_proforma_invoices + revisions + items)]
        TSeq[(crm_sequences)]
        TAud[(audit_logs)]
    end

    AccPage --> CrmRouter --> AccSvc --> TAcc & AudSvc
    CommWS & OppShell & QForm & ActDialog --> CrmRouter --> QuoteSvc
    QuoteSvc --> FinCalc
    QuoteSvc --> InvSvc
    QuoteSvc --> TQuote & AudSvc
    PIPage --> InvRouter --> InvSvc --> TPI & TSeq
    CrmAudit --> CrmRouter --> AudSvc --> TAud
```
