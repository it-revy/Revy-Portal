import React, { useState, useEffect, useRef } from 'react';
import { useParams, useNavigate, Link } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import {
  ArrowLeft,
  Save,
  Check,
  X,
  ChevronDown,
  ChevronUp,
  AlertCircle,
  Building,
  User,
  Info,
  Phone,
  FileText,
  DollarSign,
  Calendar,
  Globe,
  Mail,
  MapPin,
  CheckCircle2
} from 'lucide-react';
import crmService from '../services/crmService';
import { PageHeader, Button } from '../components/ui';
import CurrencySelect from '../components/crm/CurrencySelect';

const CANONICAL_LEAD_SOURCES = [
  'Website',
  'Email Received',
  'Email Campaign',
  'Cold Outreach',
  'Inbound Call',
  'In-Person Meeting',
  'Investor',
  'Partner',
  'Referral',
  'Social Media',
  'Trade Show / Expo',
  'Other'
];

const CANONICAL_CONTACT_METHODS = ['Email', 'Phone', 'WhatsApp', 'Meeting'];

const CANONICAL_BUSINESS_AREAS = ['Biogas', 'Waste Water'];

export default function CrmLeadCreatePage() {
  const { id } = useParams(); // If present, edit mode
  const isEditMode = Boolean(id);
  const navigate = useNavigate();
  const { user, hasPermission } = useAuth();

  const [loadingLead, setLoadingLead] = useState(isEditMode);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState(null);
  const [successMsg, setSuccessMsg] = useState(null);
  const [assignees, setAssignees] = useState([]);
  const [isAdditionalInfoOpen, setIsAdditionalInfoOpen] = useState(true);
  const [isDirty, setIsDirty] = useState(false);
  const [showCancelConfirm, setShowCancelConfirm] = useState(false);
  const clientRequestIdRef = useRef(
    typeof crypto !== 'undefined' && crypto.randomUUID
      ? crypto.randomUUID()
      : `req_${Date.now()}_${Math.random().toString(36).substring(2, 9)}`
  );

  // Form State across sections
  const [formData, setFormData] = useState({
    // Lead Information
    topic: '',

    // Contact Information (Lead-owned)
    contactPersonName: '',
    jobTitle: '',
    contactEmail: '',
    mobilePhone: '',
    alternateMobile: '',

    // Company Information (Lead-owned)
    companyName: '',
    websiteLink: '',
    industry: '',
    companyEmail: '',
    businessPhone: '',
    location: '',
    city: '',
    state: '',
    country: '',
    postalCode: '',
    siteName: '',
    communicationChannel: 'Email',
    connectedDate: new Date().toISOString().slice(0, 10),

    // Additional Lead Information
    leadSource: 'Website',
    assignedToUserId: '',

    // Description & Business Information
    description: '',
    currencyId: '',
    currency: 'INR',
    businessArea: 'Biogas',

    // Contact Method
    contactMethods: ['Email'],
    preferredContactMethod: 'Email'
  });

  const [fieldErrors, setFieldErrors] = useState({});

  // Fetch assignees
  useEffect(() => {
    async function loadAssignees() {
      try {
        const res = await crmService.getEligibleAssignees();
        if (res.data?.success) {
          setAssignees(res.data.assignees || []);
        }
      } catch (err) {
        console.error('Failed to load CRM assignees:', err);
      }
    }
    loadAssignees();
  }, []);

  // In edit mode, load existing lead
  useEffect(() => {
    if (!isEditMode) return;
    async function fetchLead() {
      setLoadingLead(true);
      setError(null);
      try {
        const res = await crmService.getLeadById(id);
        if (res.data?.success) {
          const l = res.data.lead;
          const legacyName = [l.firstName, l.lastName].filter(Boolean).join(' ').trim();
          setFormData({
            topic: l.leadName || '',
            contactPersonName: l.contactPersonName || legacyName || '',
            jobTitle: l.designation || l.jobTitle || '',
            contactEmail: l.contactEmail || '',
            mobilePhone: l.mobilePhone || '',
            alternateMobile: l.alternateMobile || '',

            companyName: l.companyName || '',
            websiteLink: l.websiteLink || '',
            industry: l.industry || '',
            companyEmail: l.companyEmail || '',
            businessPhone: l.companyPhone || l.businessPhone || '',
            location: l.address || l.location || '',
            city: l.city || '',
            state: l.state || '',
            country: l.country || '',
            postalCode: l.postalCode || '',
            siteName: l.siteName || '',
            communicationChannel: l.communicationChannel || 'Email',
            connectedDate: l.connectedDate ? l.connectedDate.slice(0, 10) : new Date().toISOString().slice(0, 10),

            leadSource: l.leadSource || 'Website',
            assignedToUserId: l.assignedToUserId || '',

            description: l.description || l.requirementSummary || '',
            currencyId: l.currencyId || '',
            currency: l.currency || 'INR',
            businessArea: (l.businessArea === 'WWT' || l.businessArea === 'Waste Water' || (l.businessArea && l.businessArea.toLowerCase().includes('waste'))) ? 'Waste Water' : (l.businessArea || 'Biogas'),

            contactMethods: l.contactMethods && l.contactMethods.length > 0 ? l.contactMethods : ['Email'],
            preferredContactMethod: l.preferredContactMethod || (l.contactMethods?.[0] || 'Email')
          });
        }
      } catch (err) {
        setError(err.response?.data?.message || 'Failed to load lead details.');
      } finally {
        setLoadingLead(false);
      }
    }
    fetchLead();
  }, [id, isEditMode]);

  const handleChange = (e) => {
    const { name, value } = e.target;
    setIsDirty(true);
    setFormData(prev => ({
      ...prev,
      [name]: value
    }));

    if (fieldErrors[name]) {
      setFieldErrors(prev => {
        const next = { ...prev };
        delete next[name];
        return next;
      });
    }
  };

  const handleContactMethodToggle = (method) => {
    setIsDirty(true);
    setFormData(prev => {
      const current = prev.contactMethods || [];
      let updated;
      if (current.includes(method)) {
        if (current.length === 1) return prev; // Keep at least one
        updated = current.filter(m => m !== method);
      } else {
        updated = [...current, method];
      }

      // If preferred method was removed, pick first remaining
      let preferred = prev.preferredContactMethod;
      if (!updated.includes(preferred)) {
        preferred = updated[0];
      }

      return {
        ...prev,
        contactMethods: updated,
        preferredContactMethod: preferred
      };
    });
  };

  const validateForm = () => {
    const errors = {};

    // Topic/Title or Company Name — at least one must be provided
    const hasTopic = Boolean(formData.topic && formData.topic.trim());
    const hasCompany = Boolean(formData.companyName && formData.companyName.trim());
    if (!hasTopic && !hasCompany) {
      errors.topic = 'Please provide either a Topic/Title or Company Name.';
      errors.companyName = 'Please provide either a Topic/Title or Company Name.';
    }

    // At least one contact method
    if (!formData.contactMethods || formData.contactMethods.length === 0) {
      errors.contactMethods = 'Please select at least one contact method.';
    }

    // Business Area
    if (!formData.businessArea) {
      errors.businessArea = 'Please select a business area.';
    }

    // Date Connected
    if (!formData.connectedDate) {
      errors.connectedDate = 'Date connected is required.';
    }

    // Lead Source
    if (!formData.leadSource) {
      errors.leadSource = 'Please select a lead source.';
    }

    // Validate email formats if entered
    if (formData.contactEmail && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(formData.contactEmail.trim())) {
      errors.contactEmail = 'Please enter a valid contact email address.';
    }
    if (formData.companyEmail && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(formData.companyEmail.trim())) {
      errors.companyEmail = 'Please enter a valid company email address.';
    }

    setFieldErrors(errors);
    return Object.keys(errors).length === 0;
  };

  const handleSubmit = async (shouldClose = false) => {
    if (submitting) return;

    if (!validateForm()) {
      setError('Please resolve the errors highlighted below.');
      return;
    }

    setSubmitting(true);
    setError(null);
    setSuccessMsg(null);

    const payload = {
      clientRequestId: !isEditMode ? clientRequestIdRef.current : undefined,
      topic: formData.topic.trim() || undefined,
      leadName: formData.topic.trim() || undefined,
      contactPersonName: formData.contactPersonName.trim() || undefined,
      jobTitle: formData.jobTitle.trim() || undefined,
      designation: formData.jobTitle.trim() || undefined,
      contactEmail: formData.contactEmail.trim() || undefined,
      mobilePhone: formData.mobilePhone.trim() || undefined,
      alternateMobile: formData.alternateMobile.trim() || undefined,

      companyName: formData.companyName.trim() || undefined,
      websiteLink: formData.websiteLink.trim() || undefined,
      industry: formData.industry.trim() || undefined,
      companyEmail: formData.companyEmail.trim() || undefined,
      businessPhone: formData.businessPhone.trim() || undefined,
      companyPhone: formData.businessPhone.trim() || undefined,
      location: formData.location.trim() || undefined,
      address: formData.location.trim() || undefined,
      city: formData.city.trim() || undefined,
      state: formData.state.trim() || undefined,
      country: formData.country.trim() || undefined,
      postalCode: formData.postalCode.trim() || undefined,
      siteName: formData.siteName.trim() || undefined,

      leadSource: formData.leadSource,
      assignedToUserId: formData.assignedToUserId || undefined,

      description: formData.description.trim() || undefined,
      currencyId: formData.currencyId || undefined,
      currency: formData.currency,
      businessArea: formData.businessArea,

      contactMethods: formData.contactMethods,
      preferredContactMethod: formData.preferredContactMethod
    };

    let savedLead = null;
    let saveSucceeded = false;

    // STEP 1: Execute network write and isolate it from follow-up actions
    try {
      let res;
      if (isEditMode) {
        res = await crmService.updateLead(id, payload);
      } else {
        res = await crmService.createLead(payload);
      }

      if (res?.data?.success && res.data?.lead) {
        savedLead = res.data.lead;
        saveSucceeded = true;
      } else {
        throw new Error(res?.data?.message || 'Server returned an invalid save response.');
      }
    } catch (err) {
      console.error('Lead save error:', err);
      const isTimeout = err.code === 'ECONNABORTED' || (err.message && err.message.toLowerCase().includes('timeout')) || err.response?.status === 504;
      const isNetworkErr = err.message === 'Network Error' || err.code === 'ERR_NETWORK';

      // Automatic Reconciliation Guard: On connection delays or proxy timeouts, check if backend already persisted the lead
      if (!isEditMode && (isTimeout || isNetworkErr)) {
        try {
          const searchParam = formData.companyName?.trim() || formData.contactEmail?.trim() || formData.topic?.trim() || '';
          if (searchParam) {
            const checkRes = await crmService.getLeads({ search: searchParam, pageSize: 5 });
            const list = checkRes.data?.leads || [];
            const match = list.find(l => 
              (formData.companyName?.trim() && (l.companyName || '').toLowerCase() === formData.companyName.trim().toLowerCase()) ||
              (formData.contactEmail?.trim() && (l.contactEmail || '').toLowerCase() === formData.contactEmail.trim().toLowerCase())
            );
            if (match) {
              setIsDirty(false);
              setSubmitting(false);
              const leadCode = match.leadId || match.lead_id || 'Lead';
              navigate(shouldClose ? '/crm/leads' : `/crm/leads/${match.id}`, {
                state: {
                  successMessage: `Lead ${leadCode} was saved successfully.`
                }
              });
              return;
            }
          }
        } catch (reconcileErr) {
          console.warn('Safe reconciliation lookup error:', reconcileErr);
        }
      }

      if (err.response) {
        const serverMsg = err.response.data?.message || err.response.data?.detail || 'Validation error while saving lead.';
        setError(serverMsg);
      } else if (isTimeout) {
        setError('Server took too long to confirm the response. Safe duplicate prevention is enabled. Click "Save" again to verify or save your lead without creating a duplicate.');
      } else if (isNetworkErr) {
        setError('Connection Error — Unable to reach the server. Please check your network connection and try again.');
      } else {
        setError(err.message || 'An unexpected error occurred while saving the lead.');
      }
      setSubmitting(false);
      return;
    }

    // STEP 2: Handle post-save navigation and notifications safely
    // Once saveSucceeded is true, the lead IS permanently in the database.
    // Subsequent actions MUST NEVER report that the save failed!
    setIsDirty(false);
    setSubmitting(false);
    const leadCode = savedLead?.leadId || savedLead?.lead_id || 'Lead';

    if (shouldClose) {
      try {
        navigate(isEditMode ? `/crm/leads/${id}` : '/crm/leads', {
          state: {
            successMessage: isEditMode
              ? `Lead ${leadCode} updated successfully.`
              : `Lead ${leadCode} created successfully.`
          }
        });
      } catch (navErr) {
        console.error('Post-save navigation error:', navErr);
        setSuccessMsg(isEditMode ? `Lead ${leadCode} updated successfully.` : `Lead ${leadCode} created successfully.`);
      }
    } else {
      setSuccessMsg(isEditMode ? `Lead ${leadCode} saved successfully.` : `Lead ${leadCode} created successfully.`);
      setTimeout(() => setSuccessMsg(null), 5000);
      if (!isEditMode && savedLead?.id) {
        try {
          navigate(`/crm/leads/${savedLead.id}`, {
            state: {
              successMessage: `Lead ${leadCode} created successfully.`
            }
          });
        } catch (navErr) {
          console.error('Post-save detail navigation error:', navErr);
        }
      }
    }
  };

  const handleCancel = () => {
    if (isDirty) {
      setShowCancelConfirm(true);
    } else {
      navigate(isEditMode ? `/crm/leads/${id}` : '/crm/leads');
    }
  };

  if (loadingLead) {
    return (
      <div className="page-body" style={{ display: 'flex', justifyContent: 'center', alignItems: 'center', minHeight: '60vh' }}>
        <div style={{ color: 'var(--text-secondary)' }}>Loading lead details...</div>
      </div>
    );
  }

  return (
    <div className="page-body" style={{ maxWidth: '1200px', margin: '0 auto', paddingBottom: '3rem' }}>
      {/* Top Header Command Bar */}
      <PageHeader
        title={isEditMode ? `Edit Lead — ${formData.topic || id}` : 'New Lead'}
        subtitle="Enter initial enquiry details. Leads capture direct contact and company data without requiring permanent account records."
        breadcrumbs={[
          { label: 'CRM', to: '/crm/dashboard' },
          { label: 'Leads', to: '/crm/leads' },
          { label: isEditMode ? 'Edit Lead' : 'New Lead' }
        ]}
        actions={
          <div style={{ display: 'flex', alignItems: 'center', gap: 'var(--space-2)' }}>
            <Button
              type="button"
              variant="secondary"
              onClick={handleCancel}
              disabled={submitting}
              icon={X}
            >
              Cancel
            </Button>
            <Button
              type="button"
              variant="secondary"
              onClick={() => handleSubmit(true)}
              disabled={submitting}
              icon={Save}
            >
              Save & Close
            </Button>
            <Button
              type="button"
              variant="primary"
              onClick={() => handleSubmit(false)}
              disabled={submitting}
              icon={Check}
            >
              {submitting ? 'Saving...' : 'Save'}
            </Button>
          </div>
        }
      />

      {/* Notifications */}
      {error && (
        <div style={{
          padding: '1rem',
          background: 'var(--danger-bg)',
          border: '1px solid var(--danger-border)',
          borderRadius: 'var(--radius-md)',
          color: 'var(--danger-text)',
          marginBottom: '1.5rem',
          display: 'flex',
          alignItems: 'center',
          gap: '0.75rem'
        }}>
          <AlertCircle size={20} style={{ flexShrink: 0 }} />
          <div>{error}</div>
        </div>
      )}

      {successMsg && (
        <div style={{
          padding: '1rem',
          background: 'var(--success-bg)',
          border: '1px solid var(--success-border)',
          borderRadius: 'var(--radius-md)',
          color: 'var(--success-text)',
          marginBottom: '1.5rem',
          display: 'flex',
          alignItems: 'center',
          gap: '0.75rem'
        }}>
          <CheckCircle2 size={20} style={{ flexShrink: 0 }} />
          <div>{successMsg}</div>
        </div>
      )}

      {/* Unsaved Changes Confirmation Modal */}
      {showCancelConfirm && (
        <div className="modal-backdrop" style={{
          position: 'fixed',
          top: 0,
          left: 0,
          right: 0,
          bottom: 0,
          background: 'rgba(15, 23, 42, 0.6)',
          backdropFilter: 'blur(4px)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          zIndex: 1050
        }}>
          <div className="glass-panel" style={{
            maxWidth: '450px',
            width: '90%',
            padding: '2rem',
            borderRadius: 'var(--radius-lg)',
            boxShadow: 'var(--modal-shadow)'
          }}>
            <h3 style={{ fontSize: '1.25rem', fontWeight: 600, color: 'var(--text-primary)', marginBottom: '0.75rem' }}>
              Discard unsaved changes?
            </h3>
            <p style={{ color: 'var(--text-secondary)', fontSize: '0.9rem', marginBottom: '1.5rem', lineHeight: 1.5 }}>
              You have unsaved changes on this Lead form. Are you sure you want to discard them and leave?
            </p>
            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.75rem' }}>
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => setShowCancelConfirm(false)}
              >
                Keep Editing
              </button>
              <button
                type="button"
                className="btn btn-danger"
                onClick={() => navigate(isEditMode ? `/crm/leads/${id}` : '/crm/leads')}
              >
                Discard & Leave
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Form Container Grid */}
      <form onSubmit={(e) => { e.preventDefault(); handleSubmit(false); }}>
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>

          {/* SECTION 1 — CONTACT */}
          <div className="glass-panel" style={{ padding: '1.5rem', borderRadius: 'var(--radius-md)', boxShadow: 'var(--card-shadow)' }}>
            <div style={{
              display: 'flex',
              alignItems: 'center',
              gap: '0.6rem',
              marginBottom: '1.25rem',
              paddingBottom: '0.75rem',
              borderBottom: '1px solid var(--border-color)'
            }}>
              <div style={{
                width: '32px',
                height: '32px',
                borderRadius: 'var(--radius-sm)',
                background: 'var(--accent-light)',
                color: 'var(--accent-primary)',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center'
              }}>
                <User size={18} />
              </div>
              <div>
                <h2 style={{ fontSize: '1.1rem', fontWeight: 600, margin: 0, color: 'var(--text-primary)' }}>
                  Contact Information
                </h2>
                <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
                  Individual contact details for this enquiry
                </span>
              </div>
            </div>

            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(280px, 1fr))', gap: '1.25rem' }}>
              {/* Topic / Lead Title */}
              <div style={{ gridColumn: '1 / -1' }}>
                <label className="form-label" style={{ fontWeight: 600 }}>
                  Topic / Lead Title <span style={{ color: 'var(--text-muted)', fontWeight: 400 }}>(Required if Company is blank)</span>
                </label>
                <input
                  type="text"
                  name="topic"
                  value={formData.topic}
                  onChange={handleChange}
                  placeholder="e.g. Biogas Plant Expansion - Phase 2"
                  className={`form-input ${fieldErrors.topic ? 'input-error' : ''}`}
                  style={{ width: '100%' }}
                />
                {fieldErrors.topic && (
                  <span style={{ fontSize: '0.75rem', color: 'var(--danger)', marginTop: '0.25rem', display: 'block' }}>
                    {fieldErrors.topic}
                  </span>
                )}
                <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)', marginTop: '0.25rem', display: 'block' }}>
                  Provide either a Topic/Title or Company Name.
                </span>
              </div>

              {/* Contact Person Name */}
              <div>
                <label className="form-label">Contact Person Name</label>
                <input
                  type="text"
                  name="contactPersonName"
                  value={formData.contactPersonName}
                  onChange={handleChange}
                  placeholder="e.g. Rajesh Sharma"
                  className="form-input"
                  style={{ width: '100%' }}
                />
              </div>

              {/* Designation */}
              <div>
                <label className="form-label">Designation</label>
                <input
                  type="text"
                  name="jobTitle"
                  value={formData.jobTitle}
                  onChange={handleChange}
                  placeholder="e.g. Technical Director"
                  className="form-input"
                  style={{ width: '100%' }}
                />
              </div>

              {/* Email */}
              <div>
                <label className="form-label">Email</label>
                <input
                  type="email"
                  name="contactEmail"
                  value={formData.contactEmail}
                  onChange={handleChange}
                  placeholder="rajesh.sharma@example.com"
                  className={`form-input ${fieldErrors.contactEmail ? 'input-error' : ''}`}
                  style={{ width: '100%' }}
                />
                {fieldErrors.contactEmail && (
                  <span style={{ fontSize: '0.75rem', color: 'var(--danger)', marginTop: '0.25rem', display: 'block' }}>
                    {fieldErrors.contactEmail}
                  </span>
                )}
              </div>

              {/* Mobile */}
              <div>
                <label className="form-label">Mobile</label>
                <input
                  type="tel"
                  name="mobilePhone"
                  value={formData.mobilePhone}
                  onChange={handleChange}
                  placeholder="e.g. +91 98765 43210"
                  className="form-input"
                  style={{ width: '100%' }}
                />
              </div>

              {/* Alternate Mobile */}
              <div>
                <label className="form-label">Alternate Mobile</label>
                <input
                  type="tel"
                  name="alternateMobile"
                  value={formData.alternateMobile}
                  onChange={handleChange}
                  placeholder="e.g. +91 98765 00000"
                  className="form-input"
                  style={{ width: '100%' }}
                />
              </div>
            </div>
          </div>

          {/* SECTION 2 — COMPANY */}
          <div className="glass-panel" style={{ padding: '1.5rem', borderRadius: 'var(--radius-md)', boxShadow: 'var(--card-shadow)' }}>
            <div style={{
              display: 'flex',
              alignItems: 'center',
              gap: '0.6rem',
              marginBottom: '1.25rem',
              paddingBottom: '0.75rem',
              borderBottom: '1px solid var(--border-color)'
            }}>
              <div style={{
                width: '32px',
                height: '32px',
                borderRadius: 'var(--radius-sm)',
                background: '#fef3c7',
                color: '#d97706',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center'
              }}>
                <Building size={18} />
              </div>
              <div>
                <h2 style={{ fontSize: '1.1rem', fontWeight: 600, margin: 0, color: 'var(--text-primary)' }}>
                  Company Information
                </h2>
                <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
                  Organization details (an Account record will only be mapped or created at qualification time)
                </span>
              </div>
            </div>

            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(280px, 1fr))', gap: '1.25rem' }}>
              {/* Company Name */}
              <div>
                <label className="form-label" style={{ fontWeight: 600 }}>
                  Company / Organization Name <span style={{ color: 'var(--text-muted)', fontWeight: 400 }}>(Required if Topic is blank)</span>
                </label>
                <input
                  type="text"
                  name="companyName"
                  value={formData.companyName}
                  onChange={handleChange}
                  placeholder="e.g. GreenTech Bio-Energies Pvt Ltd"
                  className={`form-input ${fieldErrors.companyName ? 'input-error' : ''}`}
                  style={{ width: '100%' }}
                />
                {fieldErrors.companyName && (
                  <span style={{ fontSize: '0.75rem', color: 'var(--danger)', marginTop: '0.25rem', display: 'block' }}>
                    {fieldErrors.companyName}
                  </span>
                )}
              </div>

              {/* Client Site Name */}
              <div>
                <label className="form-label">Client Site Name</label>
                <input
                  type="text"
                  name="siteName"
                  value={formData.siteName}
                  onChange={handleChange}
                  placeholder="e.g. Pune Plant / Unit 2"
                  className="form-input"
                  style={{ width: '100%' }}
                />
                <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)', marginTop: '0.25rem', display: 'block' }}>
                  Specific facility, plant, or branch site name
                </span>
              </div>

              {/* Website */}
              <div>
                <label className="form-label">Website</label>
                <input
                  type="text"
                  name="websiteLink"
                  value={formData.websiteLink}
                  onChange={handleChange}
                  placeholder="e.g. https://www.greentech-bio.com"
                  className="form-input"
                  style={{ width: '100%' }}
                />
              </div>

              {/* Industry */}
              <div>
                <label className="form-label">Industry</label>
                <input
                  type="text"
                  name="industry"
                  value={formData.industry}
                  onChange={handleChange}
                  placeholder="e.g. Distilleries, Sugar, Dairy"
                  className="form-input"
                  style={{ width: '100%' }}
                />
              </div>

              {/* Company Email */}
              <div>
                <label className="form-label">Company Email</label>
                <input
                  type="email"
                  name="companyEmail"
                  value={formData.companyEmail}
                  onChange={handleChange}
                  placeholder="e.g. info@greentech-bio.com"
                  className={`form-input ${fieldErrors.companyEmail ? 'input-error' : ''}`}
                  style={{ width: '100%' }}
                />
                {fieldErrors.companyEmail && (
                  <span style={{ fontSize: '0.75rem', color: 'var(--danger)', marginTop: '0.25rem', display: 'block' }}>
                    {fieldErrors.companyEmail}
                  </span>
                )}
              </div>

              {/* Company Phone */}
              <div>
                <label className="form-label">Company Phone</label>
                <input
                  type="tel"
                  name="businessPhone"
                  value={formData.businessPhone}
                  onChange={handleChange}
                  placeholder="e.g. +91 22 2345 6789"
                  className="form-input"
                  style={{ width: '100%' }}
                />
              </div>

              {/* Address */}
              <div>
                <label className="form-label">Address</label>
                <input
                  type="text"
                  name="location"
                  value={formData.location}
                  onChange={handleChange}
                  placeholder="e.g. Plot 42, MIDC Industrial Area"
                  className="form-input"
                  style={{ width: '100%' }}
                />
              </div>

              {/* City */}
              <div>
                <label className="form-label">City</label>
                <input
                  type="text"
                  name="city"
                  value={formData.city}
                  onChange={handleChange}
                  placeholder="e.g. Pune"
                  className="form-input"
                  style={{ width: '100%' }}
                />
              </div>

              {/* State */}
              <div>
                <label className="form-label">State</label>
                <input
                  type="text"
                  name="state"
                  value={formData.state}
                  onChange={handleChange}
                  placeholder="e.g. Maharashtra"
                  className="form-input"
                  style={{ width: '100%' }}
                />
              </div>

              {/* Country */}
              <div>
                <label className="form-label">Country</label>
                <input
                  type="text"
                  name="country"
                  value={formData.country}
                  onChange={handleChange}
                  placeholder="e.g. India"
                  className="form-input"
                  style={{ width: '100%' }}
                />
              </div>

              {/* Postal Code */}
              <div>
                <label className="form-label">Postal Code</label>
                <input
                  type="text"
                  name="postalCode"
                  value={formData.postalCode}
                  onChange={handleChange}
                  placeholder="e.g. 411001"
                  className="form-input"
                  style={{ width: '100%' }}
                />
              </div>

              {/* Initial Communication Channel */}
              <div>
                <label className="form-label">Initial Communication Channel</label>
                <select
                  name="communicationChannel"
                  value={formData.communicationChannel}
                  onChange={handleChange}
                  className="form-select"
                  style={{ width: '100%' }}
                >
                  <option value="Email">Email</option>
                  <option value="Phone">Phone</option>
                  <option value="WhatsApp">WhatsApp</option>
                  <option value="In-Person Meeting">In-Person Meeting</option>
                  <option value="Website">Website Form</option>
                  <option value="Expo">Trade Show / Expo</option>
                </select>
              </div>

              {/* Date Connected */}
              <div>
                <label className="form-label">Date Connected</label>
                <input
                  type="date"
                  name="connectedDate"
                  value={formData.connectedDate}
                  onChange={handleChange}
                  className="form-input"
                  style={{ width: '100%' }}
                />
              </div>
            </div>
          </div>

          {/* SECTION 3 — ADDITIONAL LEAD INFORMATION (Collapsible) */}
          <div className="glass-panel" style={{ borderRadius: 'var(--radius-md)', boxShadow: 'var(--card-shadow)', overflow: 'hidden' }}>
            <div
              onClick={() => setIsAdditionalInfoOpen(!isAdditionalInfoOpen)}
              style={{
                padding: '1.25rem 1.5rem',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                cursor: 'pointer',
                background: isAdditionalInfoOpen ? 'var(--bg-secondary)' : 'transparent',
                borderBottom: isAdditionalInfoOpen ? '1px solid var(--border-color)' : 'none'
              }}
            >
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem' }}>
                <div style={{
                  width: '32px',
                  height: '32px',
                  borderRadius: 'var(--radius-sm)',
                  background: '#f3e8ff',
                  color: '#9333ea',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center'
                }}>
                  <Info size={18} />
                </div>
                <div>
                  <h2 style={{ fontSize: '1.1rem', fontWeight: 600, margin: 0, color: 'var(--text-primary)' }}>
                    Additional Lead Information
                  </h2>
                  <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
                    Lead Source and Owner assignment
                  </span>
                </div>
              </div>
              <button
                type="button"
                style={{ background: 'none', border: 'none', color: 'var(--text-muted)', cursor: 'pointer' }}
                aria-label="Toggle section"
              >
                {isAdditionalInfoOpen ? <ChevronUp size={20} /> : <ChevronDown size={20} />}
              </button>
            </div>

            {isAdditionalInfoOpen && (
              <div style={{ padding: '1.5rem' }}>
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))', gap: '1.25rem' }}>
                  {/* Lead Source */}
                  <div>
                    <label className="form-label">Lead Source</label>
                    <select
                      name="leadSource"
                      value={formData.leadSource}
                      onChange={handleChange}
                      className="form-select"
                      style={{ width: '100%' }}
                    >
                      {CANONICAL_LEAD_SOURCES.map(source => (
                        <option key={source} value={source}>{source}</option>
                      ))}
                    </select>
                  </div>

                  {/* Lead Owner */}
                  <div>
                    <label className="form-label">Lead Owner</label>
                    <select
                      name="assignedToUserId"
                      value={formData.assignedToUserId}
                      onChange={handleChange}
                      className="form-select"
                      style={{ width: '100%' }}
                    >
                      <option value="">Unassigned</option>
                      {assignees.map(userItem => (
                        <option key={userItem.id} value={userItem.id}>
                          {userItem.name} (@{userItem.username})
                        </option>
                      ))}
                    </select>
                    <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)', marginTop: '0.25rem', display: 'block' }}>
                      Restricted to authorized CRM module personnel.
                    </span>
                  </div>
                </div>
              </div>
            )}
          </div>

          {/* DESCRIPTION AND BUSINESS INFORMATION */}
          <div className="glass-panel" style={{ padding: '1.5rem', borderRadius: 'var(--radius-md)', boxShadow: 'var(--card-shadow)' }}>
            <div style={{
              display: 'flex',
              alignItems: 'center',
              gap: '0.6rem',
              marginBottom: '1.25rem',
              paddingBottom: '0.75rem',
              borderBottom: '1px solid var(--border-color)'
            }}>
              <div style={{
                width: '32px',
                height: '32px',
                borderRadius: 'var(--radius-sm)',
                background: '#dbeafe',
                color: '#2563eb',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center'
              }}>
                <FileText size={18} />
              </div>
              <div>
                <h2 style={{ fontSize: '1.1rem', fontWeight: 600, margin: 0, color: 'var(--text-primary)' }}>
                  Description and Business Information
                </h2>
                <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
                  Enquiry details, business area, and company profile
                </span>
              </div>
            </div>

            {/* Description Textarea */}
            <div style={{ marginBottom: '1.25rem' }}>
              <label className="form-label">Description / Enquiry Summary</label>
              <textarea
                name="description"
                rows={4}
                value={formData.description}
                onChange={handleChange}
                placeholder="Enter client's specific requirements, context, plant capacity, or background..."
                className="form-textarea"
                style={{ width: '100%', resize: 'vertical' }}
              />
            </div>

            {/* Business Info Grid */}
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: '1.25rem' }}>
              {/* Business Area */}
              <div>
                <label className="form-label">Business Area</label>
                <select
                  name="businessArea"
                  value={formData.businessArea}
                  onChange={handleChange}
                  className="form-select"
                  style={{ width: '100%' }}
                >
                  {CANONICAL_BUSINESS_AREAS.map(ba => (
                    <option key={ba} value={ba}>{ba}</option>
                  ))}
                </select>
              </div>

              {/* Currency */}
              <div>
                <label className="form-label">Currency</label>
                <CurrencySelect
                  currencyId={formData.currencyId}
                  currency={formData.currency}
                  onChange={({ currencyId, currency }) => {
                    setFormData(prev => ({ ...prev, currencyId, currency }));
                    setIsDirty(true);
                  }}
                />
              </div>
            </div>
          </div>

          {/* CONTACT METHOD */}
          <div className="glass-panel" style={{ padding: '1.5rem', borderRadius: 'var(--radius-md)', boxShadow: 'var(--card-shadow)' }}>
            <div style={{
              display: 'flex',
              alignItems: 'center',
              gap: '0.6rem',
              marginBottom: '1.25rem',
              paddingBottom: '0.75rem',
              borderBottom: '1px solid var(--border-color)'
            }}>
              <div style={{
                width: '32px',
                height: '32px',
                borderRadius: 'var(--radius-sm)',
                background: '#dcfce7',
                color: '#16a34a',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center'
              }}>
                <Phone size={18} />
              </div>
              <div>
                <h2 style={{ fontSize: '1.1rem', fontWeight: 600, margin: 0, color: 'var(--text-primary)' }}>
                  Contact Method
                </h2>
                <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
                  Allowed channels for client outreach and designation of preferred method
                </span>
              </div>
            </div>

            {/* Multi-select Contact Methods */}
            <div style={{ marginBottom: '1.25rem' }}>
              <label className="form-label" style={{ fontWeight: 600, marginBottom: '0.5rem', display: 'block' }}>
                Supported Contact Methods <span style={{ color: 'var(--danger)' }}>*</span>
              </label>
              <div style={{ display: 'flex', gap: '1rem', flexWrap: 'wrap' }}>
                {CANONICAL_CONTACT_METHODS.map(method => {
                  const isChecked = formData.contactMethods.includes(method);
                  return (
                    <label
                      key={method}
                      style={{
                        display: 'flex',
                        alignItems: 'center',
                        gap: '0.5rem',
                        padding: '0.6rem 1rem',
                        borderRadius: 'var(--radius-sm)',
                        border: `1px solid ${isChecked ? 'var(--accent-primary)' : 'var(--border-color)'}`,
                        background: isChecked ? 'var(--accent-light)' : 'var(--bg-secondary)',
                        color: isChecked ? 'var(--accent-primary)' : 'var(--text-primary)',
                        cursor: 'pointer',
                        fontWeight: isChecked ? 600 : 400,
                        transition: 'all 0.15s ease'
                      }}
                    >
                      <input
                        type="checkbox"
                        checked={isChecked}
                        onChange={() => handleContactMethodToggle(method)}
                        style={{ accentColor: 'var(--accent-primary)' }}
                      />
                      <span>{method}</span>
                    </label>
                  );
                })}
              </div>
              {fieldErrors.contactMethods && (
                <span style={{ fontSize: '0.75rem', color: 'var(--danger)', marginTop: '0.25rem', display: 'block' }}>
                  {fieldErrors.contactMethods}
                </span>
              )}
            </div>

            {/* Preferred Contact Method */}
            <div style={{ maxWidth: '350px' }}>
              <label className="form-label">Preferred Contact Method</label>
              <select
                name="preferredContactMethod"
                value={formData.preferredContactMethod}
                onChange={handleChange}
                className="form-select"
                style={{ width: '100%' }}
              >
                {formData.contactMethods.map(method => (
                  <option key={method} value={method}>{method}</option>
                ))}
              </select>
              <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)', marginTop: '0.25rem', display: 'block' }}>
                Must be one of the selected contact methods above.
              </span>
            </div>
          </div>

          {/* Bottom Actions Bar */}
          <div style={{
            display: 'flex',
            justifyContent: 'flex-end',
            gap: '0.75rem',
            paddingTop: '1rem'
          }}>
            <button
              type="button"
              onClick={handleCancel}
              className="btn btn-secondary"
              disabled={submitting}
            >
              Cancel
            </button>
            <button
              type="button"
              onClick={() => handleSubmit(true)}
              className="btn btn-secondary"
              disabled={submitting}
              style={{ borderColor: 'var(--accent-primary)', color: 'var(--accent-primary)' }}
            >
              Save & Close
            </button>
            <button
              type="button"
              onClick={() => handleSubmit(false)}
              className="btn btn-primary"
              disabled={submitting}
            >
              {submitting ? 'Saving...' : 'Save'}
            </button>
          </div>

        </div>
      </form>
    </div>
  );
}
