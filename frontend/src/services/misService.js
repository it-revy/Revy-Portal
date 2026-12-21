import API from './api';

export const misService = {
  // Actor Context (Role, Department, Permissions, IST Date, Allowed Departments)
  getContext: async () => {
    return API.get('/mis/me/context');
  },

  // Employee / Owner Daily MIS Operations
  getMyRecords: async (params = {}) => {
    const query = new URLSearchParams();
    if (params.fromDate) query.append('fromDate', params.fromDate);
    if (params.toDate) query.append('toDate', params.toDate);
    const qs = query.toString();
    return API.get(`/mis/records/my${qs ? `?${qs}` : ''}`);
  },

  getMyRecordByDate: async (misDate) => {
    return API.get(`/mis/records/my/by-date/${misDate}`);
  },

  getRecordById: async (recordId) => {
    return API.get(`/mis/records/${recordId}`);
  },

  saveOrSubmitRecord: async (payload) => {
    return API.post('/mis/records', payload);
  },

  updateActivities: async (recordId, activities) => {
    return API.put(`/mis/records/${recordId}/activities`, { activities });
  },

  updateStatusAndRemarks: async (recordId, items, submit = true) => {
    return API.put(`/mis/records/${recordId}/status-remarks`, { items, submit });
  },

  submitOrResubmit: async (recordId) => {
    return API.post(`/mis/records/${recordId}/submit`);
  },

  // Senior Review & Reopen Operations
  reopenRecord: async (recordId, reopenScope, reason = '') => {
    return API.post(`/mis/records/${recordId}/reopen`, {
      reopenScope,
      reason: reason || null
    });
  },

  unlockMissedDate: async (payload) => {
    return API.post('/mis/records/unlock-missed-date', payload);
  },

  getReviewRecords: async (params = {}) => {
    const query = new URLSearchParams();
    if (params.department) query.append('department', params.department);
    if (params.userId) query.append('userId', params.userId);
    if (params.misDate) query.append('misDate', params.misDate);
    if (params.fromDate) query.append('fromDate', params.fromDate);
    if (params.toDate) query.append('toDate', params.toDate);
    if (params.workflowStatus) query.append('workflowStatus', params.workflowStatus);
    if (params.scope) query.append('scope', params.scope);
    const qs = query.toString();
    return API.get(`/mis/review/records${qs ? `?${qs}` : ''}`);
  },

  // Consolidated Report (REVY Daily Work Plan & Update Report format)
  getConsolidatedReport: async (params = {}) => {
    const query = new URLSearchParams();
    if (params.misDate) query.append('misDate', params.misDate);
    if (params.department) query.append('department', params.department);
    const qs = query.toString();
    return API.get(`/mis/consolidated${qs ? `?${qs}` : ''}`);
  },

  // Manager / Director / IT Admin 45-Day Audit & Edit History
  getAuditHistory: async (params = {}) => {
    const query = new URLSearchParams();
    if (params.department) query.append('department', params.department);
    if (params.userId) query.append('userId', params.userId);
    if (params.misDate) query.append('misDate', params.misDate);
    if (params.limit) query.append('limit', params.limit);
    const qs = query.toString();
    return API.get(`/mis/history${qs ? `?${qs}` : ''}`);
  },

  // Director / Manager Absence Marking
  markAbsence: async (payload) => {
    return API.post('/mis/absences', payload);
  },

  removeAbsence: async (absenceId) => {
    return API.delete(`/mis/absences/${absenceId}`);
  },

  // Team & Department Mapping
  getTeamMembers: async (department = 'ALL') => {
    return API.get(`/mis/team?department=${encodeURIComponent(department)}`);
  },

  assignTeamMember: async (payload) => {
    return API.post('/mis/team/assign', payload);
  }
};

export default misService;
