import API from './api';

export const invoiceService = {
  // Commercial Workspace (Phase 3)
  getCommercialOpportunities: async (params = {}) => {
    const query = new URLSearchParams();
    if (params.tab) query.append('tab', params.tab);
    if (params.search) query.append('search', params.search);
    if (params.status) query.append('status', params.status);
    if (params.page) query.append('page', params.page);
    if (params.pageSize) query.append('pageSize', params.pageSize);
    return API.get(`/crm/commercial/opportunities?${query.toString()}`);
  },

  // Collateral summary (backward compatibility)
  getCollateral: async (params = {}) => {
    const query = new URLSearchParams();
    if (params.view) query.append('view', params.view);
    if (params.search) query.append('search', params.search);
    if (params.page) query.append('page', params.page);
    if (params.pageSize) query.append('page_size', params.pageSize);
    return API.get(`/crm/collateral?${query.toString()}`);
  },

  // Company & Invoice Configuration
  getCompanySettings: async () => {
    return API.get('/crm/company-settings');
  },

  updateCompanySettings: async (data) => {
    return API.put('/crm/company-settings', data);
  },

  uploadSignatureImage: async (formData) => {
    return API.post('/crm/company-settings/signature', formData, {
      headers: {
        'Content-Type': 'multipart/form-data'
      }
    });
  },

  deleteSignatureImage: async () => {
    return API.delete('/crm/company-settings/signature');
  },

  // Quotation Lifecycle (Phase 3)
  getOpportunityQuotations: async (oppId) => {
    return API.get(`/crm/opportunities/${oppId}/quotations`);
  },

  getQuotation: async (quotationId) => {
    return API.get(`/crm/quotations/${quotationId}`);
  },

  createDraftQuotation: async (oppId, data) => {
    return API.post(`/crm/opportunities/${oppId}/quotations`, data);
  },

  updateDraftQuotation: async (quotationId, data) => {
    return API.put(`/crm/quotations/${quotationId}`, data);
  },

  cloneQuotationVersion: async (quotationId) => {
    return API.post(`/crm/quotations/${quotationId}/versions`);
  },

  activateQuotation: async (quotationId, data) => {
    return API.post(`/crm/quotations/${quotationId}/activate`, data);
  },

  deactivateQuotation: async (quotationId, data = {}) => {
    return API.post(`/crm/quotations/${quotationId}/deactivate`, data);
  },

  getCurrentQuotation: async (oppId) => {
    return API.get(`/crm/opportunities/${oppId}/quotations/current`);
  },

  getQuotationEmailText: async (quotationId) => {
    return API.get(`/crm/quotations/${quotationId}/email-text`);
  },

  // Proforma Invoices (Read-only + CRM_ADMIN orphaned PI reconciliation)
  reconcileDeactivatePi: async (piId, data) => {
    return API.post(`/crm/proforma-invoices/${piId}/reconcile-deactivate`, data);
  },

  getProformaInvoice: async (piId) => {
    return API.get(`/crm/proforma-invoices/${piId}`);
  },

  getOpportunityProformaInvoices: async (oppId) => {
    return API.get(`/crm/opportunities/${oppId}/proforma-invoices`);
  },

  getInvoiceHtmlUrl: (piId, revision = null) => {
    const base = API.defaults.baseURL || '/api/v1';
    const revParam = revision ? `?revision=${revision}` : '';
    return `${base}/crm/proforma-invoices/${piId}/html${revParam}`;
  },

  getProformaInvoiceHtml: async (piId, revision = null) => {
    const revParam = revision ? `?revision=${revision}` : '';
    return API.get(`/crm/proforma-invoices/${piId}/html${revParam}`, { responseType: 'text' });
  },

  // CRM Audit Logs (CRM_ADMIN only)
  getCrmAuditLogs: async (params = {}) => {
    const query = new URLSearchParams();
    if (params.action && params.action !== 'ALL') query.append('action', params.action);
    if (params.entityType && params.entityType !== 'ALL') query.append('entityType', params.entityType);
    if (params.search) query.append('search', params.search);
    if (params.dateFrom) query.append('dateFrom', params.dateFrom);
    if (params.dateTo) query.append('dateTo', params.dateTo);
    if (params.page) query.append('page', params.page);
    if (params.pageSize) query.append('pageSize', params.pageSize);
    return API.get(`/crm/audit-logs?${query.toString()}`);
  },

  exportCrmAuditLogs: async (params = {}) => {
    const query = new URLSearchParams();
    if (params.action && params.action !== 'ALL') query.append('action', params.action);
    if (params.entityType && params.entityType !== 'ALL') query.append('entityType', params.entityType);
    if (params.search) query.append('search', params.search);
    if (params.dateFrom) query.append('dateFrom', params.dateFrom);
    if (params.dateTo) query.append('dateTo', params.dateTo);
    return API.get(`/crm/audit-logs/export?${query.toString()}`, { responseType: 'blob' });
  },

  // Account Address Reconciliation
  getAccountReconciliationQueue: async (params = {}) => {
    return API.get('/crm/accounts/reconciliation-queue', { params });
  },

  reconcileAccountAddress: async (accountId, data) => {
    return API.post(`/crm/accounts/${accountId}/reconcile-address`, data);
  },

  openPreviewInNewTab: (previewHtml) => {
    const previewWindow = window.open('', '_blank');
    if (previewWindow) {
      previewWindow.document.open();
      previewWindow.document.write(previewHtml);
      previewWindow.document.close();
    } else {
      alert('Please allow popups to open the preview in a new tab.');
    }
  }
};

export default invoiceService;
