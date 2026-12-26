import API from './api';

export const quotationService = {
  // Price List Master
  listPriceLists: (activeOnly = false, options = {}) => {
    const query = new URLSearchParams();
    if (activeOnly) query.append('active_only', 'true');
    if (options.currency) query.append('currency', options.currency);
    if (options.validOn) query.append('valid_on', options.validOn);
    const qs = query.toString();
    return API.get(`/crm/quotation-management/price-lists${qs ? `?${qs}` : ''}`);
  },
  getPriceList: (id) =>
    API.get(`/crm/quotation-management/price-lists/${id}`),
  createPriceList: (payload) =>
    API.post('/crm/quotation-management/price-lists', payload),
  updatePriceList: (id, payload) =>
    API.put(`/crm/quotation-management/price-lists/${id}`, payload),

  // Dedicated Quotation Management
  listQuotations: (params = {}) => {
    const query = new URLSearchParams();
    if (params.search) query.append('search', params.search);
    if (params.opportunityId) query.append('opportunity_id', params.opportunityId);
    if (params.limit) query.append('limit', params.limit);
    if (params.offset !== undefined) query.append('offset', params.offset);
    return API.get(`/crm/quotation-management/quotations?${query.toString()}`);
  },
  getQuotation: (id) =>
    API.get(`/crm/quotation-management/quotations/${id}`),
  createQuotation: (payload) =>
    API.post('/crm/quotation-management/quotations', payload),
  updateQuotation: (id, payload) =>
    API.put(`/crm/quotation-management/quotations/${id}`, payload),
};

export default quotationService;
