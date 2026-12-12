import API from './api';

export const crmService = {
  // =========================================================================
  // 1. DASHBOARD METRICS
  // =========================================================================
  getDashboardMetrics: async () => {
    return API.get('/crm/dashboard/metrics');
  },

  // =========================================================================
  // 2. LEADS
  // =========================================================================
  getLeads: async (params = {}) => {
    const query = new URLSearchParams();
    if (params.view) query.append('view', params.view);
    if (params.search) query.append('search', params.search);
    if (params.businessArea && params.businessArea !== 'ALL') query.append('businessArea', params.businessArea);
    if (params.requirementType && params.requirementType !== 'ALL') query.append('requirementType', params.requirementType);
    if (params.lifecycleStatus && params.lifecycleStatus !== 'ALL') query.append('lifecycleStatus', params.lifecycleStatus);
    if (params.assignedToUserId) query.append('assignedToUserId', params.assignedToUserId);
    if (params.accountId) query.append('accountId', params.accountId);
    if (params.sortBy) query.append('sortBy', params.sortBy);
    if (params.sortOrder) query.append('sortOrder', params.sortOrder);
    if (params.page) query.append('page', params.page);
    if (params.pageSize) query.append('pageSize', params.pageSize);

    return API.get(`/crm/leads?${query.toString()}`);
  },

  getLeadById: async (id) => {
    return API.get(`/crm/leads/${id}`);
  },

  createLead: async (data) => {
    return API.post('/crm/leads', data);
  },

  updateLead: async (id, data) => {
    return API.put(`/crm/leads/${id}`, data);
  },

  transitionLeadStatus: async (id, data) => {
    return API.post(`/crm/leads/${id}/status`, data);
  },

  getLeadQualificationMatches: async (leadId) => {
    return API.get(`/crm/leads/${leadId}/qualification-matches`);
  },

  qualifyLead: async (leadId, data) => {
    return API.post(`/crm/leads/${leadId}/qualify`, data);
  },

  unqualifyLead: async (leadId, data) => {
    return API.post(`/crm/leads/${leadId}/unqualify`, data);
  },

  // =========================================================================
  // OPPORTUNITIES & PIPELINE (PHASE 4A)
  // =========================================================================
  getOpportunities: async (params = {}) => {
    const query = new URLSearchParams();
    if (params.search) query.append('search', params.search);
    if (params.accountId) query.append('accountId', params.accountId);
    if (params.status) query.append('status', params.status);
    if (params.outcome) query.append('outcome', params.outcome);
    if (params.stage) query.append('stage', params.stage);
    if (params.businessArea) query.append('businessArea', params.businessArea);
    if (params.assignedToUserId) query.append('assignedToUserId', params.assignedToUserId);
    if (params.owner) query.append('owner', params.owner);
    if (params.view) query.append('view', params.view);
    if (params.limit) query.append('limit', params.limit);
    if (params.offset) query.append('offset', params.offset);
    return API.get(`/crm/opportunities?${query.toString()}`);
  },

  getPipelineSummary: async () => {
    return API.get('/crm/opportunities/pipeline-summary');
  },

  getOpportunityById: async (id) => {
    return API.get(`/crm/opportunities/${id}`);
  },

  createOpportunity: async (data) => {
    return API.post('/crm/opportunities', data);
  },

  createLeadOpportunity: async (leadId, data) => {
    return API.post(`/crm/leads/${leadId}/opportunities`, data);
  },

  updateOpportunity: async (id, data) => {
    return API.put(`/crm/opportunities/${id}`, data);
  },

  transitionOpportunityStage: async (id, data) => {
    return API.post(`/crm/opportunities/${id}/stage`, data);
  },

  // Independent Opportunity Items (strictly separate from Quotation Items)
  getOpportunityItems: async (oppId) => {
    return API.get(`/crm/opportunities/${oppId}/items`);
  },

  addOpportunityItem: async (oppId, data) => {
    return API.post(`/crm/opportunities/${oppId}/items`, data);
  },

  updateOpportunityItem: async (oppId, itemId, data) => {
    return API.put(`/crm/opportunities/${oppId}/items/${itemId}`, data);
  },

  deleteOpportunityItem: async (oppId, itemId) => {
    return API.delete(`/crm/opportunities/${oppId}/items/${itemId}`);
  },

  reopenOpportunity: async (id, data) => {
    return API.post(`/crm/opportunities/${id}/reopen`, data);
  },

  // Automated stage transition business operations
  confirmOpportunityOrder: async (id, data = {}) => {
    return API.post(`/crm/opportunities/${id}/confirm-order`, data);
  },

  trackOpportunityPayment: async (id, data = {}) => {
    return API.post(`/crm/opportunities/${id}/track-payment`, data);
  },

  markOpportunityDormant: async (id, data = {}) => {
    return API.post(`/crm/opportunities/${id}/mark-dormant`, data);
  },

  reactivateOpportunity: async (id, data = {}) => {
    return API.post(`/crm/opportunities/${id}/reactivate`, data);
  },

  getOpportunityStageHistory: async (id) => {
    return API.get(`/crm/opportunities/${id}/stage-history`);
  },

  getRevenueMetrics: async () => {
    return API.get('/crm/analytics/revenue-metrics');
  },

  // =========================================================================
  // QUOTATION MANAGEMENT (PHASE 5A)
  // =========================================================================
  getOpportunityQuotations: async (opportunityId) => {
    return API.get(`/crm/opportunities/${opportunityId}/quotations`);
  },

  createOpportunityQuotation: async (opportunityId, data) => {
    return API.post(`/crm/opportunities/${opportunityId}/quotations`, data);
  },

  getOpportunityQuotation: async (opportunityId, quotationId) => {
    return API.get(`/crm/opportunities/${opportunityId}/quotations/${quotationId}`);
  },

  updateOpportunityQuotation: async (opportunityId, quotationId, data) => {
    return API.put(`/crm/opportunities/${opportunityId}/quotations/${quotationId}`, data);
  },

  submitQuotationForReview: async (opportunityId, quotationId) => {
    return API.post(`/crm/opportunities/${opportunityId}/quotations/${quotationId}/submit`);
  },

  approveQuotation: async (opportunityId, quotationId, data) => {
    return API.post(`/crm/opportunities/${opportunityId}/quotations/${quotationId}/approve`, data);
  },

  markQuotationShared: async (opportunityId, quotationId, data) => {
    return API.post(`/crm/opportunities/${opportunityId}/quotations/${quotationId}/share`, data);
  },

  reviseOpportunityQuotation: async (opportunityId, quotationId, data) => {
    return API.post(`/crm/opportunities/${opportunityId}/quotations/${quotationId}/revise`, data);
  },

  // =========================================================================
  // REQUIREMENT ROUTING (PHASE 4B)
  // =========================================================================
  getOpportunityWorkstreams: async (id) => {
    return API.get(`/crm/opportunities/${id}/workstreams`);
  },

  routeOpportunityRequirements: async (id, data = {}) => {
    return API.post(`/crm/opportunities/${id}/route-requirements`, data);
  },

  updateOpportunityRequirements: async (id, data) => {
    return API.put(`/crm/opportunities/${id}/requirements`, data);
  },

  // =========================================================================
  // MILESTONE INTEGRATION (PHASE 4C)
  // =========================================================================
  getOpportunityMilestones: async (id, params = {}) => {
    const query = new URLSearchParams();
    if (params.status) query.append('status', params.status);
    if (params.assignedToUserId) query.append('assignedToUserId', params.assignedToUserId);
    return API.get(`/crm/opportunities/${id}/milestones?${query.toString()}`);
  },

  createOpportunityMilestone: async (id, data) => {
    return API.post(`/crm/opportunities/${id}/milestones`, data);
  },

  getUpcomingMilestones: async (params = {}) => {
    const query = new URLSearchParams();
    if (params.days) query.append('days', params.days);
    if (params.assignedToUserId) query.append('assignedToUserId', params.assignedToUserId);
    return API.get(`/crm/milestones/upcoming?${query.toString()}`);
  },

  getMilestoneById: async (id) => {
    return API.get(`/crm/milestones/${id}`);
  },

  updateMilestone: async (id, data) => {
    return API.put(`/crm/milestones/${id}`, data);
  },

  transitionMilestoneStatus: async (id, data) => {
    return API.post(`/crm/milestones/${id}/status`, data);
  },

  deleteMilestone: async (id) => {
    return API.delete(`/crm/milestones/${id}`);
  },

  // =========================================================================
  // 3. COMMUNICATIONS
  // =========================================================================
  getLeadCommunications: async (leadId) => {
    return API.get(`/crm/leads/${leadId}/communications`);
  },

  addLeadCommunication: async (leadId, data) => {
    return API.post(`/crm/leads/${leadId}/communications`, data);
  },

  getOpportunityCommunications: async (opportunityId) => {
    return API.get(`/crm/opportunities/${opportunityId}/communications`);
  },

  addOpportunityCommunication: async (opportunityId, data) => {
    return API.post(`/crm/opportunities/${opportunityId}/communications`, data);
  },

  // =========================================================================
  // 4. ACCOUNTS & CONTACTS LOOKUP / QUICK-CREATE
  // =========================================================================
  getAccounts: async (params = {}) => {
    const query = new URLSearchParams();
    if (params.search) query.append('search', params.search);
    if (params.limit) query.append('limit', params.limit);
    if (params.offset) query.append('offset', params.offset);
    return API.get(`/crm/accounts?${query.toString()}`);
  },

  getAccountById: async (id) => {
    return API.get(`/crm/accounts/${id}`);
  },

  createAccount: async (data) => {
    return API.post('/crm/accounts', data);
  },

  updateAccount: async (id, data) => {
    return API.put(`/crm/accounts/${id}`, data);
  },

  getContacts: async (params = {}) => {
    const query = new URLSearchParams();
    if (params.search) query.append('search', params.search);
    if (params.accountId) query.append('accountId', params.accountId);
    if (params.includeUnassigned !== undefined && params.includeUnassigned !== null) {
      query.append('includeUnassigned', params.includeUnassigned);
    }
    if (params.limit) query.append('limit', params.limit);
    if (params.offset) query.append('offset', params.offset);
    return API.get(`/crm/contacts?${query.toString()}`);
  },

  getContactById: async (id) => {
    return API.get(`/crm/contacts/${id}`);
  },

  createContact: async (data) => {
    return API.post('/crm/contacts', data);
  },

  updateContact: async (id, data) => {
    return API.put(`/crm/contacts/${id}`, data);
  },

  getAccountMatches: async (params = {}) => {
    const query = new URLSearchParams();
    if (params.name) query.append('name', params.name);
    if (params.website) query.append('website', params.website);
    if (params.email) query.append('email', params.email);
    if (params.phone) query.append('phone', params.phone);
    if (params.excludeId) query.append('excludeId', params.excludeId);
    if (params.limit) query.append('limit', params.limit);
    return API.get(`/crm/accounts/matches?${query.toString()}`);
  },

  getContactMatches: async (params = {}) => {
    const query = new URLSearchParams();
    if (params.name) query.append('name', params.name);
    if (params.email) query.append('email', params.email);
    if (params.mobileNumber) query.append('mobileNumber', params.mobileNumber);
    if (params.accountId) query.append('accountId', params.accountId);
    if (params.excludeId) query.append('excludeId', params.excludeId);
    if (params.limit) query.append('limit', params.limit);
    return API.get(`/crm/contacts/matches?${query.toString()}`);
  },

  getEligibleAssignees: async () => {
    return API.get('/crm/assignees');
  },

  // =========================================================================
  // 5. CRM USER HUB (ADMIN ONLY)
  // =========================================================================
  getCrmUsers: async (params = {}) => {
    const query = new URLSearchParams();
    if (params.search) query.append('search', params.search);
    if (params.crmAccess !== undefined && params.crmAccess !== null) query.append('crmAccess', params.crmAccess);
    if (params.roleCode) query.append('roleCode', params.roleCode);
    return API.get(`/crm/users?${query.toString()}`);
  },

  getCrmRoles: async () => {
    return API.get('/crm/roles');
  },

  setUserCrmAccess: async (userId, data) => {
    return API.post(`/crm/users/${userId}/access`, data);
  },

  setUserCrmRole: async (userId, data) => {
    return API.put(`/crm/users/${userId}/role`, data);
  },

  getAvailableCentralUsers: async (params = {}) => {
    const query = new URLSearchParams();
    if (params.search) query.append('search', params.search);
    return API.get(`/crm/available-users?${query.toString()}`);
  },

  assignUserToCrm: async (data) => {
    return API.post('/crm/users/assign', data);
  },

  getCrmUserDetails: async (userId) => {
    return API.get(`/crm/users/${userId}`);
  },

  removeCrmMembership: async (userId) => {
    return API.delete(`/crm/users/${userId}/membership`);
  },

  // =========================================================================
  // LEAD NURTURING & UNIFIED TIMELINE API METHODS
  // =========================================================================

  getLeadNurturing: async (leadId) => {
    return API.get(`/crm/leads/${leadId}/nurturing`);
  },

  getLeadTimeline: async (leadId, params = {}) => {
    const query = new URLSearchParams();
    if (params.sort) query.append('sort', params.sort);
    if (params.filter) query.append('filter', params.filter);
    return API.get(`/crm/leads/${leadId}/timeline?${query.toString()}`);
  },

  getLeadNextActivity: async (leadId) => {
    return API.get(`/crm/leads/${leadId}/next-activity`);
  },

  completeNurturingActivity: async (leadId, activityId, data) => {
    return API.post(`/crm/leads/${leadId}/nurturing/activities/${activityId}/complete`, data);
  },

  rescheduleNurturingActivity: async (leadId, activityId, data) => {
    return API.post(`/crm/leads/${leadId}/nurturing/activities/${activityId}/reschedule`, data);
  },

  skipNurturingActivity: async (leadId, activityId, data) => {
    return API.post(`/crm/leads/${leadId}/nurturing/activities/${activityId}/skip`, data);
  },

  recordCustomerResponse: async (leadId, data) => {
    return API.post(`/crm/leads/${leadId}/nurturing/customer-response`, data);
  },

  pauseNurturing: async (leadId, data = {}) => {
    return API.post(`/crm/leads/${leadId}/nurturing/pause`, data);
  },

  resumeNurturing: async (leadId, data = {}) => {
    return API.post(`/crm/leads/${leadId}/nurturing/resume`, data);
  },

  cancelNurturing: async (leadId, data) => {
    return API.post(`/crm/leads/${leadId}/nurturing/cancel`, data);
  }
};

export default crmService;
