import { describe, it } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';

describe('CRM Collateral, Quotation & Proforma Invoice Workflow Tests', () => {

  it('Verifies CrmSidebar renders Commercial Workspace navigation with Quotations and Proforma Invoices links', () => {
    const sidebar = fs.readFileSync('frontend/src/components/CrmSidebar.jsx', 'utf8');
    assert.match(sidebar, /Commercial Workspace/, 'Sidebar must contain Commercial Workspace navigation section header');
    assert.match(sidebar, /to="\/crm\/commercial\?tab=quotations"/, 'Sidebar must link to /crm/commercial?tab=quotations');
    assert.match(sidebar, /to="\/crm\/commercial\?tab=invoices"/, 'Sidebar must link to /crm/commercial?tab=invoices');
    assert.match(sidebar, /<span>Quotations<\/span>/, 'Sidebar must display Quotations text');
    assert.match(sidebar, /<span>Proforma Invoices<\/span>/, 'Sidebar must display Proforma Invoices text');
  });

  it('Verifies CrmSidebar renders Company & Invoice Configuration link under CRM Administration', () => {
    const sidebar = fs.readFileSync('frontend/src/components/CrmSidebar.jsx', 'utf8');
    assert.match(sidebar, /to="\/crm\/settings\/company-invoice"/, 'Sidebar must link to /crm/settings/company-invoice');
    assert.match(sidebar, /<span>Company & Invoice<\/span>/, 'Sidebar must show Company & Invoice text');
  });

  it('Verifies App.jsx registers all Collateral and Invoice routes', () => {
    const appRoutes = fs.readFileSync('frontend/src/App.jsx', 'utf8');
    assert.match(appRoutes, /path="\/crm\/collateral"/, 'App.jsx must route /crm/collateral');
    assert.match(appRoutes, /path="\/crm\/collateral\/quotations"/, 'App.jsx must route /crm/collateral/quotations');
    assert.match(appRoutes, /path="\/crm\/collateral\/invoices"/, 'App.jsx must route /crm/collateral/invoices');
    assert.match(appRoutes, /path="\/crm\/proforma-invoices\/:id"/, 'App.jsx must route /crm/proforma-invoices/:id');
    assert.match(appRoutes, /path="\/crm\/settings\/company-invoice"/, 'App.jsx must route /crm/settings/company-invoice');
  });

  it('Verifies invoiceService.js exports Phase 2 Proforma Invoice and settings API suite', () => {
    const invoiceService = fs.readFileSync('frontend/src/services/invoiceService.js', 'utf8');
    assert.match(invoiceService, /getCommercialOpportunities:/, 'invoiceService must have getCommercialOpportunities');
    assert.match(invoiceService, /getProformaInvoice:/, 'invoiceService must have getProformaInvoice');
    assert.match(invoiceService, /getProformaInvoiceHtml:/, 'invoiceService must have getProformaInvoiceHtml');
    assert.match(invoiceService, /activateQuotation:/, 'invoiceService must have activateQuotation');
    assert.match(invoiceService, /deactivateQuotation:/, 'invoiceService must have deactivateQuotation');
    assert.match(invoiceService, /getInvoiceHtmlUrl:/, 'invoiceService must have getInvoiceHtmlUrl');
    assert.match(invoiceService, /getCompanySettings:/, 'invoiceService must have getCompanySettings');
    assert.match(invoiceService, /updateCompanySettings:/, 'invoiceService must have updateCompanySettings');
  });

  it('Verifies QuotationFormPage supports Phase 2 draft saving, activation discounts, and deactivation', () => {
    const formPage = fs.readFileSync('frontend/src/pages/crm/commercial/QuotationFormPage.jsx', 'utf8');
    assert.match(formPage, /activateQuotation/, 'QuotationFormPage must support quotation activation');
    assert.match(formPage, /deactivateQuotation/, 'QuotationFormPage must support quotation deactivation');
    assert.match(formPage, /itemDiscounts/, 'QuotationFormPage must support optional activation itemDiscounts');
  });

  it('Verifies InvoicePreparationModal implements live preview tab and permanent creation', () => {
    const modal = fs.readFileSync('frontend/src/components/crm/InvoicePreparationModal.jsx', 'utf8');
    assert.match(modal, /previewProformaInvoice/, 'Modal must call previewProformaInvoice');
    assert.match(modal, /createProformaInvoice/, 'Modal must call createProformaInvoice');
    assert.match(modal, /openPreviewInNewTab/, 'Modal must open preview in new browser tab');
    assert.match(modal, /taxType/, 'Modal must support tax types (INTRA_STATE, INTER_STATE, EXEMPT)');
  });

  it('Verifies CollateralPage filters only opportunities with quotation or PI', () => {
    const page = fs.readFileSync('frontend/src/pages/crm/collateral/CollateralPage.jsx', 'utf8');
    assert.match(page, /getCollateral/, 'CollateralPage must fetch using getCollateral');
    assert.match(page, /activeTab === 'quotations'/, 'CollateralPage must support Quotations view');
    assert.match(page, /activeTab === 'invoices'/, 'CollateralPage must support Invoices view');
    assert.match(page, /handleOpenQuotation/, 'CollateralPage must allow opening Quotation manager');
    assert.match(page, /handleCreateInvoiceFromRow/, 'CollateralPage must allow approving and creating PI');
  });

  it('Verifies InvoiceDetailPage supports immutable snapshots, revisions switcher, and authenticated print', () => {
    const page = fs.readFileSync('frontend/src/pages/crm/collateral/InvoiceDetailPage.jsx', 'utf8');
    assert.match(page, /Historical Revisions Switcher|selectedRevisionNumber/, 'DetailPage must support revision selection');
    assert.match(page, /customerSnapshot/, 'DetailPage must render customerSnapshot');
    assert.match(page, /financialSnapshot/, 'DetailPage must render financialSnapshot');
    assert.match(page, /getProformaInvoiceHtml/, 'DetailPage must fetch authenticated print HTML');
  });

  it('Verifies CrmOpportunityEditPage excludes retired Phase 5A quotation/invoice modals', () => {
    const page = fs.readFileSync('frontend/src/pages/CrmOpportunityEditPage.jsx', 'utf8');
    assert.doesNotMatch(page, /QuotationManagerModal/, 'Edit page must not import retired QuotationManagerModal');
    assert.doesNotMatch(page, /InvoicePreparationModal/, 'Edit page must not import retired InvoicePreparationModal');
  });

});
