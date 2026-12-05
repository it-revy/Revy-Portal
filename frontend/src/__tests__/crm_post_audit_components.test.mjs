import { describe, it, before, after } from 'node:test';
import assert from 'node:assert/strict';
import path from 'node:path';
import { createRequire } from 'node:module';
import { fileURLToPath, pathToFileURL } from 'node:url';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const frontendRoot = path.resolve(__dirname, '..', '..');
const frontendRequire = createRequire(path.join(frontendRoot, 'package.json'));

const viteEntry = pathToFileURL(path.join(frontendRoot, 'node_modules', 'vite', 'dist', 'node', 'index.js')).href;

const createAuthValue = ({ roles = ['CRM_ADMIN'], moduleRole = 'CRM_ADMIN', permissions = ['*'], globalAdmin = false }) => ({
  user: {
    id: 'user-1',
    name: 'Test Reviewer',
    username: 'test_reviewer',
    roles,
    modules: moduleRole ? [{ moduleCode: 'CRM', roleCode: moduleRole }] : [],
    permissions,
  },
  token: 'test-jwt',
  activeRole: moduleRole || roles[0],
  loading: false,
  login: async () => ({ success: true }),
  logout: () => {},
  changePassword: async () => ({ success: true }),
  switchRole: () => {},
  hasPermission: (perm) => permissions.includes('*') || permissions.includes(perm),
  hasRole: (role) => roles.includes(role) || moduleRole === role,
  hasModuleAccess: () => true,
  getModuleRole: (mod) => (mod === 'CRM' ? moduleRole : null),
  isGlobalAdmin: () => globalAdmin,
});

