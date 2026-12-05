# REVY Portal — Focused Approval Request: `WP-4.3` Consultancy Activation & Milestones (`D-01` & `D-02`)

**Document ID:** `PHASE4_WP43_APPROVAL_REQUEST`  
**Date:** 2026-12-05  
**Target Work Package:** `WP-4.3` — Consultancy Engagement Activation & Milestones  
**Gating Business Decisions:** **`D-01`** (`PO Received` Commitment Gate) and **`D-02`** (Consultancy Activation & Consultant Assignment)  
**Companion Technical Prerequisite:** `WP-4.0` (`BLK-01` Database Owner `.env` + Neon PITR `T0` in [PHASE4_DB_OWNER_HANDOVER.md](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/docs/phase4/PHASE4_DB_OWNER_HANDOVER.md))  
**Companion Technical Design:** [PHASE4_WP43_TECHNICAL_DESIGN.md](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/docs/phase4/PHASE4_WP43_TECHNICAL_DESIGN.md)  

> [!IMPORTANT]
> **Verification Result (`2026-12-05`):** Neither `D-01` nor `D-02` has written approval anywhere in the repository (`docs/`, `.gsd/`, or workspace). Per REVY Portal governance rules, Engineering cannot invent operational rules or alter existing `route_opportunity_requirements()` / `ConsultingEngagement` / `Milestone` behavior until leadership resolves the specific policy questions below in writing.

---

## 1. Why This Focused Request Is Needed Before `WP-4.3` Coding Starts

Code inspection on `2026-12-05` confirmed five concrete control gaps in the current codebase that cannot be closed safely by guessing:

1. **Pre-PO Requirement Routing (`service.py#L5109-L5189`):** `POST /api/v1/crm/opportunities/{id}/route-requirements` currently allows any `crm.lead.edit` holder at any `Open` stage (without `PO Received`) to create `ConsultingEngagement(status="Draft")`, `SampleSubmission(status="Received")`, and `ProductTransaction(status="Pending")`.
2. **Unrestricted Consultancy Creation Status (`service.py#L6524, L6719`):** `create_consulting_engagement()` allows callers to pass `status="Active"` directly (and its module-level helper defaults to `"Active"`), with no segregation of duty, no Director / Operations Head gate, and no audit log.
3. **Missing Lead Consultant Assignment & Operations Head Role (`model.py#L533`, `init_roles.py`, `init_modules.py`):** `crm_consulting_engagements` has no `lead_consultant_user_id` or activation metadata columns, and the platform currently has `DIRECTOR` / `IT_ADMIN` / `CRM_*` roles but no `OPERATIONS_HEAD` role definition.
4. **No Consulting Lifecycle API / UI (`router.py#L1261-L1301`, `OpportunityDetailModal.jsx#L1677`):** No API endpoints or UI actions exist to list, assign, activate (`Draft -> Active`), complete, or terminate `ConsultingEngagement` records.
5. **Ungated Milestone Lifecycle (`router.py#L1330-L1464`, `service.py#L5256-L5410`):** Any `crm.lead.edit` holder can create and mark milestones `Completed` even when no `PO Received` commitment exists or the consulting engagement is still `Draft` (`test_crm_phase4_routing.py` and `test_crm_phase4_milestones.py` currently pass `11/11` asserting this un-gated Phase 4B/4C behavior).

---

## 2. Specific Decisions Required from Leadership

### Decision `D-01` — `PO Received` Commitment Verification & Routing Gate  
**Approvers:** **Managing Director** & **Head of Sales**

Please select and confirm each sub-rule below:

| # | Open Policy Question | Options / Proposed Choices | Leadership Selection / Remarks |
|---|---|---|---|
| **D-01.a** | **What constitutes a valid `PO Received` commitment on an Opportunity?** | - **Option A:** Normalized `Opportunity.sub_status = "PO Received"` recorded by an authorized verifier.<br>- **Option B:** `sub_status = "PO Received"` **plus** mandatory structured PO fields (`poNumber`, `poDate`) and/or uploaded PO file attachment (`FileMetadata`). | `[ ] Option A`  `[ ] Option B`  `[ ] Other:` __________ |
| **D-01.b** | **Which roles are authorized to mark / verify `PO Received`?** | Select all permitted:<br>- `CRM_SALES_MANAGER`<br>- `CRM_ADMIN`<br>- `CRM_FINANCE_MANAGER`<br>- `DIRECTOR` / `OPERATIONS_HEAD` *(Should `CRM_SALES_EXECUTIVE` be blocked from self-verifying PO?)* | Permitted roles: __________________________<br>Block Sales Executive? `[ ] Yes` `[ ] No` |
| **D-01.c** | **Preconditions on Opportunity before `PO Received` can be recorded?** | - Allowed at any `Open` stage vs. requires `PI Issued` / activated Quotation or `Won` status? | `[ ] Any Open stage`  `[ ] Requires PI/Quote`  `[ ] Won only` |
| **D-01.d** | **Effect on `route_opportunity_requirements()` when `PO Received` is missing:** | - **Option A (Strict Block):** Reject `POST /opportunities/{id}/route-requirements` with `409 Conflict` (`PO_RECEIVED_REQUIRED`) until `PO Received` is verified.<br>- **Option B (Consulting Draft Only):** Allow tag/drafting if specified, or reject all un-gated routing; simultaneously remove un-gated `SampleSubmission(status="Received")` creation (`D-03`) until `WP-4.1`. | `[ ] Option A (Strict Block)`  `[ ] Option B`  Remarks: __________ |
| **D-01.e** | **Legacy `test_crm_phase4_routing.py` disposition:** | Authorize updating the `7` pre-existing routing tests once `D-01` gate is enabled (adding negative pre-PO rejection tests). | `[ ] Authorized` |

