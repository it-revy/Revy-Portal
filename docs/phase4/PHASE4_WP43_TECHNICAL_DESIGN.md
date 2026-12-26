# REVY Portal — `WP-4.3` Technical Design: Consultancy Activation & Milestones

**Document ID:** `PHASE4_WP43_TECHNICAL_DESIGN`  
**Date:** 2026-12-05  
**Work Package:** `WP-4.3` — Consultancy Engagement Activation & Milestones *(Gated on `WP-4.0`, `D-01`, `D-02`)*  
**Current Schema Baseline:** Alembic Head `f5a6b7c8d9e0` (`71/71` tables on Neon PostgreSQL `18.7`)  
**Implementation Status:** **DESIGN COMPLETE — EXECUTION LOCKED PENDING WRITTEN `D-01` & `D-02` APPROVALS + `BLK-01` CLOSURE**  

> [!IMPORTANT]
> **Governance & Architecture Rule:** This design reuses REVY Portal's existing FastAPI, SQLAlchemy, Alembic (`revy_migration_owner`), least-privilege PostgreSQL (`revy_app_user`), RBAC (`require_permission` + role guards), `AuditService`, and React/Vite CRM architecture. Where business choices under `D-01` and `D-02` remain pending, alternative policy hooks are **explicitly parameterized** so zero unapproved business rules are invented.

---

## 1. Inspected Baseline & Identified Architectural Gaps

Direct code inspection on `2026-12-05` verified the following baseline across backend, database ACLs, frontend, and tests:

