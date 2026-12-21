import { describe, it } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';

describe('MIS Module Implementation & Permissions Verification', () => {
  it('Verifies CentralPortalPage enables MIS card and navigates to /mis/daily', () => {
    const portal = fs.readFileSync('frontend/src/pages/CentralPortalPage.jsx', 'utf8');
    assert.match(portal, /id:\s*'mis'[\s\S]*?isClickable:\s*true/, 'MIS card must be clickable');
    assert.match(portal, /navigate\('\/mis\/daily'\)/, 'MIS card click must navigate to /mis/daily');
  });

  it('Verifies App.jsx registers all MIS routes inside MisLayout', () => {
    const app = fs.readFileSync('frontend/src/App.jsx', 'utf8');
    assert.match(app, /path="\/mis\/daily"/, 'Must register /mis/daily');
    assert.match(app, /path="\/mis\/my-history"/, 'Must register /mis/my-history');
    assert.match(app, /path="\/mis\/department"/, 'Must register /mis/department');
    assert.match(app, /path="\/mis\/report"/, 'Must register /mis/report');
    assert.match(app, /path="\/mis\/audit-history"/, 'Must register /mis/audit-history');
    assert.match(app, /path="\/mis\/team"/, 'Must register /mis/team');
  });

  it('Verifies ReopenMisModal enforces the 2 reopen choices (Status & Remarks vs Planned Activities)', () => {
    const modal = fs.readFileSync('frontend/src/components/mis/ReopenMisModal.jsx', 'utf8');
    assert.match(modal, /STATUS_REMARKS/, 'Must support STATUS_REMARKS reopen scope');
    assert.match(modal, /ACTIVITY/, 'Must support ACTIVITY reopen scope');
  });

  it('Verifies MisReviewPage and MisConsolidatedReportPage have NO editing inputs for seniors (reopen only)', () => {
    const review = fs.readFileSync('frontend/src/pages/mis/MisReviewPage.jsx', 'utf8');
    assert.doesNotMatch(review, /updateActivities|updateStatusAndRemarks/, 'Senior review page must never call edit APIs');
    assert.match(review, /reopenRecord/, 'Senior review page uses reopenRecord');

    const report = fs.readFileSync('frontend/src/pages/mis/MisConsolidatedReportPage.jsx', 'utf8');
    assert.doesNotMatch(report, /updateActivities|updateStatusAndRemarks/, 'Consolidated report page must never edit another user MIS');
    assert.match(report, /Experiment \/ Activity Planned/, 'Consolidated report matches Excel headers');
    assert.match(report, /Assigned To/, 'Consolidated report has Assigned To column');
    assert.match(report, /Progress Update/, 'Consolidated report has Progress Update column');
    assert.match(report, /Remarks/, 'Consolidated report has Remarks column');
    assert.match(report, /Absences \/ On Leave/, 'Consolidated report includes Absence block');
  });

  it('Verifies MisAuditHistoryPage displays MIS History with Submitted/Resubmitted rows & reopen/diff dropdown without 45-day UI mention', () => {
    const audit = fs.readFileSync('frontend/src/pages/mis/MisAuditHistoryPage.jsx', 'utf8');
    assert.match(audit, /title="MIS History"/, 'MIS History page has MIS History title');
    assert.doesNotMatch(audit, /45-Day|45 days|audit history|audit records/i, 'MIS History UI must not mention 45 days or audit history');
    assert.doesNotMatch(audit, /Retained Until/, 'Retained Until column must be removed');
    assert.match(audit, /Reopened By:/, 'Resubmitted dropdown shows who reopened');
    assert.match(audit, /When Reopened:/, 'Resubmitted dropdown shows when reopened');
    assert.match(audit, /Previous Value/, 'Resubmitted dropdown shows Previous Value');
    assert.match(audit, /After Value/, 'Resubmitted dropdown shows After Value');
  });

  it('Verifies MisDailyEntryPage & MisReviewPage reflect updated MIS UX rules', () => {
    const daily = fs.readFileSync('frontend/src/pages/mis/MisDailyEntryPage.jsx', 'utf8');
    assert.match(daily, /department administrator/, 'Lock message references department administrator');
    assert.match(daily, /Submit Status & Remarks/, 'Two-stage submit uses Submit Status & Remarks');

    const review = fs.readFileSync('frontend/src/pages/mis/MisReviewPage.jsx', 'utf8');
    assert.match(review, /Administrator Action/, 'Table header uses Administrator Action');
    assert.match(review, /label="MIS Status"/, 'Status filter uses MIS Status');
    assert.doesNotMatch(review, /View Scope/, 'View Scope filter is removed');
    assert.doesNotMatch(review, /All \(Lab, IT, Admin\)/, 'Department All option does not list (Lab, IT, Admin)');
  });
});