---

### Decision `D-02` — Consultancy Activation, Lead Consultant Assignment & Milestone Governance  
**Approvers:** **Managing Director** & **Operations Head**

Please select and confirm each sub-rule below:

| # | Open Policy Question | Options / Proposed Choices | Leadership Selection / Remarks |
|---|---|---|---|
| **D-02.a** | **How is "Operations Head" represented in platform RBAC?** | - **Option A:** Introduce a dedicated role **`OPERATIONS_HEAD`** (or `CRM_OPS_HEAD` module role) alongside **`DIRECTOR`**.<br>- **Option B:** Use existing **`DIRECTOR`** (plus `CRM_ADMIN` if approved) for Consultancy activation without a separate role. | `[ ] Option A (Add OPERATIONS_HEAD)`  `[ ] Option B (DIRECTOR only)` |
| **D-02.b** | **Who may create a `Draft` Consultancy engagement?** | Only Sales (`CRM_SALES_EXECUTIVE`, `CRM_SALES_COORDINATOR`, `CRM_SALES_MANAGER`) + `CRM_ADMIN` / `DIRECTOR` **after** `PO Received` verification; enforce `Draft` initial status everywhere (retire `status="Active"` creation shortcut in `service.py#L6546, L6738`). | `[ ] Approved`  `[ ] Modified:` __________ |
| **D-02.c** | **Who may activate (`Draft -> Active`) a Consulting Engagement?** | - **Option A (Strict Segregation of Duty):** Only **`DIRECTOR`** and **`OPERATIONS_HEAD`**; Sales roles (`CRM_SALES_MANAGER`, `CRM_SALES_EXECUTIVE`, `CRM_SALES_COORDINATOR`) are **strictly blocked (`403`)**.<br>- **Option B:** Also allow `CRM_ADMIN`. | `[ ] Option A (Director/Ops Head only)`  `[ ] Option B (+ CRM_ADMIN)` |
| **D-02.d** | **Mandatory prerequisites for `Draft -> Active` activation:** | Require **Lead Consultant assigned** (`lead_consultant_user_id`), **contract start date**, and **`agreed_fee >= 0` / billing arrangement** before activation? Which users are eligible as Lead Consultant (all active portal users/employees vs. specific role/department)? | Require Lead Consultant? `[ ] Yes` `[ ] No`<br>Eligible pool: __________________________ |
| **D-02.e** | **Who may create/edit Consulting Milestones, and who may sign off `Completed`?** | - Can Sales create planned `Pending` milestones on `Draft`, or only after `Active`?<br>- Must linked Consulting Engagement be `Active` before a milestone moves to `In Progress` / `Completed`?<br>- Who can mark a Consulting milestone `Completed`: **Director / Ops Head only**, **Assigned Lead Consultant + Ops Head/Director**, or existing `CRM_SALES_MANAGER` (`test_crm_phase4_milestones.py`)? | Require `Active` engagement? `[ ] Yes` `[ ] No`<br>Sign-off authority: ______________________ |
| **D-02.f** | **Terminal statuses (`Completed`, `Terminated`, `Renewed`):** | Confirm who may mark an engagement `Completed`, `Terminated` (with mandatory reason), or `Renewed`, and confirm whether `Completed`/`Terminated` locks edits to child consulting milestones. | `[ ] Director / Ops Head only w/ mandatory reason` |

---

## 3. Formal Authorization Block (`WP-4.3`)

Authorizing `WP-4.3` requires:
1. Completion of **Section 2 (`D-01` & `D-02`)** above by the Managing Director, Head of Sales, and Operations Head;
2. Closure of **`WP-4.0` DB prerequisite (`BLK-01`)** via [PHASE4_DB_OWNER_HANDOVER.md](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/docs/phase4/PHASE4_DB_OWNER_HANDOVER.md) (required before creating or applying any `WP-4.3` Alembic migration on Neon).

| Stakeholder | Scope Covered | Approval Status | Name & Signature | Date | Remarks / Conditions |
|---|---|---|---|---|---|
| **Managing Director** | `D-01`, `D-02`, Overall `WP-4.3` Implementation Authorization | **Pending approval** | | | |
| **Head of Sales** | `D-01` (`PO Received` gate & routing impact) | **Pending approval** | | | |
| **Operations Head** | `D-02` (Activation, Lead Consultant assignment & milestone sign-off) | **Pending approval** | | | |
| **Database Owner** | `BLK-01` (`backend/.env` `revy_app_user` + `MIGRATION_DATABASE_URL` + Neon PITR `T0`) | **Pending input** | | | See [PHASE4_DB_OWNER_HANDOVER.md](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/docs/phase4/PHASE4_DB_OWNER_HANDOVER.md) |
