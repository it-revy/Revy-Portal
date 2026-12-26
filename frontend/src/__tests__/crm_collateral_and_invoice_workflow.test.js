import { describe, it } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';

describe('CRM Collateral, Quotation & Proforma Invoice Workflow Tests', () => {

  it('Verifies CrmSidebar renders Quotations and Price Lists links without Commercial Workspace or Proforma Invoices', () => {
    const sidebar = fs.readFileSync('frontend/src/components/CrmSidebar.jsx', 'utf8');
    assert.doesNotMatch(sidebar, /Commercial Workspace/, 'Sidebar must not contain Commercial Workspace navigation section header');
    assert.doesNotMatch(sidebar, /to="\/crm\/proforma-invoices"/, 'Sidebar must not link to retired /crm/proforma-invoices');
    assert.match(sidebar, /to="\/crm\/quotations"/, 'Sidebar must link to /crm/quotations');
    assert.match(sidebar, /to="\/crm\/catalogue\/price-lists"/, 'Sidebar must link to /crm/catalogue/price-lists');
    assert.match(sidebar, /<span>Quotations<\/span>/, 'Sidebar must display Quotations text');
    assert.match(sidebar, /<span>Price Lists<\/span>/, 'Sidebar must display Price Lists text');
  });

  it('Verifies CrmSidebar renders Company & Invoice Configuration link under CRM Administration', () => {
    const sidebar = fs.readFileSync('frontend/src/components/CrmSidebar.jsx', 'utf8');
    assert.match(sidebar, /to="\/crm\/settings\/company-invoice"/, 'Sidebar must link to /crm/settings/company-invoice');
    assert.match(sidebar, /<span>Company & Invoice<\/span>/, 'Sidebar must show Company & Invoice text');
  });

  it('Verifies App.jsx registers Quotation Management and Price List routes and retires obsolete commercial/PI routes', () => {
    const appRoutes = fs.readFileSync('frontend/src/App.jsx', 'utf8');
    assert.match(appRoutes, /path="\/crm\/quotations"/, 'App.jsx must route /crm/quotations');
    assert.match(appRoutes, /path="\/crm\/quotations\/new"/, 'App.jsx must route /crm/quotations/new');
    assert.match(appRoutes, /path="\/crm\/quotations\/:id"/, 'App.jsx must route /crm/quotations/:id');
    assert.match(appRoutes, /path="\/crm\/catalogue\/price-lists"/, 'App.jsx must route /crm/catalogue/price-lists');
    assert.doesNotMatch(appRoutes, /path="\/crm\/commercial"/, 'App.jsx must retire /crm/commercial');
    assert.doesNotMatch(appRoutes, /path="\/crm\/proforma-invoices/, 'App.jsx must retire /crm/proforma-invoices');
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

  it('Verifies preserved legacy QuotationFormPage in legacy/crm_commercial_reference', () => {
    const formPage = fs.readFileSync('frontend/src/legacy/crm_commercial_reference/pages/QuotationFormPage.jsx', 'utf8');
    assert.match(formPage, /activateQuotation/, 'Legacy QuotationFormPage must be preserved');
  });

  it('Verifies preserved legacy InvoicePreparationModal in legacy/crm_commercial_reference', () => {
    const modal = fs.readFileSync('frontend/src/legacy/crm_commercial_reference/components/InvoicePreparationModal.jsx', 'utf8');
    assert.match(modal, /previewProformaInvoice/, 'Legacy InvoicePreparationModal must be preserved');
  });

  it('Verifies preserved legacy CollateralPage in legacy/crm_commercial_reference', () => {
    const page = fs.readFileSync('frontend/src/legacy/crm_commercial_reference/pages/CollateralPage.jsx', 'utf8');
    assert.match(page, /getCollateral/, 'Legacy CollateralPage must be preserved');
  });

  it('Verifies preserved legacy InvoiceDetailPage in legacy/crm_commercial_reference', () => {
    const page = fs.readFileSync('frontend/src/legacy/crm_commercial_reference/pages/InvoiceDetailPage.jsx', 'utf8');
    assert.match(page, /getProformaInvoiceHtml/, 'Legacy InvoiceDetailPage must be preserved');
  });

  it('Verifies CrmOpportunityEditPage excludes retired Phase 5A quotation/invoice modals', () => {
    const page = fs.readFileSync('frontend/src/pages/CrmOpportunityEditPage.jsx', 'utf8');
    assert.doesNotMatch(page, /QuotationManagerModal/, 'Edit page must not import retired QuotationManagerModal');
    assert.doesNotMatch(page, /InvoicePreparationModal/, 'Edit page must not import retired InvoicePreparationModal');
    assert.match(page, /updateOpportunity/, 'Original CrmOpportunityEditPage must remain editable');
  });

  it('Verifies Phase 1 Quotation Management and Price List pages exist and legacy files are archived', () => {
    assert.equal(fs.existsSync('frontend/src/pages/crm/commercial/CommercialWorkspacePage.jsx'), false);
    assert.equal(fs.existsSync('frontend/src/pages/crm/quotations/QuotationsListPage.jsx'), true);
    assert.equal(fs.existsSync('frontend/src/pages/crm/quotations/QuotationDetailPage.jsx'), true);
    assert.equal(fs.existsSync('frontend/src/pages/crm/catalogue/PriceListsPage.jsx'), true);
    assert.equal(fs.existsSync('backend/app/templates/proforma_invoice.html'), true);
  });

});