describe('REVY CRM Post-Audit React 19 Component & Contract Tests', () => {
  let viteServer;
  let React;
  let renderToStaticMarkup;
  let MemoryRouter;
  let Route;
  let Routes;
  let AuthContext;
  let QuotationFormPageMod;
  let CommercialWorkspacePageMod;
  let InvoiceDetailPageMod;
  let CrmAuditLogsPageMod;
  let CrmOpportunityEditPageMod;
  let CrmSidebarMod;

  before(async () => {
    if (!globalThis.localStorage) {
      const store = new Map();
      globalThis.localStorage = {
        getItem: (k) => (store.has(k) ? store.get(k) : null),
        setItem: (k, v) => store.set(k, String(v)),
        removeItem: (k) => store.delete(k),
      };
    }

    const { createServer } = await import(viteEntry);
    viteServer = await createServer({
      root: frontendRoot,
      server: { middlewareMode: true, hmr: false },
      appType: 'custom',
      optimizeDeps: { noDiscovery: true },
    });

    React = frontendRequire('react');
    ({ renderToStaticMarkup } = frontendRequire('react-dom/server'));
    ({ MemoryRouter, Route, Routes } = frontendRequire('react-router-dom'));

    ({ AuthContext } = await viteServer.ssrLoadModule('/src/context/AuthContext.jsx'));
    QuotationFormPageMod = await viteServer.ssrLoadModule('/src/pages/crm/commercial/QuotationFormPage.jsx');
    CommercialWorkspacePageMod = await viteServer.ssrLoadModule('/src/pages/crm/commercial/CommercialWorkspacePage.jsx');
    InvoiceDetailPageMod = await viteServer.ssrLoadModule('/src/pages/crm/collateral/InvoiceDetailPage.jsx');
    CrmAuditLogsPageMod = await viteServer.ssrLoadModule('/src/pages/crm/CrmAuditLogsPage.jsx');
    CrmOpportunityEditPageMod = await viteServer.ssrLoadModule('/src/pages/CrmOpportunityEditPage.jsx');
    CrmSidebarMod = await viteServer.ssrLoadModule('/src/components/CrmSidebar.jsx');
  });

  after(async () => {
    if (viteServer) {
      await viteServer.close();
    }
  });

  it('QuotationFormPage formatTaxConfigOption renders configured CGST/SGST and IGST rates from rates[]', () => {
    const { formatTaxConfigOption } = QuotationFormPageMod;
    const intraLabel = formatTaxConfigOption({
      id: 'tax-intra',
      name: 'Standard GST 18% (Intra)',
      taxType: 'INTRA_STATE',
      totalTaxPercentage: '18.00',
      rates: [
        { componentName: 'CGST', ratePercentage: '9.00' },
        { componentName: 'SGST', ratePercentage: '9.00' },
      ],
    });
    assert.match(intraLabel, /CGST 9% \+ SGST 9%/);

    const interLabel = formatTaxConfigOption({
      id: 'tax-inter',
      name: 'Standard IGST 18%',
      taxType: 'INTER_STATE',
      totalTaxPercentage: '18.00',
      rates: [{ componentName: 'IGST', ratePercentage: '18.00' }],
    });
    assert.match(interLabel, /IGST 18%/);

    const exemptLabel = formatTaxConfigOption({
      id: 'tax-exempt',
      name: 'Export Zero-Rated',
      taxType: 'EXEMPT',
      totalTaxPercentage: '0.00',
      rates: [],
    });
    assert.match(exemptLabel, /Exempt 0%/);
  });

  it('QuotationFormPage renders cleanly inside MemoryRouter for Sales roles', () => {
    const QuotationFormPage = QuotationFormPageMod.default;
    const html = renderToStaticMarkup(
      React.createElement(
        AuthContext.Provider,
        { value: createAuthValue({ roles: ['CRM_SALES_COORDINATOR'], moduleRole: 'CRM_SALES_COORDINATOR', permissions: ['crm.quotation.write', 'crm.quotation.activate'] }) },
        React.createElement(
          MemoryRouter,
          { initialEntries: ['/crm/opportunities/opp-123/quotations'] },
          React.createElement(
            Routes,
            null,
            React.createElement(Route, {
              path: '/crm/opportunities/:oppId/quotations',
              element: React.createElement(QuotationFormPage),
            })
          )
        )
      )
    );
    assert.match(html, /Loading Quotation Editor/i);
  });

  it('InvoiceDetailPage renders backend company, customer, bank, address, signatory, and discount snapshots', () => {
    const InvoiceDetailPage = InvoiceDetailPageMod.default;
    const backendPi = {
      id: 'pi-101',
      piNumber: 'REVY/PI/2026-27/0042',
      isActive: true,
      status: 'Issued',
      lifecycleOrigin: 'ACTIVATION',
      financialYear: '2026-27',
      currentRevisionNumber: 1,
      quotationId: 'q-1',
      quotationNumber: 'QT-00025',
      quotationVersion: 'V1',
      opportunityId: 'opp-1',
      accountName: 'BioEnergy India Pvt. Ltd.',
      revisions: [
        {
          id: 'rev-1',
          revisionNumber: 1,
          piNumber: 'REVY/PI/2026-27/0042',
          piDate: '2026-12-05',
          referenceName: 'Biogas Pilot Batch 1',
          kindAttentionTitle: 'Dr.',
          kindAttentionName: 'Meera Joshi',
          taxType: 'INTRA_STATE',
          currency: 'INR',
          subtotal: 1500,
          discountAmount: 500,
          cgstRate: 9,
          cgstAmount: 135,
          sgstRate: 9,
          sgstAmount: 135,
          igstRate: 0,
          igstAmount: 0,
          totalTax: 270,
          grandTotal: 1770,
          companySnapshot: {
            name: 'REVY Environmental Solutions Pvt. Ltd.',
            address_lines: ['Plot 45, GIDC Makarpura', 'Vadodara, Gujarat'],
            gstin: '24AABCR1234F1Z5',
            pan: 'AABCR1234F',
            bankDetails: {
              bankName: 'HDFC Bank Ltd',
              accountNumber: '50200011223344',
              ifsc: 'HDFC0000147',
              branch: 'Makarpura Vadodara',
            },
            signatory: {
              name: 'Dr. Ankur Desai',
              title: 'Managing Director',
              company_label: 'For REVY Environmental Solutions Pvt. Ltd.',
            },
          },
          customerSnapshot: {
            name: 'BioEnergy India Pvt. Ltd.',
            address_lines: ['12 Green Park, Ahmedabad, Gujarat, India'],
            gstin: '24AABCB9999K1Z1',
            contact_person: 'Meera Joshi',
            email: 'meera@bioenergy.test',
            phone: '+91-9898989898',
          },
          addressSnapshot: {
            type: 'SHIPPING',
            city: 'Ahmedabad',
            state: 'Gujarat',
            country: 'India',
          },
          financialSnapshot: {
            subtotal: '1500.00',
            discount_amount: '500.00',
            total_tax: '270.00',
            grand_total: '1770.00',
          },
          termsSnapshot: ['Payment within 15 days.'],
          items: [
            {
              id: 'item-1',
              srNo: 1,
              name: 'COD Effluent Analysis',
              quantity: 2,
              unit: 'Test',
              rate: 1000,
              amount: 1500,
            },
          ],
        },
      ],
    };

    const html = renderToStaticMarkup(
      React.createElement(
        AuthContext.Provider,
        { value: createAuthValue({ roles: ['CRM_FINANCE_MANAGER'], moduleRole: 'CRM_FINANCE_MANAGER', permissions: ['crm.pi.view'] }) },
        React.createElement(
          MemoryRouter,
          { initialEntries: ['/crm/proforma-invoices/pi-101'] },
          React.createElement(
            Routes,
            null,
            React.createElement(Route, {
              path: '/crm/proforma-invoices/:id',
              element: React.createElement(InvoiceDetailPage, { initialPi: backendPi }),
            })
          )
        )
      )
    );

    assert.match(html, /REVY\/PI\/2026-27\/0042/);
    assert.match(html, /Plot 45, GIDC Makarpura/);
    assert.match(html, /HDFC0000147/);
    assert.match(html, /Managing Director/);
    assert.match(html, /For REVY Environmental Solutions Pvt\. Ltd\./);
    assert.match(html, /SHIPPING/);
    assert.match(html, /BioEnergy India Pvt\. Ltd\./);
    assert.match(html, /Dr\. Meera Joshi/);
    assert.match(html, /500\.00/);
    assert.match(html, /1,770\.00/);
  });

  it('CommercialWorkspacePage renders PI status filters (ACTIVE & ISSUED) and hides write CTA for Finance Manager', () => {
    const CommercialWorkspacePage = CommercialWorkspacePageMod.default;
    const opps = [
      {
        id: 'opp-1',
        opportunityId: 'OPP-00010',
        name: 'Superseded & Active PI Deal',
        stage: 'PI Issued',
        accountName: 'EcoTest Labs',
        quotationCount: 2,
        piCount: 2,
        activePi: { id: 'pi-2', piNumber: 'REVY/PI/2026-27/0010', status: 'Issued', isActive: true, grandTotal: 5900, currency: 'INR' },
        supersededPi: { id: 'pi-1', piNumber: 'REVY/PI/2026-27/0009', status: 'Issued', isActive: false, grandTotal: 4800, currency: 'INR' },
      },
    ];

    const html = renderToStaticMarkup(
      React.createElement(
        AuthContext.Provider,
        { value: createAuthValue({ roles: ['CRM_FINANCE_MANAGER'], moduleRole: 'CRM_FINANCE_MANAGER', permissions: ['crm.quotation.view', 'crm.pi.view'] }) },
        React.createElement(
          MemoryRouter,
          { initialEntries: ['/crm/commercial?tab=invoices&status=ISSUED'] },
          React.createElement(CommercialWorkspacePage, { defaultTab: 'invoices', initialOpportunities: opps })
        )
      )
    );

    assert.match(html, /<option value="ACTIVE">Active PI<\/option>/);
    assert.match(html, /<option value="ISSUED"[^>]*>Issued \(Superseded\)<\/option>/);
    assert.match(html, /REVY\/PI\/2026-27\/0009/);
    assert.match(html, /Superseded \(Issued\)/);
    assert.doesNotMatch(html, /Create Draft Quotation/);
  });

  it('CrmAuditLogsPage restricts access strictly to explicit CRM_ADMIN and renders performedBy + corrected actions', () => {
    const CrmAuditLogsPage = CrmAuditLogsPageMod.default;

    // 1. IT_ADMIN without explicit CRM_ADMIN gets Access Restricted UI
    const deniedHtml = renderToStaticMarkup(
      React.createElement(
        AuthContext.Provider,
        { value: createAuthValue({ roles: ['IT_ADMIN'], moduleRole: null, permissions: ['*'], globalAdmin: true }) },
        React.createElement(
          MemoryRouter,
          null,
          React.createElement(CrmAuditLogsPage)
        )
      )
    );
    assert.match(deniedHtml, /CRM Admin Access Required/);

    // 2. Explicit CRM_ADMIN sees performedBy.employeeName, roleUsed, and corrected action filter options
    const logs = [
      {
        id: 'aud-1',
        action: 'CRM_ORPHANED_PI_RECONCILED_DEACTIVATED',
        entityType: 'PROFORMA_INVOICE',
        targetRecordId: 'pi-99',
        versionReference: 'REVY/PI/2026-27/0099',
        reason: 'Reconciled orphan',
        performedBy: { employeeName: 'Aarav Patel', roleUsed: 'CRM_ADMIN' },
        timestamp: '2026-12-05T10:00:00Z',
        details: { piNumber: 'REVY/PI/2026-27/0099' },
      },
    ];
    const allowedHtml = renderToStaticMarkup(
      React.createElement(
        AuthContext.Provider,
        { value: createAuthValue({ roles: ['CRM_ADMIN'], moduleRole: 'CRM_ADMIN', permissions: ['crm.audit.view'] }) },
        React.createElement(
          MemoryRouter,
          null,
          React.createElement(CrmAuditLogsPage, { initialLogs: logs })
        )
      )
    );
    assert.match(allowedHtml, /Aarav Patel/);
    assert.match(allowedHtml, /CRM_ADMIN/);
    assert.match(allowedHtml, /value="CRM_PROFORMA_INVOICE_CREATED"/);
    assert.match(allowedHtml, /value="CRM_ORPHANED_PI_RECONCILED_DEACTIVATED"/);
    assert.doesNotMatch(allowedHtml, /CRM_PROFORMA_INVOICE_GENERATED/);
  });

  it('CrmOpportunityEditPage renders cleanly and CrmSidebar shows Audit Logs strictly to explicit CRM_ADMIN', () => {
    const CrmOpportunityEditPage = CrmOpportunityEditPageMod.default;
    const CrmSidebar = CrmSidebarMod.default;

    const editHtml = renderToStaticMarkup(
      React.createElement(
        AuthContext.Provider,
        { value: createAuthValue({ roles: ['CRM_SALES_MANAGER'], moduleRole: 'CRM_SALES_MANAGER', permissions: ['crm.opportunity.edit'] }) },
        React.createElement(
          MemoryRouter,
          { initialEntries: ['/crm/opportunities/opp-1/edit'] },
          React.createElement(
            Routes,
            null,
            React.createElement(Route, {
              path: '/crm/opportunities/:id/edit',
              element: React.createElement(CrmOpportunityEditPage),
            })
          )
        )
      )
    );
    assert.match(editHtml, /Loading Opportunity Data/i);

    const sidebarGlobalAdminNoCrmAdmin = renderToStaticMarkup(
      React.createElement(
        AuthContext.Provider,
        { value: createAuthValue({ roles: ['DIRECTOR'], moduleRole: null, permissions: ['*'], globalAdmin: true }) },
        React.createElement(MemoryRouter, null, React.createElement(CrmSidebar))
      )
    );
    assert.match(sidebarGlobalAdminNoCrmAdmin, /Commercial Workspace/);
    assert.doesNotMatch(sidebarGlobalAdminNoCrmAdmin, /CRM Audit Logs/);

    const sidebarCrmAdmin = renderToStaticMarkup(
      React.createElement(
        AuthContext.Provider,
        { value: createAuthValue({ roles: ['CRM_ADMIN'], moduleRole: 'CRM_ADMIN', permissions: ['crm.audit.view'] }) },
        React.createElement(MemoryRouter, null, React.createElement(CrmSidebar))
      )
    );
    assert.match(sidebarCrmAdmin, /CRM Audit Logs/);
  });
});
