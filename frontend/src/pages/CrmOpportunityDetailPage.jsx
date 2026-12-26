import React, { useState, useEffect, useCallback } from 'react';
import { useParams, useNavigate, useSearchParams, Link } from 'react-router-dom';
import {
  Briefcase,
  Building,
  User,
  Layers,
  ExternalLink,
  Edit,
  CheckCircle2,
  Clock,
  AlertCircle,
  Plus,
  RefreshCw,
  FileText,
  FileCheck,
  DollarSign,
  Tag,
  Mail,
  Phone,
  Globe,
  MapPin,
  ArrowLeft,
  MessageSquare,
  List,
  Trash2,
  Search
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import crmService from '../services/crmService';
import catalogueService from '../services/catalogueService';
import quotationService from '../services/quotationService';
import { PageHeader, Button } from '../components/ui';

const BUSINESS_AREAS = ['Biogas', 'WWT'];

export default function CrmOpportunityDetailPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const { hasPermission } = useAuth();

  const [opportunity, setOpportunity] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [successMsg, setSuccessMsg] = useState(null);
  const [warningMsg, setWarningMsg] = useState(null);

  // Modals state
  const [isCommModalOpen, setIsCommModalOpen] = useState(false);

  // Edit Opportunity Overview State
  const [isEditing, setIsEditing] = useState(false);
  const [savingOverview, setSavingOverview] = useState(false);
  const [editFormData, setEditFormData] = useState({
    name: '',
    currencyId: '',
    currency: 'INR',
    priceListId: '',
    estimatedValue: '',
    expectedCloseDate: '',
    actualCloseDate: '',
    businessArea: 'Biogas',
    description: '',
    subStatus: '',
    requirementTypes: []
  });

  // Currency Master & Price List lookup state
  const [currencies, setCurrencies] = useState([]);
  const [currencySearch, setCurrencySearch] = useState('');
  const [availablePriceLists, setAvailablePriceLists] = useState([]);
  const [selectedPriceListDetail, setSelectedPriceListDetail] = useState(null);

  // Contact Management state (Primary Contact + Optional Additional Contacts)
  const [isEditingContacts, setIsEditingContacts] = useState(false);
  const [allContacts, setAllContacts] = useState([]);
  const [contactSearch, setContactSearch] = useState('');
  const [selectedPrimaryContactId, setSelectedPrimaryContactId] = useState('');
  const [selectedAdditionalContactIds, setSelectedAdditionalContactIds] = useState([]);
  const [pendingAdditionalContactId, setPendingAdditionalContactId] = useState('');
  const [savingContacts, setSavingContacts] = useState(false);

  // Active Tab: 'details' | 'items' | 'quotations'
  const initialTab = ['details', 'items', 'quotations'].includes(searchParams.get('tab'))
    ? searchParams.get('tab')
    : 'details';
  const [activeTab, setActiveTab] = useState(initialTab);

  // Quotations Subgrid State
  const [opportunityQuotations, setOpportunityQuotations] = useState([]);
  const [loadingQuotations, setLoadingQuotations] = useState(false);
  const [quotationsError, setQuotationsError] = useState(null);

  // Independent Opportunity Items State (strictly separate from Quotation Items)
  const [opportunityItems, setOpportunityItems] = useState([]);
  const [loadingItems, setLoadingItems] = useState(false);
  const [itemsError, setItemsError] = useState(null);
  const [isAddItemModalOpen, setIsAddItemModalOpen] = useState(false);
  const [serviceOptions, setServiceOptions] = useState([]);
  const [loadingServices, setLoadingServices] = useState(false);
  const [serviceSearch, setServiceSearch] = useState('');
  const [addItemForm, setAddItemForm] = useState({
    serviceId: '',
    quantity: '1',
    description: ''
  });
  const [addItemError, setAddItemError] = useState(null);
  const [submittingItem, setSubmittingItem] = useState(false);

  // Interaction History State
  const [communications, setCommunications] = useState([]);
  const [loadingComms, setLoadingComms] = useState(false);
  const [commChannelFilter, setCommChannelFilter] = useState('ALL');
  const [submittingComm, setSubmittingComm] = useState(false);
  const [commFormData, setCommFormData] = useState({
    communicationChannel: 'PHONE',
    communicationDate: new Date().toISOString().slice(0, 16),
    subject: '',
    summary: '',
    outcome: 'Follow-up Required',
    nextFollowUpDate: ''
  });

  const canEdit = hasPermission('crm.opportunity.edit') || hasPermission('crm.lead.edit');

  // Format calendar date
  const formatDateOnly = (dateStr) => {
    if (!dateStr) return '—';
    try {
      const cleanDate = dateStr.slice(0, 10);
      const [year, month, day] = cleanDate.split('-').map(Number);
      if (!year || !month || !day) return dateStr;
      const d = new Date(year, month - 1, day);
      return d.toLocaleDateString('en-GB', {
        day: '2-digit',
        month: 'short',
        year: 'numeric'
      });
    } catch {
      return dateStr;
    }
  };

  // Format ISO timestamp to readable date-time
  const formatDateTime = (isoStr) => {
    if (!isoStr) return '—';
    try {
      const d = new Date(isoStr);
      return d.toLocaleString('en-IN', {
        timeZone: 'Asia/Kolkata',
        day: '2-digit',
        month: 'short',
        year: 'numeric',
        hour: '2-digit',
        minute: '2-digit',
        hour12: true
      });
    } catch {
      return isoStr;
    }
  };

  // Fetch Opportunity Details
  const fetchOpportunityDetails = useCallback(async () => {
    if (!id) return;
    setLoading(true);
    setError(null);
    try {
      const res = await crmService.getOpportunityById(id);
      const opp = res.data?.opportunity || res.data;
      if (opp) {
        setOpportunity(opp);
        const rawBa = (opp.businessArea || 'Biogas').trim();
        const normalizedBa = rawBa === 'Biogas' ? 'Biogas' : (rawBa.toLowerCase().includes('wwt') || rawBa.toLowerCase().includes('waste') ? 'WWT' : rawBa);
        setEditFormData({
          name: opp.name || '',
          currencyId: opp.currencyId || '',
          currency: opp.currency || 'INR',
          priceListId: opp.priceListId || '',
          estimatedValue: opp.estimatedValue != null ? String(opp.estimatedValue) : '',
          expectedCloseDate: opp.expectedCloseDate ? opp.expectedCloseDate.slice(0, 10) : '',
          actualCloseDate: opp.actualCloseDate ? opp.actualCloseDate.slice(0, 10) : '',
          businessArea: normalizedBa,
          description: opp.description || opp.requirementSummary || '',
          subStatus: opp.subStatus || '',
          requirementTypes: opp.requirementTypes || []
        });
        setSelectedPrimaryContactId(opp.contactId || '');
        setSelectedAdditionalContactIds(opp.additionalContactIds || []);
      }
    } catch (err) {
      console.error('Failed to load opportunity:', err);
      setError(err.response?.data?.message || err.message || 'Failed to load opportunity details.');
    } finally {
      setLoading(false);
    }
  }, [id]);

  // Fetch Independent Opportunity Items
  const fetchOpportunityItems = useCallback(async () => {
    if (!id) return;
    setLoadingItems(true);
    setItemsError(null);
    try {
      const res = await crmService.getOpportunityItems(id);
      setOpportunityItems(res.data?.items || []);
    } catch (err) {
      console.error('Failed to load opportunity items:', err);
      setItemsError(err.response?.data?.message || err.response?.data?.detail || err.message || 'Failed to load opportunity items.');
      setOpportunityItems([]);
    } finally {
      setLoadingItems(false);
    }
  }, [id]);

  // Fetch Quotations linked to this Opportunity
  const fetchOpportunityQuotations = useCallback(async () => {
    const targetOppId = opportunity?.id || id;
    if (!targetOppId) return;
    setLoadingQuotations(true);
    setQuotationsError(null);
    try {
      const res = await quotationService.listQuotations({ opportunityId: targetOppId, limit: 100 });
      setOpportunityQuotations(res.data?.quotations || []);
    } catch (err) {
      console.error('Failed to load opportunity quotations:', err);
      setQuotationsError(err.response?.data?.message || err.response?.data?.detail || err.message || 'Failed to load quotations.');
      setOpportunityQuotations([]);
    } finally {
      setLoadingQuotations(false);
    }
  }, [opportunity?.id, id]);

  useEffect(() => {
    if (opportunity?.id) {
      fetchOpportunityQuotations();
    }
  }, [opportunity?.id, fetchOpportunityQuotations]);

  // Load active & valid Price Lists matching Opportunity/Account currency
  useEffect(() => {
    const targetCurrency = (opportunity?.account?.currency || editFormData.currency || opportunity?.currency || 'INR').toUpperCase();
    const todayIso = new Date().toISOString().slice(0, 10);
    let cancelled = false;
    async function loadPriceListsForOpp() {
      try {
        const res = await quotationService.listPriceLists(true, { currency: targetCurrency, validOn: todayIso });
        if (!cancelled && res.data?.success) {
          setAvailablePriceLists(res.data.price_lists || []);
        }
      } catch (err) {
        console.warn('Failed to load Price Lists for Opportunity:', err);
      }
    }
    loadPriceListsForOpp();
    return () => { cancelled = true; };
  }, [opportunity?.account?.currency, opportunity?.currency, editFormData.currency]);

  // Load full details of the selected Opportunity Price List (for Add Item pricing)
  useEffect(() => {
    const plId = opportunity?.priceListId;
    if (!plId) {
      setSelectedPriceListDetail(null);
      return;
    }
    let cancelled = false;
    quotationService.getPriceList(plId)
      .then((res) => {
        if (!cancelled && res.data?.price_list) {
          setSelectedPriceListDetail(res.data.price_list);
        }
      })
      .catch(() => {
        if (!cancelled) setSelectedPriceListDetail(null);
      });
    return () => { cancelled = true; };
  }, [opportunity?.priceListId]);

  // Fetch active Service Master options for Add Item modal
  const fetchActiveServices = useCallback(async () => {
    setLoadingServices(true);
    try {
      const res = await catalogueService.getServices({ isActive: true, pageSize: 500 });
      const raw = res.data?.services || res.data?.items || (Array.isArray(res.data) ? res.data : []);
      const activeOnly = raw.filter((s) => s && s.isActive !== false && s.is_active !== false && !s.isDeleted && !s.is_deleted);
      setServiceOptions(activeOnly);
    } catch (err) {
      console.error('Failed to load Service Master:', err);
      setServiceOptions([]);
    } finally {
      setLoadingServices(false);
    }
  }, []);

  // Fetch Communications (both Opportunity and linked Lead history)
  const fetchCommunications = useCallback(async () => {
    if (!id) return;
    setLoadingComms(true);
    try {
      const oppCommsRes = await crmService.getOpportunityCommunications(id);
      let oppComms = oppCommsRes.data?.communications || [];

      // If opportunity originated from a lead, also fetch lead communications for unified timeline
      if (opportunity?.originatingLead?.id || opportunity?.originatingLeadId) {
        const leadId = opportunity.originatingLead?.id || opportunity.originatingLeadId;
        try {
          const leadCommsRes = await crmService.getLeadCommunications(leadId);
          const leadComms = (leadCommsRes.data?.communications || []).map(c => ({
            ...c,
            isLeadHistory: true
          }));
          oppComms = [...oppComms, ...leadComms];
        } catch (leadErr) {
          console.warn('Failed to load originating lead comms:', leadErr);
        }
      }

      // Sort chronological descending
      oppComms.sort((a, b) => new Date(b.communicationDate || b.createdAt) - new Date(a.communicationDate || a.createdAt));
      setCommunications(oppComms);
    } catch (err) {
      console.error('Failed to load communications:', err);
    } finally {
      setLoadingComms(false);
    }
  }, [id, opportunity]);

  useEffect(() => {
    fetchOpportunityDetails();
  }, [fetchOpportunityDetails]);

  // Load Currency Master and Contacts Master for lookups
  useEffect(() => {
    async function loadMasters() {
      try {
        const [currRes, contRes] = await Promise.allSettled([
          catalogueService.getCurrencies({ includeInactive: false }),
          crmService.getContacts({ limit: 500 })
        ]);
        if (currRes.status === 'fulfilled') {
          const list = currRes.value.data?.currencies || (Array.isArray(currRes.value.data) ? currRes.value.data : []);
          setCurrencies(list);
        }
        if (contRes.status === 'fulfilled' && contRes.value.data?.success) {
          setAllContacts(contRes.value.data.contacts || []);
        }
      } catch (err) {
        console.warn('Failed to load Currency or Contacts master:', err);
      }
    }
    loadMasters();
  }, []);

  // Stage History state & fetcher
  const [stageHistory, setStageHistory] = useState([]);
  const [loadingHistory, setLoadingHistory] = useState(false);

  const fetchStageHistory = useCallback(async () => {
    if (!id) return;
    setLoadingHistory(true);
    try {
      const res = await crmService.getOpportunityStageHistory(id);
      if (res.data?.success) {
        setStageHistory(res.data.history || []);
      }
    } catch (err) {
      console.error('Failed to load stage history:', err);
    } finally {
      setLoadingHistory(false);
    }
  }, [id]);

  useEffect(() => {
    if (opportunity?.id) {
      fetchOpportunityItems();
      fetchCommunications();
      fetchStageHistory();
    }
  }, [opportunity?.id, fetchOpportunityItems, fetchCommunications, fetchStageHistory]);

  // Automated Stage Transition Business Handlers
  const handleConfirmOrder = async () => {
    const notes = window.prompt('Enter work execution / order confirmation details:', 'Order confirmed and execution initiated');
    if (!notes) return;
    try {
      const res = await crmService.confirmOpportunityOrder(id, { workExecutionNotes: notes });
      if (res.data?.success) {
        setSuccessMsg('Order confirmed! Opportunity stage advanced to Supply.');
        setTimeout(() => setSuccessMsg(null), 4000);
        fetchOpportunityDetails();
        fetchStageHistory();
      }
    } catch (err) {
      setError(err.response?.data?.message || 'Failed to confirm order.');
    }
  };

  const handleTrackPayment = async () => {
    const ref = window.prompt('Enter payment tracking reference / notes:', 'Payment tracking initiated');
    if (!ref) return;
    try {
      const res = await crmService.trackOpportunityPayment(id, { paymentReference: ref });
      if (res.data?.success) {
        setSuccessMsg('Payment tracking started! Opportunity stage advanced to Payment.');
        setTimeout(() => setSuccessMsg(null), 4000);
        fetchOpportunityDetails();
        fetchStageHistory();
      }
    } catch (err) {
      setError(err.response?.data?.message || 'Failed to start payment tracking.');
    }
  };

  const handleMarkDormant = async () => {
    const reason = window.prompt('Enter reason for marking opportunity dormant / on hold:', 'Client delayed project decision');
    if (!reason) return;
    try {
      const res = await crmService.markOpportunityDormant(id, { dormantReason: reason });
      if (res.data?.success) {
        setSuccessMsg('Opportunity moved to Dormant stage.');
        setTimeout(() => setSuccessMsg(null), 4000);
        fetchOpportunityDetails();
        fetchStageHistory();
      }
    } catch (err) {
      setError(err.response?.data?.message || 'Failed to mark opportunity dormant.');
    }
  };

  const handleReactivate = async () => {
    if (!window.confirm('Reactivate this dormant opportunity back to Enquiry stage?')) return;
    try {
      const res = await crmService.reactivateOpportunity(id);
      if (res.data?.success) {
        setSuccessMsg('Opportunity reactivated to Enquiry stage.');
        setTimeout(() => setSuccessMsg(null), 4000);
        fetchOpportunityDetails();
        fetchStageHistory();
      }
    } catch (err) {
      setError(err.response?.data?.message || 'Failed to reactivate opportunity.');
    }
  };

  // Handle Cancel Overview Edit
  const handleCancelOverview = () => {
    if (opportunity) {
      const rawBa = (opportunity.businessArea || 'Biogas').trim();
      const normalizedBa = rawBa === 'Biogas' ? 'Biogas' : (rawBa.toLowerCase().includes('wwt') || rawBa.toLowerCase().includes('waste') ? 'WWT' : rawBa);
      setEditFormData({
        name: opportunity.name || '',
        currencyId: opportunity.currencyId || '',
        currency: opportunity.currency || 'INR',
        estimatedValue: opportunity.estimatedValue != null ? String(opportunity.estimatedValue) : '',
        expectedCloseDate: opportunity.expectedCloseDate ? opportunity.expectedCloseDate.slice(0, 10) : '',
        actualCloseDate: opportunity.actualCloseDate ? opportunity.actualCloseDate.slice(0, 10) : '',
        businessArea: normalizedBa,
        description: opportunity.description || opportunity.requirementSummary || '',
        subStatus: opportunity.subStatus || '',
        requirementTypes: opportunity.requirementTypes || []
      });
    }
    setCurrencySearch('');
    setIsEditing(false);
  };

  // Handle Save Overview
  const handleSaveOverview = async (e) => {
    e.preventDefault();
    if (savingOverview) return;
    if (!editFormData.name.trim()) {
      setError('Opportunity Title is required.');
      return;
    }
    if (!BUSINESS_AREAS.includes(editFormData.businessArea)) {
      setError('Business Area must be either Biogas or WWT.');
      return;
    }
    if (editFormData.estimatedValue !== '' && Number(editFormData.estimatedValue) < 0) {
      setError('Estimated Deal Value cannot be negative.');
      return;
    }
    setSavingOverview(true);
    setError(null);
    try {
      await crmService.updateOpportunity(id, {
        name: editFormData.name.trim(),
        currencyId: editFormData.currencyId || null,
        currency: editFormData.currency,
        priceListId: editFormData.priceListId || null,
        estimatedValue: editFormData.estimatedValue !== '' ? Number(editFormData.estimatedValue) : null,
        expectedCloseDate: editFormData.expectedCloseDate || null,
        actualCloseDate: editFormData.actualCloseDate || null,
        businessArea: editFormData.businessArea,
        description: editFormData.description.trim(),
        subStatus: editFormData.subStatus ? editFormData.subStatus.trim() : null
      });
      setIsEditing(false);
      setSuccessMsg('Opportunity overview updated successfully.');
      setTimeout(() => setSuccessMsg(null), 4000);
      await fetchOpportunityDetails();
    } catch (err) {
      setError(err.response?.data?.message || err.response?.data?.detail || 'Failed to update opportunity overview.');
    } finally {
      setSavingOverview(false);
    }
  };

  // Handle Save Contacts (Primary + Optional Additional Contacts)
  const handleSaveContacts = async () => {
    if (savingContacts) return;
    setSavingContacts(true);
    setError(null);
    try {
      const cleanedAdditional = selectedAdditionalContactIds.filter((cid) => cid && cid !== selectedPrimaryContactId);
      await crmService.updateOpportunity(id, {
        contactId: selectedPrimaryContactId || null,
        additionalContactIds: cleanedAdditional
      });
      setIsEditingContacts(false);
      setSuccessMsg('Opportunity contacts updated successfully.');
      setTimeout(() => setSuccessMsg(null), 4000);
      await fetchOpportunityDetails();
    } catch (err) {
      setError(err.response?.data?.message || err.response?.data?.detail || 'Failed to update opportunity contacts.');
    } finally {
      setSavingContacts(false);
    }
  };

  // Handle Log Interaction Submit
  const handleLogInteraction = async (e) => {
    e.preventDefault();
    if (!commFormData.summary.trim()) {
      alert('Interaction notes / description is required.');
      return;
    }
    setSubmittingComm(true);
    try {
      await crmService.addOpportunityCommunication(id, {
        communicationChannel: commFormData.communicationChannel,
        communicationDate: commFormData.communicationDate ? new Date(commFormData.communicationDate).toISOString() : new Date().toISOString(),
        subject: commFormData.subject.trim() || undefined,
        summary: commFormData.summary.trim(),
        outcome: commFormData.outcome || undefined,
        nextFollowUpDate: commFormData.nextFollowUpDate ? new Date(commFormData.nextFollowUpDate).toISOString() : undefined
      });
      setIsCommModalOpen(false);
      setCommFormData({
        communicationChannel: 'PHONE',
        communicationDate: new Date().toISOString().slice(0, 16),
        subject: '',
        summary: '',
        outcome: 'Follow-up Required',
        nextFollowUpDate: ''
      });
      setSuccessMsg('Interaction logged successfully.');
      setTimeout(() => setSuccessMsg(null), 4000);
      fetchCommunications();
    } catch (err) {
      alert(err.response?.data?.message || err.response?.data?.detail || 'Failed to log interaction.');
    } finally {
      setSubmittingComm(false);
    }
  };

  // Open Add Item Modal
  const handleOpenAddItemModal = () => {
    setAddItemError(null);
    setServiceSearch('');
    setAddItemForm({ serviceId: '', quantity: '1', description: '' });
    setIsAddItemModalOpen(true);
    if (serviceOptions.length === 0) {
      fetchActiveServices();
    }
  };

  // Submit New Opportunity Item
  const handleAddOpportunityItem = async (e) => {
    e.preventDefault();
    if (submittingItem) return;

    if (!addItemForm.serviceId) {
      setAddItemError('Please select a service from the Service Master.');
      return;
    }
    const rawQty = String(addItemForm.quantity ?? '').trim();
    if (!/^\d+$/.test(rawQty) || Number(rawQty) < 1) {
      setAddItemError('Quantity must be a whole number greater than zero.');
      return;
    }
    const qtyNum = parseInt(rawQty, 10);
    if (addItemForm.description && addItemForm.description.length > 2000) {
      setAddItemError('Description must not exceed 2000 characters.');
      return;
    }

    setSubmittingItem(true);
    setAddItemError(null);
    try {
      await crmService.addOpportunityItem(id, {
        service_id: addItemForm.serviceId,
        quantity: qtyNum,
        description: addItemForm.description.trim() || null
      });
      setIsAddItemModalOpen(false);
      setAddItemForm({ serviceId: '', quantity: '1', description: '' });
      setSuccessMsg('Opportunity item added successfully.');
      setTimeout(() => setSuccessMsg(null), 4000);
      await fetchOpportunityItems();
    } catch (err) {
      const msg = err.response?.data?.message || err.response?.data?.detail || err.message || 'Failed to add opportunity item.';
      setAddItemError(msg);
    } finally {
      setSubmittingItem(false);
    }
  };

  const handleDeleteOpportunityItem = async (itemId) => {
    if (!window.confirm('Remove this item from the Opportunity?')) return;
    setItemsError(null);
    try {
      await crmService.deleteOpportunityItem(id, itemId);
      setSuccessMsg('Opportunity item removed successfully.');
      setTimeout(() => setSuccessMsg(null), 4000);
      await fetchOpportunityItems();
    } catch (err) {
      setItemsError(err.response?.data?.message || err.response?.data?.detail || err.message || 'Failed to remove item.');
    }
  };

  // Stage Badge helper
  const getStageBadgeStyle = (stage) => {
    switch (stage) {
      case 'Enquiry':
        return { background: '#eff6ff', color: '#1d4ed8', border: '1px solid #bfdbfe' };
      case 'Offer':
        return { background: '#ede9fe', color: '#6d28d9', border: '1px solid #ddd6fe' };
      case 'Negotiation':
        return { background: '#fef3c7', color: '#b45309', border: '1px solid #fde68a' };
      case 'Supply':
        return { background: '#ecfeff', color: '#0e7490', border: '1px solid #a5f3fc' };
      case 'Payment':
        return { background: '#ecfdf5', color: '#047857', border: '1px solid #a7f3d0' };
      case 'Dormant':
        return { background: '#f1f5f9', color: '#475569', border: '1px solid #cbd5e1' };
      default:
        return { background: '#f8fafc', color: '#334155', border: '1px solid #e2e8f0' };
    }
  };

  // Filtered Communications
  const filteredCommunications = communications.filter(comm => {
    if (commChannelFilter === 'ALL') return true;
    return comm.communicationChannel === commChannelFilter;
  });

  if (loading) {
    return (
      <div className="page-body" style={{ textAlign: 'center', padding: '5rem 0', color: 'var(--text-secondary)' }}>
        <RefreshCw size={28} className="spin" style={{ margin: '0 auto 1rem', display: 'block', color: 'var(--accent-primary)' }} />
        Loading opportunity details and commercial records...
      </div>
    );
  }

  if (error || !opportunity) {
    return (
      <div className="page-body">
        <div className="glass-panel" style={{ padding: '3rem', textAlign: 'center', maxWidth: '540px', margin: '3rem auto' }}>
          <AlertCircle size={40} color="var(--danger)" style={{ margin: '0 auto 1rem', display: 'block' }} />
          <h2 style={{ marginBottom: '0.75rem', color: 'var(--danger)' }}>Unable to View Opportunity</h2>
          <p style={{ color: 'var(--text-secondary)', marginBottom: '1.5rem' }}>{error || 'Opportunity not found.'}</p>
          <div style={{ display: 'flex', gap: '0.75rem', justifyContent: 'center' }}>
            <button
              onClick={() => fetchOpportunityDetails()}
              className="btn btn-primary"
              style={{ display: 'inline-flex', alignItems: 'center', gap: '0.5rem' }}
            >
              <RefreshCw size={15} /> Try Again
            </button>
            <button onClick={() => navigate('/crm/opportunities')} className="btn btn-secondary">
              ← Return to Opportunities
            </button>
          </div>
        </div>
      </div>
    );
  }

  const stageStyle = getStageBadgeStyle(opportunity.stage);

  return (
    <div className="page-body">
      {/* Success Notification Banner */}
      {successMsg && (
        <div style={{
          padding: '0.85rem 1rem',
          background: '#ecfdf5',
          border: '1px solid #a7f3d0',
          borderRadius: '8px',
          color: '#065f46',
          marginBottom: '1rem',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: '0.5rem',
          boxShadow: '0 2px 6px rgba(16, 185, 129, 0.1)'
        }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <CheckCircle2 size={18} style={{ color: '#059669', flexShrink: 0 }} />
            <span style={{ fontWeight: 500, fontSize: '0.9rem' }}>{successMsg}</span>
          </div>
          <button
            onClick={() => setSuccessMsg(null)}
            style={{ background: 'none', border: 'none', cursor: 'pointer', color: '#065f46', fontSize: '1.2rem', lineHeight: 1 }}
            aria-label="Dismiss"
          >
            &times;
          </button>
        </div>
      )}

      {/* Warning Notification Banner */}
      {warningMsg && (
        <div style={{
          padding: '0.85rem 1rem',
          background: '#fffbeb',
          border: '1px solid #fde68a',
          borderRadius: '8px',
          color: '#92400e',
          marginBottom: '1rem',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: '0.5rem'
        }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <AlertCircle size={18} style={{ color: '#d97706', flexShrink: 0 }} />
            <span style={{ fontWeight: 500, fontSize: '0.9rem' }}>{warningMsg}</span>
          </div>
          <button
            onClick={() => setWarningMsg(null)}
            style={{ background: 'none', border: 'none', cursor: 'pointer', color: '#92400e', fontSize: '1.2rem', lineHeight: 1 }}
            aria-label="Dismiss"
          >
            &times;
          </button>
        </div>
      )}

      {/* A. Opportunity Header */}
      <PageHeader
        style={{
          paddingBottom: '1rem',
          marginBottom: '1.25rem',
          borderBottom: '1px solid #e2e8f0',
          alignItems: 'flex-start',
          gap: '1rem'
        }}
        title={opportunity.name}
        subtitle={
          <span style={{ display: 'inline-flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap', marginTop: '0.2rem' }}>
            <span style={{ fontWeight: 600, color: 'var(--color-text-primary, #0f172a)' }}>
              {opportunity.opportunityId || opportunity.id}
            </span>
            <span style={{ color: 'var(--color-text-muted, #94a3b8)' }}>&bull;</span>
            <span style={{ display: 'inline-flex', alignItems: 'center', gap: '0.3rem' }}>
              <Clock size={13} />
              <span>Created {formatDateTime(opportunity.createdAt)}</span>
            </span>
            <span style={{ color: 'var(--color-text-muted, #94a3b8)' }}>&bull;</span>
            <span
              style={{
                ...stageStyle,
                padding: '2px 8px',
                borderRadius: '4px',
                fontSize: '0.78rem',
                fontWeight: 600,
                display: 'inline-flex',
                alignItems: 'center',
                gap: '4px'
              }}
            >
              Stage: {opportunity.stage || 'Enquiry'}
            </span>
            <span
              className={`status-badge ${opportunity.status === 'Won'
                ? 'success'
                : opportunity.status === 'Lost'
                  ? 'danger'
                  : 'open'
                }`}
            >
              {opportunity.status || 'Open'}
            </span>
            {opportunity.assignedToName && (
              <>
                <span style={{ color: 'var(--color-text-muted, #94a3b8)' }}>&bull;</span>
                <span style={{ display: 'inline-flex', alignItems: 'center', gap: '0.25rem' }}>
                  <User size={13} />
                  <span>{opportunity.assignedToName}</span>
                </span>
              </>
            )}
          </span>
        }
        breadcrumbs={[
          { label: 'CRM', to: '/crm/dashboard' },
          { label: 'Opportunities', to: '/crm/opportunities' },
          { label: opportunity.opportunityId || opportunity.id }
        ]}
        actions={
          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'flex-end',
              gap: '0.5rem',
              flexWrap: 'wrap'
            }}
          >
            {/* Automated Stage Business Transition Actions */}
            {opportunity?.stage === 'PI Issued' && (
              <Button
                variant="success"
                size="sm"
                icon={CheckCircle2}
                onClick={handleConfirmOrder}
                title="Confirm client order and initiate supply execution"
                style={{
                  background: '#16a34a',
                  borderColor: '#16a34a',
                  color: '#ffffff',
                  fontWeight: 600,
                  borderRadius: '8px',
                  boxShadow: '0 1px 2px rgba(22, 163, 74, 0.2)'
                }}
              >
                Confirm Order & Supply
              </Button>
            )}

            {opportunity?.stage === 'Supply' && (
              <Button
                variant="primary"
                size="sm"
                icon={DollarSign}
                onClick={handleTrackPayment}
                title="Commence payment collection and outstanding tracking"
                style={{ fontWeight: 600, borderRadius: '8px' }}
              >
                Track Payment
              </Button>
            )}

            {opportunity?.stage === 'Dormant' && (
              <Button
                variant="primary"
                size="sm"
                icon={RefreshCw}
                onClick={handleReactivate}
                title="Reactivate dormant opportunity"
                style={{ fontWeight: 600, borderRadius: '8px' }}
              >
                Reactivate
              </Button>
            )}

            {/* Edit Overview Action */}
            {canEdit && (
              <Button
                variant="secondary"
                size="sm"
                icon={Edit}
                onClick={() => setIsEditing(!isEditing)}
                style={{
                  background: '#ffffff',
                  borderColor: '#cbd5e1',
                  color: '#0f172a',
                  borderRadius: '8px'
                }}
              >
                {isEditing ? 'Cancel Edit' : 'Edit Overview'}
              </Button>
            )}

            {opportunity?.stage !== 'Dormant' && (
              <Button
                variant="secondary"
                size="sm"
                icon={Clock}
                onClick={handleMarkDormant}
                title="Mark opportunity inactive or put on hold"
                style={{
                  background: '#ffffff',
                  borderColor: '#cbd5e1',
                  color: '#0f172a',
                  borderRadius: '8px'
                }}
              >
                Mark Dormant
              </Button>
            )}

            {/* Back Action */}
            <Button
              variant="secondary"
              size="sm"
              icon={ArrowLeft}
              onClick={() => navigate('/crm/opportunities')}
              style={{
                background: '#ffffff',
                borderColor: '#cbd5e1',
                color: '#0f172a',
                borderRadius: '8px'
              }}
            >
              Opportunities
            </Button>
          </div>
        }
      />

      {/* Dynamics 365-Style Form Tabs */}
      <div
        role="tablist"
        aria-label="Opportunity Sections"
        style={{
          display: 'flex',
          gap: '0.25rem',
          borderBottom: '2px solid var(--border-color)',
          marginTop: '1rem',
          marginBottom: '1rem',
        }}
      >
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'details'}
          onClick={() => setActiveTab('details')}
          style={{
            padding: '0.65rem 1.25rem',
            border: 'none',
            borderBottom: activeTab === 'details' ? '2px solid var(--accent-primary)' : '2px solid transparent',
            marginBottom: '-2px',
            background: 'transparent',
            color: activeTab === 'details' ? 'var(--accent-primary)' : 'var(--text-secondary)',
            fontWeight: activeTab === 'details' ? 700 : 500,
            fontSize: '0.9rem',
            cursor: 'pointer',
            display: 'inline-flex',
            alignItems: 'center',
            gap: '0.45rem',
          }}
        >
          <Briefcase size={16} />
          <span>Opportunity Details</span>
        </button>

        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'items'}
          onClick={() => setActiveTab('items')}
          style={{
            padding: '0.65rem 1.25rem',
            border: 'none',
            borderBottom: activeTab === 'items' ? '2px solid var(--accent-primary)' : '2px solid transparent',
            marginBottom: '-2px',
            background: 'transparent',
            color: activeTab === 'items' ? 'var(--accent-primary)' : 'var(--text-secondary)',
            fontWeight: activeTab === 'items' ? 700 : 500,
            fontSize: '0.9rem',
            cursor: 'pointer',
            display: 'inline-flex',
            alignItems: 'center',
            gap: '0.45rem',
          }}
        >
          <List size={16} />
          <span>
            Items ({opportunityItems.length})
          </span>
        </button>

        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'quotations'}
          onClick={() => {
            setActiveTab('quotations');
            setSearchParams({ tab: 'quotations' }, { replace: true });
          }}
          style={{
            padding: '0.65rem 1.25rem',
            border: 'none',
            borderBottom: activeTab === 'quotations' ? '2px solid var(--accent-primary)' : '2px solid transparent',
            marginBottom: '-2px',
            background: 'transparent',
            color: activeTab === 'quotations' ? 'var(--accent-primary)' : 'var(--text-secondary)',
            fontWeight: activeTab === 'quotations' ? 700 : 500,
            fontSize: '0.9rem',
            cursor: 'pointer',
            display: 'inline-flex',
            alignItems: 'center',
            gap: '0.45rem',
          }}
        >
          <FileCheck size={16} />
          <span>
            Quotations ({opportunityQuotations.length})
          </span>
        </button>
      </div>

      {/* TAB 1: OPPORTUNITY DETAILS */}
      {activeTab === 'details' && (
        <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr', gap: '1.5rem', alignItems: 'start', marginTop: '0.5rem' }}>
          {/* Left Column: Details, Log Interaction */}
          <div style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>

            {/* B. Opportunity Details & Scope Panel */}
            <div className="glass-panel" style={{ padding: '1.5rem' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem' }}>
                <h3 style={{ margin: 0, fontSize: '1.1rem', fontWeight: 600, display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                  <Briefcase size={18} color="var(--accent-primary)" />
                  <span>Opportunity Details & Scope</span>
                </h3>
                {canEdit && !isEditing && (
                  <button
                    type="button"
                    onClick={() => setIsEditing(true)}
                    style={{ background: 'none', border: 'none', color: 'var(--accent-primary)', cursor: 'pointer', fontSize: '0.825rem', fontWeight: 600, display: 'inline-flex', alignItems: 'center', gap: '4px' }}
                  >
                    <Edit size={13} />
                    <span>Edit Details</span>
                  </button>
                )}
              </div>

              {isEditing ? (
                <form onSubmit={handleSaveOverview} style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
                  <div>
                    <label style={{ display: 'block', fontSize: '0.8rem', fontWeight: 600, marginBottom: '4px' }}>Opportunity Title *</label>
                    <input
                      type="text"
                      className="crm-input"
                      value={editFormData.name}
                      onChange={e => setEditFormData({ ...editFormData, name: e.target.value })}
                      required
                    />
                  </div>

                  <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: '1rem' }}>
                    <div>
                      <label style={{ display: 'block', fontSize: '0.8rem', fontWeight: 600, marginBottom: '4px' }}>Business Area *</label>
                      <select
                        className="crm-select"
                        value={editFormData.businessArea}
                        onChange={e => setEditFormData({ ...editFormData, businessArea: e.target.value })}
                        required
                      >
                        {BUSINESS_AREAS.map(a => (
                          <option key={a} value={a}>{a}</option>
                        ))}
                      </select>
                    </div>

                    <div>
                      <label style={{ display: 'block', fontSize: '0.8rem', fontWeight: 600, marginBottom: '4px' }}>Expected Close Date</label>
                      <input
                        type="date"
                        className="crm-input"
                        value={editFormData.expectedCloseDate}
                        onChange={e => setEditFormData({ ...editFormData, expectedCloseDate: e.target.value })}
                      />
                    </div>

                    <div>
                      <label style={{ display: 'block', fontSize: '0.8rem', fontWeight: 600, marginBottom: '4px' }}>Actual Close Date</label>
                      <input
                        type="date"
                        className="crm-input"
                        value={editFormData.actualCloseDate}
                        onChange={e => setEditFormData({ ...editFormData, actualCloseDate: e.target.value })}
                      />
                    </div>
                  </div>

                  <div style={{ display: 'grid', gridTemplateColumns: '1.2fr 1.8fr', gap: '1rem' }}>
                    <div>
                      <label style={{ display: 'block', fontSize: '0.8rem', fontWeight: 600, marginBottom: '4px' }}>Currency (Currency Master)</label>
                      <input
                        type="text"
                        className="crm-input"
                        style={{ marginBottom: '0.4rem' }}
                        placeholder="Search currency code or name..."
                        value={currencySearch}
                        onChange={e => setCurrencySearch(e.target.value)}
                      />
                      <select
                        className="crm-select"
                        value={editFormData.currencyId || editFormData.currency}
                        onChange={e => {
                          const val = e.target.value;
                          const matched = currencies.find(c => c.id === val || c.code === val);
                          if (matched) {
                            setEditFormData({ ...editFormData, currencyId: matched.id, currency: matched.code });
                          } else {
                            setEditFormData({ ...editFormData, currencyId: '', currency: val });
                          }
                        }}
                      >
                        {currencies.length === 0 ? (
                          <option value={editFormData.currency || 'INR'}>{editFormData.currency || 'INR'}</option>
                        ) : (
                          currencies
                            .filter(c => {
                              const q = currencySearch.trim().toLowerCase();
                              if (!q) return true;
                              return (c.code || '').toLowerCase().includes(q) || (c.name || '').toLowerCase().includes(q);
                            })
                            .map(c => (
                              <option key={c.id} value={c.id}>
                                {c.code} — {c.name} ({c.symbol})
                              </option>
                            ))
                        )}
                      </select>
                    </div>

                    <div>
                      <label style={{ display: 'block', fontSize: '0.8rem', fontWeight: 600, marginBottom: '4px' }}>Estimated Deal Value</label>
                      <input
                        type="number"
                        min="0"
                        step="0.01"
                        className="crm-input"
                        placeholder="0.00"
                        value={editFormData.estimatedValue}
                        onChange={e => setEditFormData({ ...editFormData, estimatedValue: e.target.value })}
                      />
                    </div>
                  </div>

                  <div>
                    <label style={{ display: 'block', fontSize: '0.8rem', fontWeight: 600, marginBottom: '4px' }}>
                      Applicable Price List ({opportunity.account?.currency || editFormData.currency || 'INR'})
                    </label>
                    <select
                      className="crm-select"
                      value={editFormData.priceListId}
                      onChange={e => setEditFormData({ ...editFormData, priceListId: e.target.value })}
                    >
                      <option value="">-- None Selected --</option>
                      {availablePriceLists.map(pl => (
                        <option key={pl.id} value={pl.id}>
                          {pl.name} ({pl.currency}{pl.start_date || pl.end_date ? ` • ${pl.start_date || '—'} to ${pl.end_date || '—'}` : ''})
                        </option>
                      ))}
                    </select>
                  </div>

                  <div>
                    <label style={{ display: 'block', fontSize: '0.8rem', fontWeight: 600, marginBottom: '4px' }}>Client Relationship Status (Read-only)</label>
                    <input
                      type="text"
                      className="crm-input"
                      readOnly
                      disabled
                      value={opportunity.clientStatusLabel || (opportunity.clientStatus === 'New' ? 'New – First time enquiry' : (opportunity.clientStatus || 'Not specified'))}
                      style={{ background: '#f8fafc', cursor: 'not-allowed' }}
                    />
                  </div>

                  <div>
                    <label style={{ display: 'block', fontSize: '0.8rem', fontWeight: 600, marginBottom: '4px' }}>Description / Technical Scope</label>
                    <textarea
                      className="crm-input"
                      rows={3}
                      value={editFormData.description}
                      onChange={e => setEditFormData({ ...editFormData, description: e.target.value })}
                    />
                  </div>

                  <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.5rem', marginTop: '0.5rem' }}>
                    <Button type="button" variant="secondary" onClick={handleCancelOverview} disabled={savingOverview}>
                      Cancel
                    </Button>
                    <Button type="submit" variant="primary" disabled={savingOverview}>
                      {savingOverview ? 'Saving...' : 'Save Changes'}
                    </Button>
                  </div>
                </form>
              ) : (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
                  {/* 2-column key metrics */}
                  <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: '1rem' }}>
                    <div style={{ padding: '0.75rem 1rem', background: '#f8fafc', borderRadius: '8px', border: '1px solid #e2e8f0' }}>
                      <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)', textTransform: 'uppercase', fontWeight: 600 }}>
                        Estimated Value
                      </span>
                      <div style={{ fontSize: '1.2rem', fontWeight: 700, color: 'var(--accent-primary)', marginTop: '0.2rem' }}>
                        {opportunity.currency || 'INR'} {Number(opportunity.estimatedValue || 0).toLocaleString()}
                        {opportunity.currencyName ? (
                          <span style={{ fontSize: '0.78rem', fontWeight: 500, color: 'var(--text-muted)', marginLeft: '6px' }}>
                            ({opportunity.currencyName})
                          </span>
                        ) : null}
                      </div>
                    </div>

                    <div style={{ padding: '0.75rem 1rem', background: '#f8fafc', borderRadius: '8px', border: '1px solid #e2e8f0' }}>
                      <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)', textTransform: 'uppercase', fontWeight: 600 }}>
                        Client Relationship
                      </span>
                      <div style={{ fontSize: '1.05rem', fontWeight: 600, color: opportunity.clientStatus === 'New' ? '#15803d' : '#0369a1', marginTop: '0.2rem' }}>
                        {opportunity.clientStatusLabel || (opportunity.clientStatus === 'New' ? 'New – First time enquiry' : (opportunity.clientStatus || '—'))}
                      </div>
                    </div>

                    <div style={{ padding: '0.75rem 1rem', background: '#f8fafc', borderRadius: '8px', border: '1px solid #e2e8f0' }}>
                      <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)', textTransform: 'uppercase', fontWeight: 600 }}>
                        Expected Close Date
                      </span>
                      <div style={{ fontSize: '1.05rem', fontWeight: 600, color: 'var(--text-primary)', marginTop: '0.2rem' }}>
                        {formatDateOnly(opportunity.expectedCloseDate)}
                      </div>
                    </div>

                    <div style={{ padding: '0.75rem 1rem', background: '#f8fafc', borderRadius: '8px', border: '1px solid #e2e8f0' }}>
                      <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)', textTransform: 'uppercase', fontWeight: 600 }}>
                        Actual Close Date
                      </span>
                      <div style={{ fontSize: '1.05rem', fontWeight: 600, color: 'var(--text-primary)', marginTop: '0.2rem' }}>
                        {formatDateOnly(opportunity.actualCloseDate)}
                      </div>
                    </div>

                    <div style={{ padding: '0.75rem 1rem', background: '#f8fafc', borderRadius: '8px', border: '1px solid #e2e8f0' }}>
                      <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)', textTransform: 'uppercase', fontWeight: 600 }}>
                        Price List
                      </span>
                      <div style={{ fontSize: '1.05rem', fontWeight: 600, color: 'var(--text-primary)', marginTop: '0.2rem' }}>
                        {opportunity.priceListName || <span style={{ color: 'var(--text-muted)', fontWeight: 400, fontSize: '0.9rem' }}>Not selected</span>}
                      </div>
                    </div>
                  </div>

                  {/* Attributes Grid */}
                  <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))', gap: '1rem', paddingTop: '0.75rem', borderTop: '1px solid #f1f5f9' }}>
                    <div>
                      <label style={{ fontSize: '0.75rem', fontWeight: 600, color: 'var(--text-muted)', textTransform: 'uppercase' }}>
                        Business Area
                      </label>
                      <div style={{ marginTop: '0.25rem' }}>
                        <span style={{
                          padding: '3px 8px',
                          borderRadius: '4px',
                          fontSize: '0.825rem',
                          fontWeight: 600,
                          background: opportunity.businessArea === 'Biogas' ? '#fef3c7' : '#e0f2fe',
                          color: opportunity.businessArea === 'Biogas' ? '#b45309' : '#0369a1'
                        }}>
                          {opportunity.businessArea || 'Biogas'}
                        </span>
                      </div>
                    </div>

                    <div>
                      <label style={{ fontSize: '0.75rem', fontWeight: 600, color: 'var(--text-muted)', textTransform: 'uppercase' }}>
                        Requirement Types
                      </label>
                      <div style={{ marginTop: '0.25rem', display: 'flex', flexWrap: 'wrap', gap: '5px' }}>
                        {(opportunity.requirementTypes && opportunity.requirementTypes.length > 0 ? opportunity.requirementTypes : ['Consulting']).map((type, idx) => (
                          <span
                            key={idx}
                            style={{
                              padding: '2px 7px',
                              borderRadius: '4px',
                              fontSize: '0.78rem',
                              fontWeight: 600,
                              background: '#f1f5f9',
                              color: '#334155',
                              border: '1px solid #cbd5e1'
                            }}
                          >
                            {type}
                          </span>
                        ))}
                      </div>
                    </div>

                    <div>
                      <label style={{ fontSize: '0.75rem', fontWeight: 600, color: 'var(--text-muted)', textTransform: 'uppercase' }}>
                        Opportunity Source
                      </label>
                      <div style={{ fontSize: '0.875rem', fontWeight: 500, color: 'var(--text-primary)', marginTop: '0.25rem' }}>
                        {opportunity.originatingLead?.leadSource || opportunity.opportunitySource || 'Qualified Lead'}
                      </div>
                    </div>

                    <div>
                      <label style={{ fontSize: '0.75rem', fontWeight: 600, color: 'var(--text-muted)', textTransform: 'uppercase' }}>
                        Owner / Assigned To
                      </label>
                      <div style={{ fontSize: '0.875rem', fontWeight: 600, color: 'var(--text-primary)', marginTop: '0.25rem' }}>
                        {opportunity.assignedToName || 'Unassigned'}
                      </div>
                    </div>
                  </div>

                  {/* Scope & Description */}
                  <div>
                    <label style={{ fontSize: '0.75rem', fontWeight: 600, color: 'var(--text-muted)', textTransform: 'uppercase' }}>
                      Scope of Work & Technical Description
                    </label>
                    <div style={{
                      marginTop: '0.35rem',
                      padding: '0.85rem 1rem',
                      background: '#f8fafc',
                      borderRadius: '8px',
                      border: '1px solid #e2e8f0',
                      fontSize: '0.875rem',
                      color: opportunity.description || opportunity.requirementSummary ? '#1e293b' : 'var(--text-muted)',
                      lineHeight: 1.6,
                      whiteSpace: 'pre-wrap'
                    }}>
                      {opportunity.description || opportunity.requirementSummary || 'No detailed scope of work recorded for this opportunity.'}
                    </div>
                  </div>

                  {/* Closed Reason (if Won or Lost) */}
                  {(opportunity.status === 'Won' || opportunity.status === 'Lost') && (
                    <div style={{
                      padding: '0.85rem 1rem',
                      borderRadius: '8px',
                      background: opportunity.status === 'Won' ? '#f0fdf4' : '#fef2f2',
                      border: `1px solid ${opportunity.status === 'Won' ? '#bbf7d0' : '#fecaca'}`,
                      color: opportunity.status === 'Won' ? '#166534' : '#991b1b',
                      fontSize: '0.85rem'
                    }}>
                      <strong>{opportunity.status === 'Won' ? 'Won Reason:' : 'Loss Reason:'}</strong>{' '}
                      <span>{opportunity.wonReason || opportunity.lossReason || 'No specific reason documented.'}</span>
                    </div>
                  )}

                  {/* Metadata Timestamps */}
                  <div style={{ display: 'flex', gap: '1.5rem', fontSize: '0.75rem', color: 'var(--text-muted)', paddingTop: '0.5rem', borderTop: '1px solid #f1f5f9' }}>
                    <span>Created: {formatDateTime(opportunity.createdAt)}</span>
                    <span>Updated: {formatDateTime(opportunity.updatedAt)}</span>
                  </div>
                </div>
              )}
            </div>

            {/* E. Log Interaction & Interaction History Panel */}
            <div className="glass-panel" style={{ padding: '1.5rem' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem', flexWrap: 'wrap', gap: '0.5rem' }}>
                <div>
                  <h3 style={{ margin: 0, fontSize: '1.1rem', fontWeight: 600, display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                    <Clock size={18} color="var(--accent-primary)" />
                    <span>Interaction History & Touchpoints</span>
                  </h3>
                  <span style={{ fontSize: '0.78rem', color: 'var(--text-muted)' }}>
                    Chronological record of client calls, meetings, technical discussions, and proposals.
                  </span>
                </div>

                <div style={{ display: 'flex', gap: '0.5rem' }}>
                  <Button
                    variant="primary"
                    size="sm"
                    icon={Plus}
                    onClick={() => setIsCommModalOpen(true)}
                  >
                    Log Interaction
                  </Button>
                </div>
              </div>

              {/* Channel Filters */}
              <div style={{ display: 'flex', gap: '0.4rem', marginBottom: '1rem', flexWrap: 'wrap' }}>
                {['ALL', 'PHONE', 'EMAIL', 'MEETING', 'SITE_VISIT', 'WHATSAPP', 'NOTE'].map(ch => (
                  <button
                    key={ch}
                    type="button"
                    onClick={() => setCommChannelFilter(ch)}
                    style={{
                      padding: '3px 8px',
                      borderRadius: '4px',
                      fontSize: '0.75rem',
                      border: '1px solid',
                      borderColor: commChannelFilter === ch ? 'var(--accent-primary)' : '#e2e8f0',
                      background: commChannelFilter === ch ? '#eff6ff' : '#ffffff',
                      color: commChannelFilter === ch ? 'var(--accent-primary)' : 'var(--text-secondary)',
                      fontWeight: commChannelFilter === ch ? 700 : 500,
                      cursor: 'pointer'
                    }}
                  >
                    {ch === 'ALL' ? 'All Channels' : ch.replace('_', ' ')}
                  </button>
                ))}
              </div>

              {/* Communications Timeline */}
              {loadingComms ? (
                <div style={{ padding: '2rem', textAlign: 'center', color: 'var(--text-muted)' }}>
                  Loading interaction records...
                </div>
              ) : filteredCommunications.length === 0 ? (
                <div style={{ padding: '2rem', textAlign: 'center', background: '#f8fafc', border: '1px dashed #e2e8f0', borderRadius: '8px' }}>
                  <MessageSquare size={28} color="#94a3b8" style={{ margin: '0 auto 0.5rem', display: 'block' }} />
                  <div style={{ fontSize: '0.85rem', fontWeight: 600, color: 'var(--text-secondary)' }}>No Interactions Logged</div>
                  <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)', marginTop: '2px' }}>
                    Click &quot;Log Interaction&quot; to record calls, emails, or on-site visits with this client.
                  </div>
                </div>
              ) : (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
                  {filteredCommunications.map((comm) => (
                    <div
                      key={comm.id}
                      style={{
                        padding: '0.85rem 1rem',
                        background: comm.isLeadHistory ? '#fbfcfe' : '#ffffff',
                        border: `1px solid ${comm.isLeadHistory ? '#e2e8f0' : '#cbd5e1'}`,
                        borderLeft: `4px solid ${comm.isLeadHistory ? '#94a3b8' : 'var(--accent-primary)'}`,
                        borderRadius: '6px'
                      }}
                    >
                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: '0.35rem' }}>
                        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                          <span style={{
                            padding: '2px 6px',
                            borderRadius: '4px',
                            fontSize: '0.7rem',
                            fontWeight: 700,
                            background: '#f1f5f9',
                            color: '#334155'
                          }}>
                            {comm.communicationChannel || 'NOTE'}
                          </span>
                          {comm.isLeadHistory && (
                            <span style={{
                              padding: '1px 5px',
                              borderRadius: '3px',
                              fontSize: '0.68rem',
                              fontWeight: 600,
                              background: '#fef3c7',
                              color: '#b45309'
                            }}>
                              Lead History
                            </span>
                          )}
                          <span style={{ fontWeight: 600, fontSize: '0.9rem', color: 'var(--text-primary)' }}>
                            {comm.subject || `${comm.communicationChannel} Interaction`}
                          </span>
                        </div>
                        <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                          {formatDateTime(comm.communicationDate || comm.createdAt)}
                        </span>
                      </div>

                      <div style={{ fontSize: '0.85rem', color: '#334155', lineHeight: 1.5, whiteSpace: 'pre-wrap' }}>
                        {comm.summary || comm.notes || 'No description provided.'}
                      </div>

                      {(comm.outcome || comm.nextFollowUpDate) && (
                        <div style={{ display: 'flex', gap: '1rem', marginTop: '0.5rem', paddingTop: '0.4rem', borderTop: '1px dashed #f1f5f9', fontSize: '0.75rem' }}>
                          {comm.outcome && (
                            <span style={{ color: '#0369a1', fontWeight: 600 }}>
                              Outcome: {comm.outcome}
                            </span>
                          )}
                          {comm.nextFollowUpDate && (
                            <span style={{ color: '#b45309', fontWeight: 500 }}>
                              Next Follow-up: {formatDateOnly(comm.nextFollowUpDate)}
                            </span>
                          )}
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>

          {/* Right Column: Account, Contacts, Stage History */}
          <div style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>

            {/* Account Information Card (Retrieved from Account relationship) */}
            <div className="glass-panel" style={{ padding: '1.25rem' }}>
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '0.85rem' }}>
                <h4 style={{
                  margin: 0,
                  fontSize: '0.95rem',
                  fontWeight: 600,
                  display: 'flex',
                  alignItems: 'center',
                  gap: '0.5rem',
                  color: 'var(--text-primary)'
                }}>
                  <Building size={16} color="var(--accent-primary)" />
                  <span>Account Information</span>
                </h4>
                {opportunity.account?.name && (
                  <Link
                    to={`/crm/accounts?search=${encodeURIComponent(opportunity.account.name)}`}
                    style={{ fontSize: '0.75rem', color: 'var(--accent-primary)', display: 'inline-flex', alignItems: 'center', gap: '2px', textDecoration: 'none', fontWeight: 600 }}
                  >
                    <span>Open</span>
                    <ExternalLink size={10} />
                  </Link>
                )}
              </div>

              {opportunity.account ? (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.65rem' }}>
                  <div>
                    <Link
                      to={`/crm/accounts?search=${encodeURIComponent(opportunity.account.name)}`}
                      style={{ fontSize: '1.1rem', fontWeight: 700, color: '#0f172a', lineHeight: 1.3, textDecoration: 'none' }}
                      onMouseEnter={(e) => { e.currentTarget.style.color = 'var(--accent-primary)'; }}
                      onMouseLeave={(e) => { e.currentTarget.style.color = '#0f172a'; }}
                    >
                      {opportunity.account.name}
                    </Link>
                    {opportunity.account.accountId && (
                      <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)', marginTop: '0.2rem' }}>
                        Account ID: <span style={{ fontWeight: 600, color: '#334155' }}>{opportunity.account.accountId}</span>
                      </div>
                    )}
                  </div>

                  <div style={{
                    display: 'flex',
                    flexDirection: 'column',
                    gap: '0.55rem',
                    borderTop: '1px solid #f1f5f9',
                    paddingTop: '0.75rem',
                    marginTop: '0.25rem'
                  }}>
                    {opportunity.account.siteName && (
                      <div style={{ display: 'grid', gridTemplateColumns: '72px 1fr', gap: '0.5rem', alignItems: 'baseline', fontSize: '0.85rem' }}>
                        <span style={{ color: 'var(--text-muted)', display: 'inline-flex', alignItems: 'center', gap: '0.35rem', fontWeight: 500 }}>
                          <Building size={13} color="var(--text-muted)" style={{ flexShrink: 0 }} />
                          Site Name:
                        </span>
                        <span style={{ color: '#0369a1', fontWeight: 600, wordBreak: 'break-word' }}>
                          {opportunity.account.siteName}
                        </span>
                      </div>
                    )}

                    {opportunity.account.industry && (
                      <div style={{ display: 'grid', gridTemplateColumns: '72px 1fr', gap: '0.5rem', alignItems: 'baseline', fontSize: '0.85rem' }}>
                        <span style={{ color: 'var(--text-muted)', display: 'inline-flex', alignItems: 'center', gap: '0.35rem', fontWeight: 500 }}>
                          <Briefcase size={13} color="var(--text-muted)" style={{ flexShrink: 0 }} />
                          Industry:
                        </span>
                        <span style={{ color: '#1e293b', fontWeight: 500, wordBreak: 'break-word' }}>
                          {opportunity.account.industry}
                        </span>
                      </div>
                    )}

                    <div style={{ display: 'grid', gridTemplateColumns: '72px 1fr', gap: '0.5rem', alignItems: 'baseline', fontSize: '0.85rem' }}>
                      <span style={{ color: 'var(--text-muted)', display: 'inline-flex', alignItems: 'center', gap: '0.35rem', fontWeight: 500 }}>
                        <Globe size={13} color="var(--text-muted)" style={{ flexShrink: 0 }} />
                        Website:
                      </span>
                      <div style={{ minWidth: 0, wordBreak: 'break-word', overflowWrap: 'anywhere' }}>
                        {opportunity.account.website ? (
                          <a
                            href={opportunity.account.website.startsWith('http') ? opportunity.account.website : `https://${opportunity.account.website}`}
                            target="_blank"
                            rel="noopener noreferrer"
                            style={{ color: 'var(--accent-primary)', textDecoration: 'none', fontWeight: 500, display: 'inline-flex', alignItems: 'center', gap: '0.25rem' }}
                            onMouseEnter={(e) => { e.currentTarget.style.textDecoration = 'underline'; }}
                            onMouseLeave={(e) => { e.currentTarget.style.textDecoration = 'none'; }}
                          >
                            <span>{opportunity.account.website.replace(/^https?:\/\//i, '').replace(/\/$/, '')}</span>
                            <ExternalLink size={11} style={{ opacity: 0.7 }} />
                          </a>
                        ) : (
                          <span style={{ color: 'var(--text-muted)', fontStyle: 'italic' }}>Not provided</span>
                        )}
                      </div>
                    </div>

                    <div style={{ display: 'grid', gridTemplateColumns: '72px 1fr', gap: '0.5rem', alignItems: 'baseline', fontSize: '0.85rem' }}>
                      <span style={{ color: 'var(--text-muted)', display: 'inline-flex', alignItems: 'center', gap: '0.35rem', fontWeight: 500 }}>
                        <Phone size={13} color="var(--text-muted)" style={{ flexShrink: 0 }} />
                        Phone:
                      </span>
                      <div style={{ minWidth: 0, wordBreak: 'break-word', overflowWrap: 'anywhere' }}>
                        {opportunity.account.phone ? (
                          <a
                            href={`tel:${opportunity.account.phone}`}
                            style={{ color: 'var(--accent-primary)', textDecoration: 'none', fontWeight: 500 }}
                            onMouseEnter={(e) => { e.currentTarget.style.textDecoration = 'underline'; }}
                            onMouseLeave={(e) => { e.currentTarget.style.textDecoration = 'none'; }}
                          >
                            {opportunity.account.phone}
                          </a>
                        ) : (
                          <span style={{ color: 'var(--text-muted)', fontStyle: 'italic' }}>Not provided</span>
                        )}
                      </div>
                    </div>

                    <div style={{ display: 'grid', gridTemplateColumns: '72px 1fr', gap: '0.5rem', alignItems: 'baseline', fontSize: '0.85rem' }}>
                      <span style={{ color: 'var(--text-muted)', display: 'inline-flex', alignItems: 'center', gap: '0.35rem', fontWeight: 500 }}>
                        <Mail size={13} color="var(--text-muted)" style={{ flexShrink: 0 }} />
                        Email:
                      </span>
                      <div style={{ minWidth: 0, wordBreak: 'break-word', overflowWrap: 'anywhere' }}>
                        {opportunity.account.email ? (
                          <a
                            href={`mailto:${opportunity.account.email}`}
                            style={{ color: 'var(--accent-primary)', textDecoration: 'none', fontWeight: 500 }}
                            onMouseEnter={(e) => { e.currentTarget.style.textDecoration = 'underline'; }}
                            onMouseLeave={(e) => { e.currentTarget.style.textDecoration = 'none'; }}
                          >
                            {opportunity.account.email}
                          </a>
                        ) : (
                          <span style={{ color: 'var(--text-muted)', fontStyle: 'italic' }}>Not provided</span>
                        )}
                      </div>
                    </div>

                    {(opportunity.account.address || opportunity.account.city || opportunity.account.state || opportunity.account.country) && (
                      <div style={{ display: 'grid', gridTemplateColumns: '72px 1fr', gap: '0.5rem', alignItems: 'baseline', fontSize: '0.85rem' }}>
                        <span style={{ color: 'var(--text-muted)', display: 'inline-flex', alignItems: 'center', gap: '0.35rem', fontWeight: 500 }}>
                          <MapPin size={13} color="var(--text-muted)" style={{ flexShrink: 0 }} />
                          Address:
                        </span>
                        <span style={{ color: '#1e293b', fontWeight: 500, wordBreak: 'break-word', overflowWrap: 'anywhere' }}>
                          {[opportunity.account.address, opportunity.account.city, opportunity.account.state, opportunity.account.country].filter(Boolean).join(', ')}
                        </span>
                      </div>
                    )}
                  </div>
                </div>
              ) : (
                <div style={{ color: 'var(--text-muted)', fontSize: '0.85rem', fontStyle: 'italic' }}>
                  No parent company account linked to this opportunity.
                </div>
              )}
            </div>

            {/* D. Contacts Panel (Retrieved from Contact relationship, with Editable Primary + Optional Additional Contacts) */}
            <div className="glass-panel" style={{ padding: '1.25rem' }}>
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '0.85rem' }}>
                <h4 style={{
                  margin: 0,
                  fontSize: '0.95rem',
                  fontWeight: 600,
                  display: 'flex',
                  alignItems: 'center',
                  gap: '0.5rem',
                  color: 'var(--text-primary)'
                }}>
                  <User size={16} color="var(--accent-primary)" />
                  <span>Contact Information</span>
                </h4>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                  {canEdit && !isEditingContacts && (
                    <button
                      type="button"
                      onClick={() => {
                        setSelectedPrimaryContactId(opportunity.contactId || '');
                        setSelectedAdditionalContactIds(opportunity.additionalContactIds || []);
                        setContactSearch('');
                        setPendingAdditionalContactId('');
                        setIsEditingContacts(true);
                      }}
                      style={{ background: 'none', border: 'none', color: 'var(--accent-primary)', cursor: 'pointer', fontSize: '0.8rem', fontWeight: 600, display: 'inline-flex', alignItems: 'center', gap: '4px' }}
                    >
                      <Edit size={12} />
                      <span>Edit Contacts</span>
                    </button>
                  )}
                </div>
              </div>

              {isEditingContacts ? (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.85rem' }}>
                  <div>
                    <label style={{ display: 'block', fontSize: '0.78rem', fontWeight: 600, marginBottom: '4px' }}>
                      Search Contacts
                    </label>
                    <input
                      type="text"
                      className="crm-input"
                      placeholder="Filter contacts by name or email..."
                      value={contactSearch}
                      onChange={(e) => setContactSearch(e.target.value)}
                    />
                  </div>

                  <div>
                    <label style={{ display: 'block', fontSize: '0.78rem', fontWeight: 600, marginBottom: '4px' }}>
                      Primary Contact
                    </label>
                    <select
                      className="crm-select"
                      value={selectedPrimaryContactId}
                      onChange={(e) => {
                        const nextPrimary = e.target.value;
                        setSelectedPrimaryContactId(nextPrimary);
                        setSelectedAdditionalContactIds((prev) => prev.filter((cid) => cid !== nextPrimary));
                      }}
                    >
                      <option value="">-- None Selected --</option>
                      {allContacts
                        .filter((c) => {
                          const q = contactSearch.trim().toLowerCase();
                          if (!q) return true;
                          return (c.name || '').toLowerCase().includes(q) || (c.email || '').toLowerCase().includes(q);
                        })
                        .map((c) => (
                          <option key={c.id} value={c.id}>
                            {c.name} {c.email ? `(${c.email})` : ''}
                          </option>
                        ))}
                    </select>
                  </div>

                  <div>
                    <label style={{ display: 'block', fontSize: '0.78rem', fontWeight: 600, marginBottom: '4px' }}>
                      Additional Contacts (Optional)
                    </label>
                    <div style={{ display: 'flex', gap: '0.4rem', marginBottom: '0.5rem' }}>
                      <select
                        className="crm-select"
                        value={pendingAdditionalContactId}
                        onChange={(e) => setPendingAdditionalContactId(e.target.value)}
                      >
                        <option value="">-- Select Additional Contact --</option>
                        {allContacts
                          .filter((c) => {
                            if (c.id === selectedPrimaryContactId) return false;
                            if (selectedAdditionalContactIds.includes(c.id)) return false;
                            const q = contactSearch.trim().toLowerCase();
                            if (!q) return true;
                            return (c.name || '').toLowerCase().includes(q) || (c.email || '').toLowerCase().includes(q);
                          })
                          .map((c) => (
                            <option key={c.id} value={c.id}>
                              {c.name} {c.email ? `(${c.email})` : ''}
                            </option>
                          ))}
                      </select>
                      <Button
                        type="button"
                        variant="secondary"
                        size="sm"
                        icon={Plus}
                        disabled={!pendingAdditionalContactId}
                        onClick={() => {
                          if (!pendingAdditionalContactId) return;
                          if (pendingAdditionalContactId === selectedPrimaryContactId) return;
                          setSelectedAdditionalContactIds((prev) =>
                            prev.includes(pendingAdditionalContactId) ? prev : [...prev, pendingAdditionalContactId]
                          );
                          setPendingAdditionalContactId('');
                        }}
                      >
                        Add
                      </Button>
                    </div>

                    {selectedAdditionalContactIds.length > 0 && (
                      <div style={{ display: 'flex', flexDirection: 'column', gap: '0.35rem' }}>
                        {selectedAdditionalContactIds.map((cid) => {
                          const cObj = allContacts.find((c) => c.id === cid) || (opportunity.additionalContacts || []).find((c) => c.id === cid);
                          return (
                            <div
                              key={cid}
                              style={{
                                display: 'flex',
                                justifyContent: 'space-between',
                                alignItems: 'center',
                                padding: '0.4rem 0.65rem',
                                background: '#f8fafc',
                                border: '1px solid var(--border-color)',
                                borderRadius: '6px',
                                fontSize: '0.8rem'
                              }}
                            >
                              <span>{cObj?.name || cid}</span>
                              <button
                                type="button"
                                onClick={() => setSelectedAdditionalContactIds((prev) => prev.filter((idVal) => idVal !== cid))}
                                style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'var(--danger-text)', fontWeight: 700 }}
                                title="Remove additional contact"
                              >
                                ✕
                              </button>
                            </div>
                          );
                        })}
                      </div>
                    )}
                  </div>

                  <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.5rem', marginTop: '0.25rem' }}>
                    <Button
                      type="button"
                      variant="secondary"
                      size="sm"
                      onClick={() => setIsEditingContacts(false)}
                      disabled={savingContacts}
                    >
                      Cancel
                    </Button>
                    <Button
                      type="button"
                      variant="primary"
                      size="sm"
                      onClick={handleSaveContacts}
                      disabled={savingContacts}
                    >
                      {savingContacts ? 'Saving...' : 'Save Contacts'}
                    </Button>
                  </div>
                </div>
              ) : (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.9rem' }}>
                  {/* Primary Contact (Retrieved from Contact relationship) */}
                  <div>
                    {opportunity.contact ? (
                      <div style={{ display: 'flex', flexDirection: 'column', gap: '0.65rem' }}>
                        <div>
                          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '0.4rem', flexWrap: 'wrap' }}>
                            <Link
                              to={`/crm/contacts?search=${encodeURIComponent(opportunity.contact.name)}`}
                              style={{ fontSize: '1.1rem', fontWeight: 700, color: '#0f172a', lineHeight: 1.3, textDecoration: 'none' }}
                              onMouseEnter={(e) => { e.currentTarget.style.color = 'var(--accent-primary)'; }}
                              onMouseLeave={(e) => { e.currentTarget.style.color = '#0f172a'; }}
                            >
                              {opportunity.contact.name}
                            </Link>
                            <Link
                              to={`/crm/contacts?search=${encodeURIComponent(opportunity.contact.name)}`}
                              style={{ fontSize: '0.75rem', color: 'var(--accent-primary)', display: 'inline-flex', alignItems: 'center', gap: '2px', textDecoration: 'none', fontWeight: 600 }}
                            >
                              <span>Open</span>
                              <ExternalLink size={10} />
                            </Link>
                          </div>
                          {opportunity.contact.designation && (
                            <div style={{ fontSize: '0.85rem', color: 'var(--text-secondary)', fontWeight: 500, marginTop: '0.15rem' }}>
                              {opportunity.contact.designation}
                            </div>
                          )}
                          {opportunity.contact.contactId && (
                            <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)', marginTop: '0.2rem' }}>
                              Contact ID: <span style={{ fontWeight: 600, color: '#334155' }}>{opportunity.contact.contactId}</span>
                            </div>
                          )}
                        </div>

                        <div style={{
                          display: 'flex',
                          flexDirection: 'column',
                          gap: '0.55rem',
                          borderTop: '1px solid #f1f5f9',
                          paddingTop: '0.75rem',
                          marginTop: '0.25rem'
                        }}>
                          <div style={{ display: 'grid', gridTemplateColumns: '72px 1fr', gap: '0.5rem', alignItems: 'baseline', fontSize: '0.85rem' }}>
                            <span style={{ color: 'var(--text-muted)', display: 'inline-flex', alignItems: 'center', gap: '0.35rem', fontWeight: 500 }}>
                              <Phone size={13} color="var(--text-muted)" style={{ flexShrink: 0 }} />
                              Mobile:
                            </span>
                            <div style={{ minWidth: 0, wordBreak: 'break-word', overflowWrap: 'anywhere' }}>
                              {(opportunity.contact.mobileNumber || opportunity.contact.phone) ? (
                                <a
                                  href={`tel:${opportunity.contact.mobileNumber || opportunity.contact.phone}`}
                                  style={{ color: 'var(--accent-primary)', textDecoration: 'none', fontWeight: 500 }}
                                  onMouseEnter={(e) => { e.currentTarget.style.textDecoration = 'underline'; }}
                                  onMouseLeave={(e) => { e.currentTarget.style.textDecoration = 'none'; }}
                                >
                                  {opportunity.contact.mobileNumber || opportunity.contact.phone}
                                </a>
                              ) : (
                                <span style={{ color: 'var(--text-muted)', fontStyle: 'italic' }}>Not provided</span>
                              )}
                            </div>
                          </div>

                          <div style={{ display: 'grid', gridTemplateColumns: '72px 1fr', gap: '0.5rem', alignItems: 'baseline', fontSize: '0.85rem' }}>
                            <span style={{ color: 'var(--text-muted)', display: 'inline-flex', alignItems: 'center', gap: '0.35rem', fontWeight: 500 }}>
                              <Mail size={13} color="var(--text-muted)" style={{ flexShrink: 0 }} />
                              Email:
                            </span>
                            <div style={{ minWidth: 0, wordBreak: 'break-word', overflowWrap: 'anywhere' }}>
                              {opportunity.contact.email ? (
                                <a
                                  href={`mailto:${opportunity.contact.email}`}
                                  style={{ color: 'var(--accent-primary)', textDecoration: 'none', fontWeight: 500 }}
                                  onMouseEnter={(e) => { e.currentTarget.style.textDecoration = 'underline'; }}
                                  onMouseLeave={(e) => { e.currentTarget.style.textDecoration = 'none'; }}
                                >
                                  {opportunity.contact.email}
                                </a>
                              ) : (
                                <span style={{ color: 'var(--text-muted)', fontStyle: 'italic' }}>Not provided</span>
                              )}
                            </div>
                          </div>
                        </div>
                      </div>
                    ) : (
                      <div style={{ color: 'var(--text-muted)', fontSize: '0.85rem', fontStyle: 'italic' }}>
                        No primary Contact record linked to this opportunity.
                      </div>
                    )}
                  </div>

                  {/* Additional Contacts */}
                  <div style={{ borderTop: '1px solid #f1f5f9', paddingTop: '0.75rem' }}>
                    <div style={{ fontSize: '0.72rem', fontWeight: 700, textTransform: 'uppercase', color: 'var(--text-muted)', marginBottom: '0.35rem' }}>
                      Additional Contacts ({(opportunity.additionalContacts || []).length})
                    </div>
                    {(opportunity.additionalContacts || []).length === 0 ? (
                      <div style={{ fontSize: '0.8rem', color: 'var(--text-muted)', fontStyle: 'italic' }}>
                        No additional contacts associated.
                      </div>
                    ) : (
                      <div style={{ display: 'flex', flexDirection: 'column', gap: '0.45rem' }}>
                        {(opportunity.additionalContacts || []).map((ac) => (
                          <div key={ac.id} style={{ padding: '0.45rem 0.65rem', background: '#f8fafc', borderRadius: '6px', border: '1px solid #e2e8f0', fontSize: '0.82rem' }}>
                            <div style={{ fontWeight: 600, color: '#0f172a' }}>{ac.name}</div>
                            {ac.designation && <div style={{ fontSize: '0.75rem', color: 'var(--text-secondary)' }}>{ac.designation}</div>}
                            {(ac.email || ac.mobileNumber) && (
                              <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)', marginTop: '2px' }}>
                                {[ac.email, ac.mobileNumber].filter(Boolean).join(' • ')}
                              </div>
                            )}
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                </div>
              )}
            </div>

            {/* H. Automated Stage History Audit Trail */}
            <div className="glass-panel" style={{ padding: '1.25rem' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.85rem' }}>
                <h4 style={{
                  margin: 0,
                  fontSize: '0.95rem',
                  fontWeight: 600,
                  display: 'flex',
                  alignItems: 'center',
                  gap: '0.5rem',
                  color: 'var(--text-primary)'
                }}>
                  <Clock size={16} color="var(--accent-primary)" />
                  <span>Stage History ({stageHistory.length})</span>
                </h4>
                <button
                  onClick={fetchStageHistory}
                  style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'var(--text-muted)' }}
                  title="Refresh stage history"
                >
                  <RefreshCw size={13} className={loadingHistory ? 'spin' : ''} />
                </button>
              </div>

              {loadingHistory ? (
                <div style={{ fontSize: '0.8rem', color: 'var(--text-muted)', textAlign: 'center', padding: '0.75rem' }}>
                  Loading stage history...
                </div>
              ) : stageHistory.length === 0 ? (
                <div style={{ fontSize: '0.8rem', color: 'var(--text-muted)', textAlign: 'center', padding: '0.75rem' }}>
                  No stage transitions recorded yet.
                </div>
              ) : (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.6rem' }}>
                  {stageHistory.map((item) => (
                    <div
                      key={item.id}
                      style={{
                        padding: '0.65rem 0.75rem',
                        background: '#f8fafc',
                        border: '1px solid var(--border-color)',
                        borderRadius: '6px',
                        fontSize: '0.8rem'
                      }}
                    >
                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.3rem' }}>
                        <div style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', fontWeight: 600 }}>
                          <span style={{ color: 'var(--text-muted)' }}>{item.previousStage || 'Start'}</span>
                          <span>&rarr;</span>
                          <span style={{ color: 'var(--accent-primary)' }}>{item.newStage}</span>
                        </div>
                        <span style={{ fontSize: '0.7rem', color: 'var(--text-muted)' }}>
                          {item.createdAt ? formatDateTime(item.createdAt) : ''}
                        </span>
                      </div>
                      <div style={{ fontSize: '0.725rem', color: 'var(--text-secondary)' }}>
                        <strong>Event:</strong> {item.triggeringEvent}
                        {item.triggeringUserName && <span> &bull; {item.triggeringUserName}</span>}
                      </div>
                      {item.remarks && (
                        <div style={{ fontSize: '0.725rem', color: 'var(--text-muted)', marginTop: '0.2rem', fontStyle: 'italic' }}>
                          &ldquo;{item.remarks}&rdquo;
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* TAB 2: ITEMS */}
      {activeTab === 'items' && (
        <div className="glass-panel" style={{ padding: '1.5rem', marginTop: '0.5rem' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem', flexWrap: 'wrap', gap: '0.75rem' }}>
            <div>
              <h3 style={{ margin: 0, fontSize: '1.1rem', fontWeight: 600, display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                <List size={18} color="var(--accent-primary)" />
                <span>Opportunity Items</span>
              </h3>
              <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
                Services associated directly with this Opportunity.
              </span>
            </div>
            <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
              <Button variant="secondary" size="sm" onClick={fetchOpportunityItems} disabled={loadingItems} icon={RefreshCw}>
                Refresh
              </Button>
              {canEdit && (
                <Button variant="primary" size="sm" onClick={handleOpenAddItemModal} icon={Plus}>
                  Add Item
                </Button>
              )}
            </div>
          </div>

          {itemsError && (
            <div style={{
              padding: '0.75rem 1rem',
              background: 'var(--danger-bg)',
              border: '1px solid var(--danger-border)',
              borderRadius: '6px',
              color: 'var(--danger-text)',
              marginBottom: '1rem',
              display: 'flex',
              alignItems: 'center',
              gap: '0.5rem',
              fontSize: '0.85rem'
            }}>
              <AlertCircle size={16} />
              <span>{itemsError}</span>
            </div>
          )}

          {loadingItems ? (
            <div style={{ padding: '2rem', textAlign: 'center', color: 'var(--text-muted)' }}>
              Loading opportunity items...
            </div>
          ) : opportunityItems.length === 0 ? (
            <div style={{
              padding: '2.5rem 1rem',
              textAlign: 'center',
              background: '#f8fafc',
              border: '1px dashed var(--border-color)',
              borderRadius: '8px',
            }}>
              <List size={32} color="#94a3b8" style={{ margin: '0 auto 0.5rem', display: 'block' }} />
              <h4 style={{ margin: '0 0 0.5rem', fontSize: '0.95rem', fontWeight: 600 }}>
                No items added to this Opportunity yet.
              </h4>
              {canEdit && (
                <Button variant="primary" size="sm" onClick={handleOpenAddItemModal} icon={Plus}>
                  Add Item
                </Button>
              )}
            </div>
          ) : (
            <div className="crm-table-container">
              <table className="crm-table">
                <thead>
                  <tr>
                    <th>Service Name</th>
                    <th>Service Code</th>
                    <th style={{ textAlign: 'right' }}>Quantity</th>
                    <th>Unit</th>
                    <th style={{ textAlign: 'right' }}>Unit Price</th>
                    <th style={{ textAlign: 'right' }}>Total</th>
                    <th>Description</th>
                    {canEdit && <th className="sticky-actions-col" style={{ textAlign: 'right' }}>Actions</th>}
                  </tr>
                </thead>
                <tbody>
                  {opportunityItems.map((item) => (
                    <tr key={item.id}>
                      <td style={{ fontWeight: 600 }}>{item.service_name}</td>
                      <td style={{ fontFamily: 'monospace', fontSize: '0.85rem' }}>{item.service_code}</td>
                      <td style={{ textAlign: 'right', fontWeight: 600 }}>{Number(item.quantity || 0)}</td>
                      <td>{item.billing_unit || '—'}</td>
                      <td style={{ textAlign: 'right', whiteSpace: 'nowrap' }}>
                        {item.currency_symbol || item.currency || 'INR'}{' '}
                        {Number(item.unit_price || 0).toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                      </td>
                      <td style={{ textAlign: 'right', fontWeight: 600, whiteSpace: 'nowrap' }}>
                        {item.currency_symbol || item.currency || 'INR'}{' '}
                        {Number(item.total_price || 0).toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                      </td>
                      <td>{item.description || '—'}</td>
                      {canEdit && (
                        <td className="sticky-actions-col" style={{ textAlign: 'right' }}>
                          <button
                            type="button"
                            className="crm-btn crm-btn-secondary crm-btn-sm"
                            onClick={() => handleDeleteOpportunityItem(item.id)}
                            title="Remove item"
                          >
                            <Trash2 size={14} />
                          </button>
                        </td>
                      )}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {/* TAB 3: QUOTATIONS */}
      {activeTab === 'quotations' && (
        <div className="glass-panel" style={{ padding: '1.5rem', marginTop: '0.5rem' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem', flexWrap: 'wrap', gap: '0.75rem' }}>
            <div>
              <h3 style={{ margin: 0, fontSize: '1.1rem', fontWeight: 600, display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                <FileCheck size={18} color="var(--accent-primary)" />
                <span>Quotations</span>
              </h3>
              <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
                Quotations linked directly to this Opportunity.
              </span>
            </div>
            <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
              <Button variant="secondary" size="sm" onClick={fetchOpportunityQuotations} disabled={loadingQuotations} icon={RefreshCw}>
                Refresh
              </Button>
              {canEdit && (
                <Button
                  variant="primary"
                  size="sm"
                  onClick={() => navigate(`/crm/quotations/new?opportunityId=${opportunity.id}`)}
                  icon={Plus}
                >
                  New Quote
                </Button>
              )}
            </div>
          </div>

          {quotationsError && (
            <div style={{
              padding: '0.75rem 1rem',
              background: 'var(--danger-bg)',
              border: '1px solid var(--danger-border)',
              borderRadius: '6px',
              color: 'var(--danger-text)',
              marginBottom: '1rem',
              display: 'flex',
              alignItems: 'center',
              gap: '0.5rem',
              fontSize: '0.85rem'
            }}>
              <AlertCircle size={16} />
              <span>{quotationsError}</span>
            </div>
          )}

          {loadingQuotations ? (
            <div style={{ padding: '2rem', textAlign: 'center', color: 'var(--text-muted)' }}>
              Loading quotations...
            </div>
          ) : opportunityQuotations.length === 0 ? (
            <div style={{
              padding: '2.5rem 1rem',
              textAlign: 'center',
              background: '#f8fafc',
              border: '1px dashed var(--border-color)',
              borderRadius: '8px',
            }}>
              <FileCheck size={32} color="#94a3b8" style={{ margin: '0 auto 0.5rem', display: 'block' }} />
              <h4 style={{ margin: '0 0 0.5rem', fontSize: '0.95rem', fontWeight: 600 }}>
                No quotations created for this Opportunity yet.
              </h4>
              {canEdit && (
                <Button
                  variant="primary"
                  size="sm"
                  onClick={() => navigate(`/crm/quotations/new?opportunityId=${opportunity.id}`)}
                  icon={Plus}
                >
                  New Quote
                </Button>
              )}
            </div>
          ) : (
            <div className="crm-table-container">
              <table className="crm-table">
                <thead>
                  <tr>
                    <th>Quotation ID</th>
                    <th>Quotation Title</th>
                    <th>Account</th>
                    <th>Price List</th>
                    <th>Currency</th>
                    <th style={{ textAlign: 'right' }}>Total Amount</th>
                    <th>Created Date</th>
                    <th>Status</th>
                    <th className="sticky-actions-col" style={{ textAlign: 'right' }}>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {opportunityQuotations.map((q) => (
                    <tr key={q.id}>
                      <td style={{ whiteSpace: 'nowrap' }}>
                        <Link
                          to={`/crm/quotations/${q.id}`}
                          style={{ color: 'var(--accent-primary)', fontWeight: 700, textDecoration: 'none' }}
                        >
                          {q.quotation_id}
                        </Link>
                      </td>
                      <td>{q.title || '—'}</td>
                      <td>{q.account_name || opportunity.account?.name || '—'}</td>
                      <td>{q.price_list_name || '—'}</td>
                      <td style={{ whiteSpace: 'nowrap' }}>
                        {q.currency || 'INR'}{q.currency_symbol ? ` (${q.currency_symbol})` : ''}
                      </td>
                      <td style={{ textAlign: 'right', fontWeight: 600, whiteSpace: 'nowrap' }}>
                        {q.currency_symbol || q.currency || 'INR'}{' '}
                        {Number(q.total_amount || 0).toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                      </td>
                      <td style={{ whiteSpace: 'nowrap', fontSize: '0.85rem', color: 'var(--text-secondary)' }}>
                        {formatDateTime(q.created_at)}
                      </td>
                      <td>
                        <span className="status-badge open">{q.status || 'Active'}</span>
                      </td>
                      <td className="sticky-actions-col" style={{ textAlign: 'right' }}>
                        <Link
                          to={`/crm/quotations/${q.id}`}
                          className="crm-btn crm-btn-secondary crm-btn-sm"
                          style={{ textDecoration: 'none' }}
                        >
                          Open
                        </Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {/* Add Opportunity Item Modal */}
      {isAddItemModalOpen && (
        <div className="crm-modal-overlay" style={{
          position: 'fixed',
          top: 0,
          left: 0,
          right: 0,
          bottom: 0,
          background: 'rgba(15, 23, 42, 0.65)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          zIndex: 1100
        }}>
          <div className="crm-modal" style={{
            background: '#ffffff',
            borderRadius: '8px',
            width: '90%',
            maxWidth: '540px',
            boxShadow: '0 20px 25px -5px rgba(0, 0, 0, 0.15)',
            border: '1px solid var(--border-color)',
            overflow: 'hidden'
          }}>
            <div style={{ padding: '1.25rem 1.5rem', borderBottom: '1px solid var(--border-color)', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <h3 style={{ margin: 0, fontSize: '1.1rem', fontWeight: 700, display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                <Plus size={18} color="var(--accent-primary)" />
                <span>Add Opportunity Item</span>
              </h3>
              <button
                type="button"
                onClick={() => !submittingItem && setIsAddItemModalOpen(false)}
                style={{ background: 'none', border: 'none', cursor: 'pointer', fontSize: '1.25rem', color: 'var(--text-muted)' }}
              >
                ✕
              </button>
            </div>

            <form onSubmit={handleAddOpportunityItem} style={{ padding: '1.5rem', display: 'flex', flexDirection: 'column', gap: '1rem' }}>
              {addItemError && (
                <div style={{
                  padding: '0.65rem 0.85rem',
                  background: 'var(--danger-bg)',
                  border: '1px solid var(--danger-border)',
                  borderRadius: '6px',
                  color: 'var(--danger-text)',
                  fontSize: '0.825rem',
                  display: 'flex',
                  alignItems: 'center',
                  gap: '0.4rem'
                }}>
                  <AlertCircle size={15} />
                  <span>{addItemError}</span>
                </div>
              )}

              <div>
                <label style={{ display: 'block', fontSize: '0.8rem', fontWeight: 600, marginBottom: '4px' }}>
                  Search Service Master
                </label>
                <div style={{ position: 'relative', marginBottom: '0.5rem' }}>
                  <Search size={14} style={{ position: 'absolute', left: '10px', top: '50%', transform: 'translateY(-50%)', color: 'var(--text-muted)' }} />
                  <input
                    type="text"
                    className="crm-input"
                    style={{ paddingLeft: '30px' }}
                    placeholder="Filter services by name or code..."
                    value={serviceSearch}
                    onChange={(e) => setServiceSearch(e.target.value)}
                  />
                </div>

                <label style={{ display: 'block', fontSize: '0.8rem', fontWeight: 600, marginBottom: '4px' }}>
                  Service *
                </label>
                <select
                  className="crm-select"
                  value={addItemForm.serviceId}
                  onChange={(e) => setAddItemForm((prev) => ({ ...prev, serviceId: e.target.value }))}
                  disabled={loadingServices}
                  required
                >
                  <option value="">{loadingServices ? 'Loading services...' : '-- Select Service --'}</option>
                  {(selectedPriceListDetail
                    ? (selectedPriceListDetail.items || [])
                      .filter((pi) => pi.is_active)
                      .map((pi) => ({
                        id: pi.service_id,
                        serviceCode: pi.service_code,
                        name: pi.service_name,
                        billingUnitName: pi.billing_unit,
                        unitPrice: Number(pi.rate || 0),
                      }))
                    : serviceOptions
                  )
                    .filter((svc) => {
                      const q = serviceSearch.trim().toLowerCase();
                      if (!q) return true;
                      const code = (svc.serviceCode || svc.service_code || '').toLowerCase();
                      const name = (svc.name || '').toLowerCase();
                      return code.includes(q) || name.includes(q);
                    })
                    .map((svc) => (
                      <option key={svc.id} value={svc.id}>
                        {svc.serviceCode || svc.service_code} — {svc.name}
                      </option>
                    ))}
                </select>
              </div>

              {addItemForm.serviceId && (() => {
                const plMatch = selectedPriceListDetail?.items?.find((pi) => pi.service_id === addItemForm.serviceId);
                const selectedSvc = serviceOptions.find((s) => s.id === addItemForm.serviceId);
                if (!plMatch && !selectedSvc) return null;
                const code = plMatch?.service_code || selectedSvc?.serviceCode || selectedSvc?.service_code || '—';
                const unitLabel = plMatch?.billing_unit || selectedSvc?.billingUnitName || selectedSvc?.billingUnit?.name || selectedSvc?.billingUnit?.code || '—';
                const unitPrice = plMatch ? Number(plMatch.rate || 0) : Number(selectedSvc?.standardPrice ?? selectedSvc?.standard_price ?? 0);
                const qty = Number(addItemForm.quantity || 0);
                const itemTotal = qty > 0 ? qty * unitPrice : 0;
                const sym = selectedPriceListDetail?.currency_symbol || opportunity.currencySymbol || opportunity.currency || 'INR';
                return (
                  <div style={{
                    padding: '0.65rem 0.85rem',
                    background: '#f8fafc',
                    border: '1px solid var(--border-color)',
                    borderRadius: '6px',
                    fontSize: '0.8rem',
                    display: 'grid',
                    gridTemplateColumns: '1fr 1fr',
                    gap: '0.45rem 1rem'
                  }}>
                    <span><strong>Code:</strong> {code}</span>
                    <span><strong>Unit:</strong> {unitLabel}</span>
                    <span><strong>Unit Price:</strong> {sym} {unitPrice.toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</span>
                    <span><strong>Item Total:</strong> {sym} {itemTotal.toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</span>
                  </div>
                );
              })()}

              <div>
                <label style={{ display: 'block', fontSize: '0.8rem', fontWeight: 600, marginBottom: '4px' }}>
                  Quantity *
                </label>
                <input
                  type="number"
                  min="1"
                  step="1"
                  inputMode="numeric"
                  className="crm-input"
                  value={addItemForm.quantity}
                  onChange={(e) => setAddItemForm((prev) => ({ ...prev, quantity: e.target.value }))}
                  required
                />
              </div>

              <div>
                <label style={{ display: 'block', fontSize: '0.8rem', fontWeight: 600, marginBottom: '4px' }}>
                  Description (Optional)
                </label>
                <textarea
                  className="crm-input"
                  rows={3}
                  maxLength={2000}
                  placeholder="Optional item-specific notes or specifications..."
                  value={addItemForm.description}
                  onChange={(e) => setAddItemForm((prev) => ({ ...prev, description: e.target.value }))}
                />
              </div>

              <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.5rem', marginTop: '0.25rem' }}>
                <Button type="button" variant="secondary" onClick={() => setIsAddItemModalOpen(false)} disabled={submittingItem}>
                  Cancel
                </Button>
                <Button type="submit" variant="primary" disabled={submittingItem}>
                  {submittingItem ? 'Saving...' : 'Save Item'}
                </Button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Log Interaction Modal */}
      {isCommModalOpen && (
        <div className="crm-modal-overlay" style={{
          position: 'fixed',
          top: 0,
          left: 0,
          right: 0,
          bottom: 0,
          background: 'rgba(15, 23, 42, 0.65)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          zIndex: 1100
        }}>
          <div className="crm-modal" style={{
            background: '#ffffff',
            borderRadius: '8px',
            width: '90%',
            maxWidth: '560px',
            boxShadow: '0 20px 25px -5px rgba(0, 0, 0, 0.15)',
            border: '1px solid var(--border-color)',
            overflow: 'hidden'
          }}>
            <div style={{ padding: '1.25rem 1.5rem', borderBottom: '1px solid var(--border-color)', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <h3 style={{ margin: 0, fontSize: '1.1rem', fontWeight: 700, display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                <Clock size={18} color="var(--accent-primary)" />
                <span>Log Opportunity Interaction</span>
              </h3>
              <button
                type="button"
                onClick={() => setIsCommModalOpen(false)}
                style={{ background: 'none', border: 'none', cursor: 'pointer', fontSize: '1.25rem', color: 'var(--text-muted)' }}
              >
                ✕
              </button>
            </div>

            <form onSubmit={handleLogInteraction} style={{ padding: '1.5rem', display: 'flex', flexDirection: 'column', gap: '1rem' }}>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1rem' }}>
                <div>
                  <label style={{ display: 'block', fontSize: '0.8rem', fontWeight: 600, marginBottom: '4px' }}>Interaction Channel</label>
                  <select
                    className="crm-select"
                    value={commFormData.communicationChannel}
                    onChange={e => setCommFormData({ ...commFormData, communicationChannel: e.target.value })}
                  >
                    <option value="PHONE">Phone Call</option>
                    <option value="EMAIL">Email</option>
                    <option value="MEETING">Meeting</option>
                    <option value="SITE_VISIT">Site Visit</option>
                    <option value="WHATSAPP">WhatsApp</option>
                    <option value="NOTE">Internal Note</option>
                  </select>
                </div>

                <div>
                  <label style={{ display: 'block', fontSize: '0.8rem', fontWeight: 600, marginBottom: '4px' }}>Date and Time</label>
                  <input
                    type="datetime-local"
                    className="crm-input"
                    value={commFormData.communicationDate}
                    onChange={e => setCommFormData({ ...commFormData, communicationDate: e.target.value })}
                    required
                  />
                </div>
              </div>

              <div>
                <label style={{ display: 'block', fontSize: '0.8rem', fontWeight: 600, marginBottom: '4px' }}>Subject / Topic</label>
                <input
                  type="text"
                  className="crm-input"
                  placeholder="e.g. Discussed bio-catalyst pricing with Plant Head"
                  value={commFormData.subject}
                  onChange={e => setCommFormData({ ...commFormData, subject: e.target.value })}
                />
              </div>

              <div>
                <label style={{ display: 'block', fontSize: '0.8rem', fontWeight: 600, marginBottom: '4px' }}>Description / Notes *</label>
                <textarea
                  className="crm-input"
                  rows={4}
                  placeholder="Record summary of discussion, client questions, commercial expectations, or next steps..."
                  value={commFormData.summary}
                  onChange={e => setCommFormData({ ...commFormData, summary: e.target.value })}
                  required
                />
              </div>

              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1rem' }}>
                <div>
                  <label style={{ display: 'block', fontSize: '0.8rem', fontWeight: 600, marginBottom: '4px' }}>Outcome</label>
                  <select
                    className="crm-select"
                    value={commFormData.outcome}
                    onChange={e => setCommFormData({ ...commFormData, outcome: e.target.value })}
                  >
                    <option value="Follow-up Required">Follow-up Required</option>
                    <option value="Proposal Sent">Proposal Sent</option>
                    <option value="Quotation Approved">Quotation Approved</option>
                    <option value="Decision Pending">Decision Pending</option>
                    <option value="No Answer">No Answer</option>
                    <option value="Completed">Completed</option>
                  </select>
                </div>

                <div>
                  <label style={{ display: 'block', fontSize: '0.8rem', fontWeight: 600, marginBottom: '4px' }}>Next Follow-up Date (Optional)</label>
                  <input
                    type="date"
                    className="crm-input"
                    value={commFormData.nextFollowUpDate}
                    onChange={e => setCommFormData({ ...commFormData, nextFollowUpDate: e.target.value })}
                  />
                </div>
              </div>

              <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.5rem', marginTop: '0.5rem' }}>
                <Button type="button" variant="secondary" onClick={() => setIsCommModalOpen(false)}>
                  Cancel
                </Button>
                <Button type="submit" variant="primary" disabled={submittingComm}>
                  {submittingComm ? 'Logging...' : 'Save Interaction'}
                </Button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