| Layer | Existing Implementation Inspected | Gap / Defect for `WP-4.3` |
|---|---|---|
| **Opportunity Model & PO Field** | [model.py#L160-L240](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/app/crm/model.py#L160-L240) defines `Opportunity` with free-text `sub_status` (`VARCHAR(255)`), `requirement_types`, `stage_history`, and relationship `consulting_engagements`. | `sub_status` is updated via `update_opportunity()` (`service.py#L4797`) as unvalidated free text by any `crm.lead.edit` user; no dedicated PO verification metadata (`po_number`, `po_received_at`, `po_verified_by_id`) or `PO Received` commitment gate exists. |
| **Consulting Engagement Entity** | [model.py#L533-L575](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/app/crm/model.py#L533-L575) defines `crm_consulting_engagements` (`engagement_id` `ENG-xxxxx`, `account_id`, `contact_id`, `lead_id`, `opportunity_id`, `title`, `scope_description`, `contract_start_date`, `contract_end_date`, `duration_months`, `agreed_fee`, `billing_arrangement`, `status`, `renewal_history`). | Missing `lead_consultant_user_id`, `activated_by_id`, `activated_at`, `completed_at`, `terminated_at`, `termination_reason`, `created_by_id`, `updated_by_id`, and a database `CHECK` constraint enforcing allowed `status` values (`Draft`, `Active`, `Completed`, `Terminated`, `Renewed`). |
| **Milestone Entity** | [model.py#L741-L768](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/app/crm/model.py#L741-L768) defines `crm_milestones` (`milestone_id` `MLS-xxxxx`, `opportunity_id`, `workstream_type`, `workstream_id`, `title`, `planned_start_date`, `due_date`, `status`, `completed_at`, `completion_notes`, `assigned_to_user_id`, `created_by_id`, `updated_by_id`). | `workstream_id` has no FK/validation tying `workstream_type='consulting'` to `crm_consulting_engagements.id`; missing sign-off actor columns (`signed_off_by_id`) if ops sign-off is distinct from `updated_by_id`. |
| **Requirement Routing Service** | `route_opportunity_requirements()` ([service.py#L5109-L5189](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/app/crm/service.py#L5109-L5189)) uses `with_for_update(of=Opportunity)` and idempotently inserts `ConsultingEngagement(status="Draft")`, `SampleSubmission(status="Received")`, and `ProductTransaction(status="Pending")`. | **Ungated on `PO Received` (`D-01`)**; still creates `SampleSubmission(status="Received")` directly from CRM without Lab Admin intake (`D-03`) and `ProductTransaction` without canonical SKU (`D-07`). |
| **Consultancy Service & Helper** | `CrmService.create_consulting_engagement()` ([service.py#L6524-L6551](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/app/crm/service.py#L6524-L6551)) and module-level `create_consulting_engagement()` ([service.py#L6719-L6746](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/app/crm/service.py#L6719-L6746)). | No listing, detail, update, assignment, activation, completion, or termination methods exist; callers can inject `status="Active"` directly (and module-level helper defaults to `status="Active"`); zero RBAC or audit logging. |
| **Milestone Service & Router** | [router.py#L1330-L1464](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/app/crm/router.py#L1330-L1464); [service.py#L5220-L5462](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/app/crm/service.py#L5220-L5462). | Guarded by `crm.lead.view` / `crm.lead.edit`; allows any CRM writer to move `Completed <-> In Progress` without requiring `ConsultingEngagement.status == 'Active'` or ops sign-off (`D-02`). |
| **RBAC & Roles** | [init_roles.py](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/app/core/init_roles.py), [init_modules.py#L121-L149](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/app/core/init_modules.py#L121-L149), [permissions.py](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/app/crm/permissions.py). | Global roles are `IT_ADMIN` and `DIRECTOR` (`*`); CRM module roles are `CRM_ADMIN`, `CRM_SALES_MANAGER`, `CRM_SALES_EXECUTIVE`, `CRM_SALES_COORDINATOR`, `CRM_FINANCE_MANAGER`. **No `OPERATIONS_HEAD` role or `crm.consulting.*` permissions exist.** |
| **DB Role Grants (`revy_app_user`)** | [test_pg_phase3_full_security_and_lifecycle.py#L120,L154](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/tests/test_pg_phase3_full_security_and_lifecycle.py#L120-L155). | `revy_app_user` holds `SELECT, INSERT, UPDATE` on `crm_consulting_engagements` and `SELECT, INSERT, UPDATE, DELETE` on `crm_milestones`. Future migrations must preserve least-privilege grants. |
| **Audit Service** | [audit/service.py#L8-L38](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/app/audit/service.py#L8-L38). | `_ACTION_ENTITY_HINTS` lacks `"CRM_CONSULTING_"` -> `"CONSULTING_ENGAGEMENT"`. |
| **Frontend Workflows** | [OpportunityDetailModal.jsx#L1580-L1980](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/frontend/src/modules/crm/components/OpportunityDetailModal.jsx#L1580-L1980), [CrmOpportunityDetailPage.jsx](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/frontend/src/pages/CrmOpportunityDetailPage.jsx), [CrmOpportunityEditPage.jsx#L994-L1004](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/frontend/src/pages/CrmOpportunityEditPage.jsx#L994-L1004). | Workstream cards are read-only; no `PO Received` verification action, no Activate/Assign Consultant modal, and `CrmOpportunityDetailPage.jsx` lacks Workstream/Milestone tabs. |
| **Existing Tests** | [test_crm_phase4_routing.py](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/tests/test_crm_phase4_routing.py) (`7` tests) & [test_crm_phase4_milestones.py](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/tests/test_crm_phase4_milestones.py) (`4` tests). *(Executed offline `2026-12-05`: `11 passed, 3 warnings`).* | Tests expect ungated pre-PO routing (including immediate `SampleSubmission` & `ProductTransaction`) and Sales-driven milestone completion without an active engagement. |

---

## 2. Database Schema & Migration Design *(Off `f5a6b7c8d9e0`)*

All schema updates will live in **one linear Alembic revision** branched cleanly off `f5a6b7c8d9e0`, executed exclusively via `MIGRATION_DATABASE_URL` (`revy_migration_owner`) **after** Neon PITR `T0` confirmation, using unqualified DDL (`no public.` prefix) so both Neon and PG schema-isolated tests (`test_p3_<hex_run_id>` / `test_p4_<hex_run_id>`) run cleanly.

### 2.1 `crm_opportunities` *(Conditional on `D-01` Option B vs Option A)*
- **Always needed (`D-01`):** Normalize `PO Received` tracking so free-text `sub_status` cannot silently impersonate verified PO commitment if structured verification is approved:
  - `po_verified` (`Boolean`, nullable=False, server_default=`false`) — or computed/synchronized from structured PO columns
  - `po_number` (`String(100)`, nullable=True) *(only if `D-01.a` = Option B)*
  - `po_date` (`Date`, nullable=True) *(if `D-01.a` = Option B)*
  - `po_file_id` (`String(36)`, `FK files.id ON DELETE SET NULL`, nullable=True) *(if `D-01.a` = Option B)*
  - `po_verified_at` (`DateTime`, nullable=True)
  - `po_verified_by_id` (`String(36)`, `FK users.id ON DELETE SET NULL`, nullable=True)

### 2.2 `crm_consulting_engagements` *(Additive Migration)*
Add governance, assignment, activation, and audit columns to `crm_consulting_engagements`:
- `lead_consultant_user_id` (`String(36)`, `FK users.id ON DELETE SET NULL`, nullable=True, indexed)
- `activated_by_id` (`String(36)`, `FK users.id ON DELETE SET NULL`, nullable=True)
- `activated_at` (`DateTime`, nullable=True)
- `completed_by_id` (`String(36)`, `FK users.id ON DELETE SET NULL`, nullable=True)
- `completed_at` (`DateTime`, nullable=True)
- `terminated_by_id` (`String(36)`, `FK users.id ON DELETE SET NULL`, nullable=True)
- `terminated_at` (`DateTime`, nullable=True)
- `termination_reason` (`Text`, nullable=True)
- `activation_notes` (`Text`, nullable=True)
- `created_by_id` (`String(36)`, `FK users.id ON DELETE SET NULL`, nullable=True)
- `updated_by_id` (`String(36)`, `FK users.id ON DELETE SET NULL`, nullable=True)
- **Constraints:**
  - `ck_crm_consulting_status`: `status IN ('Draft', 'Active', 'Completed', 'Terminated', 'Renewed')`
  - `ck_crm_consulting_agreed_fee_non_negative`: `agreed_fee >= 0`
  - Unique partial index (PostgreSQL) `uq_crm_consulting_active_per_opp` *(if business confirms 1 active engagement per opportunity; parameterizable via `D-02`)*

### 2.3 `crm_milestones` *(Targeted Hardening)*
- Preserve all existing columns on `crm_milestones`.
- Add `signed_off_by_id` (`String(36)`, `FK users.id ON DELETE SET NULL`, nullable=True) to distinguish the delivery executor (`updated_by_id`) from the sign-off approver if `D-02.e` selects Director / Ops Head approval.
- Add partial/composite index `(workstream_type, workstream_id)` to speed consulting engagement milestone queries.
- Add `ck_crm_milestones_status`: `status IN ('Pending', 'In Progress', 'Completed', 'Cancelled')`.

### 2.4 Least-Privilege Role Grants (`revy_app_user`)
- Existing `GRANT SELECT, INSERT, UPDATE ON crm_consulting_engagements TO revy_app_user` and `GRANT SELECT, INSERT, UPDATE, DELETE ON crm_milestones TO revy_app_user` remain intact (no schema change breaks existing ACL tests in `test_pg_phase3_full_security_and_lifecycle.py`).
- Update `test_pg_phase3_full_security_and_lifecycle.py` (or add a dedicated WP-4.3 PG integration suite) to assert schema/ACL/trigger integrity off `f5a6b7c8d9e0`.

---

## 3. Core Workflow & State Machine Design

### 3.1 `PO Received` Commitment Validation (`D-01`)
1. **Verified `PO Received` Helper (`_is_opportunity_po_verified(opp)`):**
   - Checks that `opp.sub_status == "PO Received"` **and** `opp.po_verified is True` (and if `D-01.a = Option B`, `opp.po_number` is non-empty).
   - **Guard on `update_opportunity()` (`service.py#L4797`):** Reject direct free-text mutation of `sub_status` to `"PO Received"` via generic `PUT /opportunities/{id}` unless invoked through the authorized PO verification workflow (returns `400/403` `PO_VERIFICATION_ENDPOINT_REQUIRED`), preventing bypass of PO evidence & verifier RBAC.
2. **Explicit Verification Action (`verify_opportunity_po_received()`):**
   - Validates `Opportunity` exists and is not `Lost` (`409 CONFLICT` if `Lost`).
   - Validates actor holds the `D-01.b`-approved permission (`crm.opportunity.po_verify`).
   - Validates any `D-01.c` precondition (e.g., open vs. PI issued / Won — parameterized on `D-01.c` approval).
   - Sets `opp.sub_status = "PO Received"`, `opp.po_verified = True`, `opp.po_verified_by_id = actor.id`, `opp.po_verified_at = now_utc`, optional `po_number`/`po_date`/`po_file_id`.
   - Inserts an `OpportunityStageHistory` entry (`triggering_event="PO_RECEIVED_VERIFIED"`) and `AuditLog` (`CRM_OPPORTUNITY_PO_VERIFIED`).

### 3.2 `route_opportunity_requirements()` Refactor (`D-01`)
Replacing the un-gated logic at [service.py#L5109-L5189](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/app/crm/service.py#L5109-L5189):
1. Acquire row lock (`with_for_update(of=Opportunity)`). Reject `Lost` opportunities (`409 OPPORTUNITY_LOST`).
2. **Commitment Gate:** Check `_is_opportunity_po_verified(opp)`. Until verified, fail closed with `409 Conflict` (`error_code="PO_RECEIVED_REQUIRED"`).
3. **Requirement Scope Handling (`WP-4.3` Boundary — Preserving Category 3 Deferrals):**
   - For `"Consulting"`: Idempotently create `ConsultingEngagement` **strictly in `status="Draft"`** with `created_by_id=actor.id`.
   - For `"Sample Testing"` / `"Product"`: **Do NOT create `SampleSubmission(status="Received")` or live IMS `ProductTransaction` during `WP-4.3`.** Until `D-03`/`D-06` (`WP-4.1`) and `D-07` (`WP-4.2`) are approved and implemented, either return a clear `409 Conflict` (`WORKSTREAM_DEFERRED_PENDING_APPROVAL`) when routing deferred types, or record non-operational requisition intent only if explicitly approved under `D-01.d` — eliminating the dangerous silent creation of `SampleSubmission(status="Received")` today!

### 3.3 Consultancy Engagement State Machine & Assignment (`D-02`)

```
                       [Sales / Authorized post-PO]
                                    │
                                    ▼
                                ┌───────┐
                                │ Draft │
                                └───┬───┘
                                    │  activate()
                                    │  [Requires: DIRECTOR or OPERATIONS_HEAD;
                                    │   Requires: lead_consultant_user_id set*]
                                    ▼
                                ┌────────┐
         ┌──────────────────────┤ Active ├──────────────────────┐
         │ complete()           └────────┘     terminate()      │ renew()
         │ [Ops/Director;                      [Ops/Director;   │ [Ops/Director]
         │  all required                       mandatory reason]│
         ▼  milestones closed*]                ▼                ▼
   ┌───────────┐                         ┌────────────┐    ┌─────────┐
   │ Completed │                         │ Terminated │    │ Renewed │
   └───────────┘                         └────────────┘    └─────────┘
```
*\*Starred preconditions follow final written `D-02.d` / `D-02.e` approval.*

Key invariants enforced in service + schema + DB:
- **No Direct `Active` Creation:** Override `ConsultingEngagementCreate.status` to reject or force `"Draft"` (`CrmService.create_consulting_engagement()` and module-level `create_consulting_engagement()` at `service.py#L6524, L6719` must reject non-`"Draft"` statuses with `400/403` and audit all creations).
- **Segregation of Duty on Activation:** Sales roles (`CRM_SALES_EXECUTIVE`, `CRM_SALES_COORDINATOR`, `CRM_SALES_MANAGER`) can create/edit `Draft` fields (title, scope, dates, billing arrangement, agreed fee) and tag opportunity requirements, **never** transition `Draft -> Active` (`403 PERMISSION_DENIED`).
- **Lead Consultant Assignment (`assign_lead_consultant()`):**
  - Requires `crm.consulting.assign` (restricted per `D-02.c/d` to Director / Operations Head, optionally `CRM_ADMIN`).
  - Validates target user exists and is `is_active=True` (plus department/role check if specified in `D-02.d`).
  - Can occur while `Draft` (before activation) or while `Active` (reassignment with mandatory reason & audit entry).
- **Draft Lock After Activation:** Once `Active`, commercial parameters (`agreed_fee`, `opportunity_id`, `account_id`) are locked against casual Sales edits (`409 ENGAGEMENT_LOCKED_AFTER_ACTIVATION`); changes require Operations Head / Director authority and audit logging.

### 3.4 Milestone Governance Integration (`crm_milestones`)
- Milestones with `workstream_type == "consulting"` must reference a valid `ConsultingEngagement.id` (`workstream_id`) belonging to the same `opportunity_id` (validated on create/update; returns `400/404` otherwise).
- **Execution Gate (`D-02.e`):**
  - Moving a consulting milestone to `In Progress` or `Completed` requires linked `ConsultingEngagement.status == "Active"` (`409 CONSULTING_ENGAGEMENT_NOT_ACTIVE` otherwise).
  - Completing a consulting milestone (`status="Completed"`) checks `D-02.e` sign-off role (`DIRECTOR` / `OPERATIONS_HEAD` and/or assigned Lead Consultant), populates `completed_at` & `signed_off_by_id`, and rejects silent edits on milestones whose engagement is `Completed` or `Terminated`.

---

## 4. Authorization & RBAC Architecture (`dependencies.py`, `init_roles.py`, `init_modules.py`)

Reusing the existing DB-backed RBAC system:
1. **New Permissions (added idempotently in `init_roles.py`):**
   - `crm.opportunity.po_verify` — Verify `PO Received` commitment on an Opportunity
   - `crm.consulting.view` — View Consulting Engagements & delivery assignments
   - `crm.consulting.draft` — Create & update `Draft` Consulting Engagements
   - `crm.consulting.assign` — Assign/reassign Lead Consultant
   - `crm.consulting.activate` — Activate (`Draft -> Active`), Complete, Terminate, or Renew Consulting Engagements
   - `crm.milestone.approve` — Approve/sign off `Completed` consulting milestones *(if `D-02.e` separates execution from Ops sign-off)*
2. **Role Mapping (`init_modules.py` + `init_roles.py` — Parameterized on `D-02.a`):**
   - `DIRECTOR` (global role `*`) and `IT_ADMIN` retain global access unless explicit `OPERATIONS_HEAD`-only segregation is requested.
   - If `D-02.a` selects Option A: add **`OPERATIONS_HEAD`** (or `CRM_OPS_HEAD` in `init_modules.py` + `init_roles.py`) holding `crm.consulting.*`, `crm.opportunity.view`, `crm.lead.view`, `crm.milestone.approve`.
   - `CRM_SALES_MANAGER`, `CRM_SALES_EXECUTIVE`, `CRM_SALES_COORDINATOR`: granted `crm.consulting.view` and `crm.consulting.draft` (and `crm.opportunity.po_verify` for `CRM_SALES_MANAGER` only if `D-01.b` approves); **explicitly excluded from `crm.consulting.activate` and `crm.consulting.assign`**.
   - `CRM_FINANCE_MANAGER`: read-only `crm.consulting.view`.
3. **Router + Service Double Enforcement:** Endpoints use `Depends(require_permission(...))` **and** service methods verify role/ownership constraints directly so direct service calls cannot bypass FastAPI dependencies.

---

## 5. Audit History Design (`backend/app/audit/service.py`)

1. Register `"CRM_CONSULTING_": "CONSULTING_ENGAGEMENT"` in `_ACTION_ENTITY_HINTS` ([audit/service.py#L8-L38](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/app/audit/service.py#L8-L38)).
2. Log every state-changing action with `application="CRM"`, `performed_by_employee_id`, `role_used`, and structured `target_info` (before/after state, actor, reason):
   - `CRM_OPPORTUNITY_PO_VERIFIED` (`opportunity_id`, `po_number`, `old_sub_status`, `new_sub_status`)
   - `CRM_CONSULTING_DRAFT_CREATED` (`engagement_id`, `opportunity_id`, `agreed_fee`)
   - `CRM_CONSULTING_DRAFT_UPDATED` (`engagement_id`, `changes`)
   - `CRM_CONSULTING_CONSULTANT_ASSIGNED` (`engagement_id`, `old_consultant_id`, `new_consultant_id`, `reason`)
   - `CRM_CONSULTING_ACTIVATED` (`engagement_id`, `opportunity_id`, `lead_consultant_user_id`, `activation_notes`)
   - `CRM_CONSULTING_COMPLETED` / `CRM_CONSULTING_TERMINATED` / `CRM_CONSULTING_RENEWED` (`engagement_id`, `old_status`, `new_status`, `reason`)
   - `CRM_MILESTONE_SIGNED_OFF` (`milestone_id`, `engagement_id`, `signed_off_by_id`)
3. Preserve audit write resilience while ensuring immutable audit visibility remains restricted per `P3-DEC-07` (`require_crm_audit_viewer`).

---

## 6. API Contract & Validation Design (`router.py` & `schema.py`)

All endpoints under `/api/v1/crm` follow existing camelCase response envelopes (`{"success": True, ...}`):

| Method & Path | Permission | Purpose & Key Validations |
|---|---|---|
| `POST /opportunities/{opportunity_id}/po-received` | `crm.opportunity.po_verify` | Marks `PO Received`, records PO fields (`poNumber`, `poDate`, `poFileId`, `remarks` per `D-01`), audits, appends `OpportunityStageHistory`. |
| `POST /opportunities/{opportunity_id}/route-requirements` | `crm.lead.edit` *(or `crm.opportunity.edit`)* | Requires verified `PO Received` (`409 PO_RECEIVED_REQUIRED`); idempotently creates `ConsultingEngagement(status="Draft")`. Rejects/defers unapproved LIMS/IMS auto-creation. |
| `GET /consulting-engagements` | `crm.consulting.view` | Filterable list (`status`, `opportunityId`, `leadConsultantUserId`, `unassignedOnly`). |
| `GET /consulting-engagements/{engagement_id}` | `crm.consulting.view` | Full engagement detail including account, opportunity, PO verification state, lead consultant, activation actor/timestamp, and linked milestones. |
| `POST /consulting-engagements` | `crm.consulting.draft` | Creates `Draft` engagement only (rejects `status != 'Draft'` with `400`), validates `opportunityId`/`accountId` and `PO Received` if linked to an opportunity. |
| `PUT /consulting-engagements/{engagement_id}` | `crm.consulting.draft` | Updates scope/title/dates/agreedFee/billingArrangement strictly while `status == 'Draft'`. |
| `POST /consulting-engagements/{engagement_id}/assign-consultant` | `crm.consulting.assign` | Assigns/reassigns active `leadConsultantUserId` (`400/404` on invalid/inactive user). |
| `POST /consulting-engagements/{engagement_id}/activate` | `crm.consulting.activate` | Transitions `Draft -> Active`; enforces `lead_consultant_user_id` presence (`409 CONSULTANT_ASSIGNMENT_REQUIRED` per `D-02.d`), verified `PO Received`, contract dates/fee checks. |
| `POST /consulting-engagements/{engagement_id}/status` | `crm.consulting.activate` | Transitions `Active -> Completed | Terminated | Renewed`; requires `reason` on `Terminated` (`400`); optionally checks open consulting milestones before `Completed` (`D-02.f`). |

**Consistent Error Handling:** Reuse `AppException` subclasses (`NotFoundError -> 404`, `PermissionDeniedError -> 403`, `ValidationError -> 400`, `ConflictError -> 409`) with machine-readable `error_code` (`PO_RECEIVED_REQUIRED`, `CONSULTING_NOT_ACTIVE`, `CONSULTANT_ASSIGNMENT_REQUIRED`, `ENGAGEMENT_LOCKED`, `INVALID_TRANSITION`).

---

## 7. Frontend Workflow Design (`frontend/src/`)

Reusing existing `AuthContext`, `crmService.js`, `CrmSidebar.jsx`, `OpportunityDetailModal.jsx`, and `CrmOpportunityDetailPage.jsx`:

1. **API Client ([crmService.js](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/frontend/src/services/crmService.js)):** Add `verifyOpportunityPoReceived`, `getConsultingEngagements`, `getConsultingEngagement`, `createConsultingEngagement`, `updateConsultingEngagement`, `assignLeadConsultant`, `activateConsultingEngagement`, `transitionConsultingStatus`.
2. **Opportunity Detail Modal & Detail Page ([OpportunityDetailModal.jsx](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/frontend/src/modules/crm/components/OpportunityDetailModal.jsx) & [CrmOpportunityDetailPage.jsx](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/frontend/src/pages/CrmOpportunityDetailPage.jsx)):**
   - **Overview Tab (`PO Received` Verification Card):** Replace casual free-text `"PO Received"` reliance with a verified PO badge (`Verified` / `Pending PO`) and a `"Verify PO Received"` modal/button visible strictly when `hasPermission('crm.opportunity.po_verify')`.
   - **Routing Tab (`L1580-1735`):** Disable/annotate `"Route to Workstreams"` cleanly when `PO Received` is unverified; replace placeholder green banner copy with accurate pre-PO & Consulting activation guardrails; add **Consultancy Engagement Action Controls** inside the `consulting` workstream card:
     - Displays `status` pill (`Draft` / `Active` / `Completed` / `Terminated`), `Lead Consultant` name, and `Activated By / At`.
     - If `hasPermission('crm.consulting.assign')`: shows Lead Consultant selector + Save.
     - If `hasPermission('crm.consulting.activate')` and `status === 'Draft'`: shows `"Activate Engagement"` confirmation modal; if unauthorized (e.g., Sales user), action stays hidden/disabled with explanatory role hint.
   - **Milestones Tab (`L1737-1980`):** Support filtering/linking milestones to the routed `ConsultingEngagement`, block/disable `In Progress`/`Completed` controls while engagement is `Draft`, and gate `Mark Completed` UI action per `D-02.e` permission. Also expose Workstreams & Milestones tabs inside `CrmOpportunityDetailPage.jsx` for navigation parity.
3. **Consultancy Operations Queue Page (`frontend/src/pages/crm/ConsultingEngagementsPage.jsx` + `/crm/consulting` route):**
   - Dedicated queue in `App.jsx` & `CrmSidebar.jsx` (permission `crm.consulting.view`) enabling Operations Head / Director to filter **Pending Activation (`Draft`)**, **Unassigned Consultant**, and **Active Engagements** across all Opportunities in one view.

---

## 8. Test & Verification Plan *(Post-Authorization Execution)*

Once `WP-4.0` (`BLK-01`) and `D-01`/`D-02` written approvals are signed:
1. **Alembic Migration & PG Isolation Tests:** Verify clean `upgrade` -> `downgrade` -> `upgrade` off `f5a6b7c8d9e0` inside `test_p4_<hex_run_id>` (asserting `0` multi-heads, `0` `public.` DDL references, `revy_app_user` least-privilege ACLs, and `crm_consulting_engagements` `DELETE` denial).
2. **Backend Integration & RBAC Negative Tests (`test_wp43_consultancy_lifecycle.py`):**
   - `PO Received` gate: `route-requirements` fails `409 PO_RECEIVED_REQUIRED` before PO verification; free-text `PUT /opportunities/{id}` cannot spoof `PO Received`; authorized verifier succeeds & audits `CRM_OPPORTUNITY_PO_VERIFIED`.
   - Segregation of duty: Sales Executive/Manager can create/update `Draft` engagement, gets `403` attempting `/activate`, `/assign-consultant`, `/status`; legacy `create_consulting_engagement(status="Active")` fails/forces `Draft`.
   - Activation preconditions: `/activate` fails `409` without Lead Consultant (per `D-02.d`), succeeds under Director / Ops Head, locks `agreedFee` edits post-activation.
   - Milestone gate: Consulting milestone cannot move to `In Progress`/`Completed` while engagement is `Draft` (`409`); sign-off RBAC and audit trail verified.
   - Concurrency test (`Barrier`): simultaneous `route-requirements` or `activate` calls remain idempotent/safe without duplicate engagements or double activation.
3. **Reconcile Legacy Phase 4B/4C Tests:** Update [test_crm_phase4_routing.py](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/tests/test_crm_phase4_routing.py) (`7` tests) and [test_crm_phase4_milestones.py](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/tests/test_crm_phase4_milestones.py) (`4` tests) per signed `D-01`/`D-02` fixtures.
4. **Frontend Quality & Interactive Browser E2E:** Run `oxlint`, `vite build`, and live-Neon Chrome CDP E2E covering Sales pre-PO block -> PO verification -> Consulting Draft -> Ops Head assignment & activation -> Milestone completion -> Audit verification.
