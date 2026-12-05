import React, { useState, useEffect, useCallback } from 'react';
import { useParams, useNavigate, Link } from 'react-router-dom';
import {
  Save,
  Copy,
  CheckCircle,
  XCircle,
  AlertTriangle,
  AlertCircle,
  Plus,
  Trash2,
  ArrowLeft,
  Receipt,
  Building2,
  Info,
  ShieldAlert,
  ExternalLink
} from 'lucide-react';
import { invoiceService } from '../../../services/invoiceService';
import catalogueService from '../../../services/catalogueService';
import { useAuth } from '../../../context/AuthContext';
import { PageHeader, StatusBadge } from '../../../components/ui';

const generateIdempotencyKey = () => {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return crypto.randomUUID();
  }
  return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, (c) => {
    const r = (Math.random() * 16) | 0;
    const v = c === 'x' ? r : (r & 0x3) | 0x8;
    return v.toString(16);
  });
};

const formatCurrency = (val, currency = 'INR') => {
  const num = Number(val || 0);
  const symbols = { INR: '₹', USD: '$', EUR: '€', GBP: '£' };
  const sym = symbols[(currency || 'INR').toUpperCase()] || `${currency} `;
  return `${sym}${num.toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
};

const formatVersion = (v) => {
  if (v === null || v === undefined || v === '') return '';
  const s = String(v);
  return /^v/i.test(s) ? s.toUpperCase() : `V${s}`;
};

export const formatTaxConfigOption = (tc) => {
  const rates = Array.isArray(tc?.rates) ? tc.rates : [];
  const getRate = (comp) => {
    const found = rates.find(
      (r) => String(r.componentName || r.rateName || '').trim().toUpperCase() === comp
    );
    return found ? Number(found.ratePercentage ?? found.percentage ?? 0) : null;
  };
  const cgst = tc?.cgstRate ?? getRate('CGST');
  const sgst = tc?.sgstRate ?? getRate('SGST');
  const igst = tc?.igstRate ?? getRate('IGST');
  const computedTotal = rates.reduce(
    (sum, r) => sum + Number(r.ratePercentage ?? r.percentage ?? 0),
    0
  );
  const totalPct = Number(tc?.totalTaxPercentage ?? computedTotal);
  const name = tc?.taxName || tc?.name || tc?.code || 'Tax Config';
  const upperType = String(tc?.taxType || '').trim().toUpperCase();

  if (upperType === 'INTRA_STATE' || cgst !== null || sgst !== null) {
    return `${name} (CGST ${cgst ?? 0}% + SGST ${sgst ?? 0}%)`;
  }
  if (upperType === 'INTER_STATE' || igst !== null) {
    return `${name} (IGST ${igst ?? totalPct}%)`;
  }
  if (upperType === 'EXEMPT') {
    return `${name} (Exempt 0%)`;
  }
  return `${name} (${totalPct}%)`;
};;

const extractApiError = (err) => {
  const resData = err?.response?.data;
  if (resData && typeof resData === 'object') {
    if (resData.message) return resData.message;
    if (resData.detail && typeof resData.detail === 'object') {
      return resData.detail.message || JSON.stringify(resData.detail);
    }
    if (typeof resData.detail === 'string') return resData.detail;
  }
  return err?.message || 'Unexpected request error.';
};

export default function QuotationFormPage() {
  const { oppId: routeOppId, quotationId: routeQuotationId } = useParams();
  const navigate = useNavigate();
  const { hasPermission, isGlobalAdmin, getModuleRole, user } = useAuth();

  const globalAdmin = typeof isGlobalAdmin === 'function' ? isGlobalAdmin() : Boolean(isGlobalAdmin);
  const canWrite = globalAdmin || hasPermission('crm.quotation.write') || hasPermission('*');
  const canActivate = globalAdmin || hasPermission('crm.quotation.activate') || hasPermission('*');
  const crmModuleRole = typeof getModuleRole === 'function' ? getModuleRole('CRM') : null;
  const isExplicitCrmAdmin =
    crmModuleRole === 'CRM_ADMIN' || (Array.isArray(user?.roles) && user.roles.includes('CRM_ADMIN'));

  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(null);
  const [successMsg, setSuccessMsg] = useState(null);

  const [opportunity, setOpportunity] = useState(null);
  const [versions, setVersions] = useState([]);
  const [selectedQuote, setSelectedQuote] = useState(null);
  const [accountAddresses, setAccountAddresses] = useState({ BILLING: null, SHIPPING: null });

  const [services, setServices] = useState([]);
  const [currencies, setCurrencies] = useState([]);
  const [taxConfigs, setTaxConfigs] = useState([]);

  // Draft form state
  const [referenceName, setReferenceName] = useState('');
  const [selectedAddressType, setSelectedAddressType] = useState('BILLING');
  const [kindAttentionTitle, setKindAttentionTitle] = useState('Mr.');
  const [kindAttentionName, setKindAttentionName] = useState('');
  const [currency, setCurrency] = useState('INR');
  const [quotationDate, setQuotationDate] = useState(new Date().toISOString().split('T')[0]);
  const [validUntilDate, setValidUntilDate] = useState('');
  const [termsAndConditions, setTermsAndConditions] = useState('');
  const [notes, setNotes] = useState('');
  const [items, setItems] = useState([]);

  // Activation Modal State
  const [showActivateModal, setShowActivateModal] = useState(false);
  const [actTaxType, setActTaxType] = useState('INTRA_STATE');
  const [actTaxConfigId, setActTaxConfigId] = useState('');
  const [actPiDate, setActPiDate] = useState(new Date().toISOString().split('T')[0]);
  const [actNotes, setActNotes] = useState('');
  const [actIdempotencyKey, setActIdempotencyKey] = useState('');
  const [actError, setActError] = useState(null);
  const [gstinMismatchPrompt, setGstinMismatchPrompt] = useState(null);
  const [confirmStateMismatch, setConfirmStateMismatch] = useState(false);
  const [actDiscounts, setActDiscounts] = useState({});
  const [activating, setActivating] = useState(false);

  // Active Conflict Modal State (409 ACTIVE_QUOTATION_EXISTS)
  const [conflictDetail, setConflictDetail] = useState(null);
  const [conflictReason, setConflictReason] = useState('');
  const [resolvingConflict, setResolvingConflict] = useState(false);

  // Deactivate Modal State
  const [showDeactivateModal, setShowDeactivateModal] = useState(false);
  const [deactivateReason, setDeactivateReason] = useState('');
  const [deactivating, setDeactivating] = useState(false);

  const hydrateFormFromQuotation = useCallback((q, oppObj = null) => {
    if (!q) {
      setReferenceName(oppObj?.name ? `${oppObj.name} - V1` : '');
      setSelectedAddressType('BILLING');
      setKindAttentionTitle('Mr.');
      setKindAttentionName('');
      setCurrency(oppObj?.currency || 'INR');
      setQuotationDate(new Date().toISOString().split('T')[0]);
      setValidUntilDate('');
      setTermsAndConditions('');
      setNotes('');
      setItems([]);
      return;
    }
    setReferenceName(q.referenceName || '');
    setSelectedAddressType(q.selectedAddressType || 'BILLING');
    setKindAttentionTitle(q.kindAttentionTitle || 'Mr.');
    setKindAttentionName(q.kindAttentionName || '');
    setCurrency(q.currency || oppObj?.currency || 'INR');
    setQuotationDate(q.quotationDate ? String(q.quotationDate).split('T')[0] : new Date().toISOString().split('T')[0]);
    setValidUntilDate(q.validUntilDate ? String(q.validUntilDate).split('T')[0] : '');
    setTermsAndConditions(q.termsAndConditions || '');
    setNotes(q.notes || '');
    setItems(
      (q.items || []).map((it, idx) => ({
        srNo: it.srNo || idx + 1,
        serviceId: it.serviceId ? String(it.serviceId) : '',
        serviceCode: it.serviceCode || it.itemCode || '',
        name: it.name || '',
        quantity: Number(it.quantity || 1),
        unit: it.unit || 'Test',
        unitPrice: Number(it.unitPrice ?? it.rate ?? 0),
        notes: it.notes || '',
      }))
    );
  }, []);

  const loadReferenceData = useCallback(async () => {
    try {
      const [svcRes, curRes, taxRes] = await Promise.allSettled([
        catalogueService.getServices({ isActive: true, pageSize: 250 }),
        catalogueService.getCurrencies({ includeInactive: false }),
        catalogueService.getTaxConfigurations({ includeInactive: false }),
      ]);
      if (svcRes.status === 'fulfilled') setServices(svcRes.value?.data || []);
      if (curRes.status === 'fulfilled') setCurrencies(curRes.value?.data || []);
      if (taxRes.status === 'fulfilled') setTaxConfigs(taxRes.value?.data || []);
    } catch {
      // Non-fatal reference lookup fallback handled inline
    }
  }, []);

  const loadCommercialContext = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      let targetOppId = routeOppId;
      let explicitQuote = null;
      let quoteAccountAddresses = null;

      if (routeQuotationId) {
        const qRes = await invoiceService.getQuotation(routeQuotationId);
        explicitQuote = qRes.data?.quotation;
        quoteAccountAddresses = qRes.data?.accountAddresses || null;
        if (explicitQuote?.opportunityId) {
          targetOppId = String(explicitQuote.opportunityId);
        }
      }

      if (!targetOppId) {
        setError('Unable to determine Opportunity for this Quotation.');
        setLoading(false);
        return;
      }

      const listRes = await invoiceService.getOpportunityQuotations(targetOppId);
      const oppObj = listRes.data?.opportunity || null;
      const list = listRes.data?.quotations || [];
      setOpportunity(oppObj);
      setVersions(list);

      let chosen = explicitQuote;
      if (!chosen && list.length > 0) {
        chosen = list.find((q) => q.status === 'Draft') || list.find((q) => q.isActive) || list[0];
      }

      if (chosen && (!quoteAccountAddresses || chosen.id !== explicitQuote?.id)) {
        const detailRes = await invoiceService.getQuotation(chosen.id);
        chosen = detailRes.data?.quotation || chosen;
        quoteAccountAddresses = detailRes.data?.accountAddresses || quoteAccountAddresses;
      }

      setSelectedQuote(chosen || null);
      if (quoteAccountAddresses) {
        setAccountAddresses(quoteAccountAddresses);
      } else if (oppObj?.account) {
        setAccountAddresses({
          BILLING: oppObj.account.billingAddress || null,
          SHIPPING: oppObj.account.shippingAddress || null,
        });
      }

      hydrateFormFromQuotation(chosen, oppObj);
    } catch (err) {
      setError(err.response?.data?.detail || err.message || 'Failed to load quotation details.');
    } finally {
      setLoading(false);
    }
  }, [routeOppId, routeQuotationId, hydrateFormFromQuotation]);

  useEffect(() => {
    loadReferenceData();
  }, [loadReferenceData]);

  useEffect(() => {
    loadCommercialContext();
  }, [loadCommercialContext]);

  const isCreateMode = !selectedQuote;
  const isDraft = isCreateMode || selectedQuote?.status === 'Draft';
  const isEditable = canWrite && isDraft;

  const handleSelectVersion = (q) => {
    setSuccessMsg(null);
    setError(null);
    navigate(`/crm/quotations/${q.id}`);
  };

  const handleAddLineItem = () => {
    const firstSvc = services[0];
    setItems((prev) => [
      ...prev,
      {
        srNo: prev.length + 1,
        serviceId: firstSvc ? String(firstSvc.id) : '',
        serviceCode: firstSvc?.serviceCode || firstSvc?.code || '',
        name: firstSvc?.name || '',
        quantity: 1,
        unit: firstSvc?.billingUnitName || firstSvc?.unit || 'Test',
        unitPrice: Number(firstSvc?.standardPrice ?? firstSvc?.basePrice ?? firstSvc?.price ?? 0),
        notes: '',
      },
    ]);
  };

  const handleServiceChange = (idx, svcId) => {
    const svc = services.find((s) => String(s.id) === String(svcId));
    setItems((prev) =>
      prev.map((row, i) =>
        i !== idx
          ? row
          : {
              ...row,
              serviceId: svcId,
              serviceCode: svc?.serviceCode || svc?.code || '',
              name: svc?.name || '',
              unit: svc?.billingUnitName || svc?.unit || row.unit || 'Test',
              unitPrice: Number(svc?.standardPrice ?? svc?.basePrice ?? svc?.price ?? row.unitPrice ?? 0),
            }
      )
    );
  };

  const handleRemoveItem = (idx) => {
    setItems((prev) =>
      prev
        .filter((_, i) => i !== idx)
        .map((row, i) => ({ ...row, srNo: i + 1 }))
    );
  };

  const draftSubtotal = items.reduce(
    (sum, it) => sum + Number(it.quantity || 0) * Number(it.unitPrice || 0),
    0
  );

  const handleSaveDraft = async (e) => {
    e.preventDefault();
    if (!isEditable) return;
    setError(null);
    setSuccessMsg(null);

    if (!referenceName.trim()) {
      setError('Reference Name is required.');
      return;
    }
    if (items.length === 0) {
      setError('Add at least one catalogue service item before saving.');
      return;
    }
    const invalidRow = items.find((it) => !it.serviceId || Number(it.quantity) <= 0 || Number(it.unitPrice) < 0);
    if (invalidRow) {
      setError('Every item must reference an active Service with Quantity > 0 and non-negative Unit Price.');
      return;
    }

    const payload = {
      referenceName: referenceName.trim(),
      selectedAddressType,
      kindAttentionTitle: kindAttentionTitle || null,
      kindAttentionName: kindAttentionName.trim() || null,
      currency,
      quotationDate: quotationDate || null,
      validUntilDate: validUntilDate || null,
      termsAndConditions: termsAndConditions.trim() || null,
      notes: notes.trim() || null,
      items: items.map((it, idx) => ({
        srNo: idx + 1,
        itemType: 'SERVICE',
        serviceId: String(it.serviceId),
        quantity: Number(it.quantity),
        unitPrice: Number(it.unitPrice),
        notes: it.notes || null,
      })),
    };

    setSaving(true);
    try {
      if (isCreateMode) {
        const res = await invoiceService.createDraftQuotation(opportunity.id, payload);
        const created = res.data?.quotation;
        setSuccessMsg(`Created Draft Quotation ${created.quotationNumber} ${formatVersion(created.version)}.`);
        navigate(`/crm/quotations/${created.id}`, { replace: true });
      } else {
        const res = await invoiceService.updateDraftQuotation(selectedQuote.id, payload);
        setSelectedQuote(res.data?.quotation);
        if (res.data?.accountAddresses) setAccountAddresses(res.data.accountAddresses);
        setSuccessMsg(`Saved Draft ${res.data?.quotation?.quotationNumber} ${formatVersion(res.data?.quotation?.version)}.`);
        await loadCommercialContext();
      }
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setSaving(false);
    }
  };

  const handleCloneVersion = async () => {
    if (!selectedQuote || !canWrite) return;
    setSaving(true);
    setError(null);
    setSuccessMsg(null);
    try {
      const res = await invoiceService.cloneQuotationVersion(selectedQuote.id);
      const cloned = res.data?.quotation;
      setSuccessMsg(`Created new Draft ${cloned.quotationNumber} ${formatVersion(cloned.version)}.`);
      navigate(`/crm/quotations/${cloned.id}`);
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setSaving(false);
    }
  };

  const openActivationModal = () => {
    setActError(null);
    setGstinMismatchPrompt(null);
    setConfirmStateMismatch(false);
    setActTaxType('INTRA_STATE');
    setActTaxConfigId('');
    setActPiDate(new Date().toISOString().split('T')[0]);
    setActNotes('');
    setActDiscounts({});
    setActIdempotencyKey(generateIdempotencyKey());
    setShowActivateModal(true);
  };

  const submitActivation = async (overrideMismatch = confirmStateMismatch, keyOverride = null) => {
    if (!selectedQuote) return;
    setActError(null);

    const activeQuoteItems = Array.isArray(selectedQuote.items) && selectedQuote.items.length > 0 ? selectedQuote.items : items;
    const itemDiscountsPayload = [];
    for (let idx = 0; idx < activeQuoteItems.length; idx += 1) {
      const it = activeQuoteItems[idx];
      const sr = Number(it.srNo || idx + 1);
      const discKey = it.id ? String(it.id) : `sr-${sr}`;
      const rawDisc = actDiscounts[discKey];
      if (rawDisc === undefined || rawDisc === '' || rawDisc === null) continue;
      const discNum = Number(rawDisc);
      const grossLine = Math.round(Number(it.quantity || 0) * Number(it.unitPrice || 0) * 100) / 100;
      if (Number.isNaN(discNum) || discNum < 0) {
        setActError(`Discount for "${it.itemName || it.name || `Item ${sr}`}" cannot be negative.`);
        return;
      }
      if (discNum > grossLine) {
        setActError(
          `Discount (${formatCurrency(discNum, currency)}) cannot exceed gross line total (${formatCurrency(grossLine, currency)}) for "${it.itemName || it.name || `Item ${sr}`}".`
        );
        return;
      }
      if (discNum > 0) {
        itemDiscountsPayload.push({
          quotationItemId: it.id ? String(it.id) : null,
          srNo: sr,
          discountAmount: Math.round(discNum * 100) / 100,
        });
      }
    }

    setActivating(true);

    const effectiveKey = keyOverride || actIdempotencyKey || generateIdempotencyKey();
    if (!actIdempotencyKey && !keyOverride) {
      setActIdempotencyKey(effectiveKey);
    }

    const payload = {
      idempotencyKey: effectiveKey,
      taxType: actTaxType,
      taxConfigurationId: actTaxConfigId ? String(actTaxConfigId) : null,
      confirmStateMismatch: Boolean(overrideMismatch),
      piDate: actPiDate || null,
      notes: actNotes.trim() || null,
      ...(itemDiscountsPayload.length > 0 ? { itemDiscounts: itemDiscountsPayload } : {}),
    };

    try {
      const res = await invoiceService.activateQuotation(selectedQuote.id, payload);
      setShowActivateModal(false);
      setConflictDetail(null);
      setSuccessMsg(
        `Activated ${res.data?.quotation?.quotationNumber} ${formatVersion(res.data?.quotation?.version)} and issued PI ${res.data?.piNumber}.`
      );
      await loadCommercialContext();
    } catch (err) {
      const status = err.response?.status;
      const resData = err.response?.data || {};
      const errObj =
        resData.detail && typeof resData.detail === 'object'
          ? resData.detail
          : { ...resData, ...(typeof resData.details === 'object' && resData.details ? resData.details : {}) };
      const errCode = errObj.error_code || errObj.code;

      if (status === 409 && errCode === 'ACTIVE_QUOTATION_EXISTS') {
        setShowActivateModal(false);
        setConflictDetail(errObj);
        setConflictReason('');
        return;
      }
      if (status === 422 && errCode === 'GSTIN_STATE_MISMATCH') {
        setGstinMismatchPrompt(errObj);
        setActError(errObj.message || 'GSTIN state does not match selected tax regime.');
        return;
      }
      setActError(
        errObj.message ||
        (typeof resData.detail === 'string' ? resData.detail : null) ||
        err.message
      );
    } finally {
      setActivating(false);
    }
  };

  const handleResolveConflictDeactivateQuotation = async () => {
    if (!conflictDetail?.activeQuotationId) return;
    setResolvingConflict(true);
    setError(null);
    try {
      await invoiceService.deactivateQuotation(conflictDetail.activeQuotationId, {
        reason: conflictReason.trim() || null,
      });
      // Two-transaction flow succeeded; re-run activation with a fresh idempotency key
      const freshKey = generateIdempotencyKey();
      setActIdempotencyKey(freshKey);
      setConflictDetail(null);
      await submitActivation(confirmStateMismatch, freshKey);
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setResolvingConflict(false);
    }
  };

  const handleResolveOrphanedPiAdmin = async () => {
    if (!conflictDetail?.activePiId) return;
    if (!conflictReason.trim()) {
      setError('Please enter a reconciliation reason.');
      return;
    }
    setResolvingConflict(true);
    setError(null);
    try {
      await invoiceService.reconcileDeactivatePi(conflictDetail.activePiId, {
        reason: conflictReason.trim(),
      });
      const freshKey = generateIdempotencyKey();
      setActIdempotencyKey(freshKey);
      setConflictDetail(null);
      await submitActivation(confirmStateMismatch, freshKey);
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setResolvingConflict(false);
    }
  };

  const handleDeactivateCurrentQuote = async () => {
    if (!selectedQuote) return;
    setDeactivating(true);
    setError(null);
    try {
      await invoiceService.deactivateQuotation(selectedQuote.id, {
        reason: deactivateReason.trim() || null,
      });
      setShowDeactivateModal(false);
      setDeactivateReason('');
      setSuccessMsg(`Deactivated ${selectedQuote.quotationNumber} ${formatVersion(selectedQuote.version)}.`);
      await loadCommercialContext();
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setDeactivating(false);
    }
  };

  const selectedAddressObj =
    selectedQuote?.addressSnapshot && selectedQuote.status !== 'Draft'
      ? selectedQuote.addressSnapshot
      : accountAddresses?.[selectedAddressType] || null;

  if (loading) {
    return (
      <div style={{ padding: '2rem', textAlign: 'center', color: '#94a3b8' }}>
        Loading Quotation Editor...
      </div>
    );
  }

  return (
    <div style={{ padding: '1.5rem', maxWidth: '1280px', margin: '0 auto' }}>
      <div style={{ marginBottom: '0.75rem' }}>
        <Link
          to="/crm/commercial?tab=quotations"
          style={{ display: 'inline-flex', alignItems: 'center', gap: '0.4rem', color: '#38bdf8', textDecoration: 'none', fontSize: '0.85rem' }}
        >
          <ArrowLeft size={15} />
          Back to Commercial Workspace
        </Link>
      </div>

      <PageHeader
        title={
          selectedQuote
            ? `Quotation ${selectedQuote.quotationNumber} — ${formatVersion(selectedQuote.version)}`
            : `New Draft Quotation (V1)`
        }
        subtitle={
          opportunity
            ? `Opportunity: ${opportunity.name} (${opportunity.opportunityId}) • Account: ${opportunity.account?.name || 'N/A'}`
            : 'Opportunity Commercial Quotation'
        }
        actions={
          <div style={{ display: 'flex', gap: '0.6rem', flexWrap: 'wrap' }}>
            {selectedQuote && canWrite && (
              <button
                type="button"
                onClick={handleCloneVersion}
                disabled={saving}
                style={{
                  display: 'inline-flex',
                  alignItems: 'center',
                  gap: '0.4rem',
                  padding: '0.55rem 0.9rem',
                  borderRadius: '6px',
                  border: '1px solid #334155',
                  backgroundColor: '#1e293b',
                  color: '#e2e8f0',
                  fontWeight: 600,
                  fontSize: '0.84rem',
                  cursor: 'pointer'
                }}
              >
                <Copy size={15} />
                Clone to New Version
              </button>
            )}

            {selectedQuote?.status === 'Draft' && canActivate && (
              <button
                type="button"
                onClick={openActivationModal}
                disabled={saving}
                style={{
                  display: 'inline-flex',
                  alignItems: 'center',
                  gap: '0.4rem',
                  padding: '0.55rem 1rem',
                  borderRadius: '6px',
                  border: 'none',
                  backgroundColor: '#10b981',
                  color: 'white',
                  fontWeight: 700,
                  fontSize: '0.84rem',
                  cursor: 'pointer'
                }}
              >
                <CheckCircle size={15} />
                Activate & Generate PI
              </button>
            )}

            {selectedQuote?.status === 'Activated' && canActivate && (
              <button
                type="button"
                onClick={() => {
                  setDeactivateReason('');
                  setShowDeactivateModal(true);
                }}
                style={{
                  display: 'inline-flex',
                  alignItems: 'center',
                  gap: '0.4rem',
                  padding: '0.55rem 1rem',
                  borderRadius: '6px',
                  border: '1px solid #ef4444',
                  backgroundColor: 'rgba(239, 68, 68, 0.12)',
                  color: '#fca5a5',
                  fontWeight: 600,
                  fontSize: '0.84rem',
                  cursor: 'pointer'
                }}
              >
                <XCircle size={15} />
                Deactivate
              </button>
            )}

            {selectedQuote?.piId && (
              <button
                type="button"
                onClick={() => navigate(`/crm/proforma-invoices/${selectedQuote.piId}`)}
                style={{
                  display: 'inline-flex',
                  alignItems: 'center',
                  gap: '0.4rem',
                  padding: '0.55rem 1rem',
                  borderRadius: '6px',
                  border: 'none',
                  backgroundColor: '#0284c7',
                  color: 'white',
                  fontWeight: 600,
                  fontSize: '0.84rem',
                  cursor: 'pointer'
                }}
              >
                <Receipt size={15} />
                View Issued PI
              </button>
            )}
          </div>
        }
      />

      {/* Version Tabs */}
      {versions.length > 0 && (
        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            gap: '0.5rem',
            flexWrap: 'wrap',
            marginBottom: '1.25rem',
            backgroundColor: '#0f172a',
            padding: '0.65rem 0.9rem',
            borderRadius: '8px',
            border: '1px solid #334155'
          }}
        >
          <span style={{ fontSize: '0.78rem', fontWeight: 700, color: '#94a3b8', marginRight: '0.25rem' }}>
            VERSIONS:
          </span>
          {versions.map((v) => {
            const activeTab = selectedQuote?.id === v.id;
            return (
              <button
                key={v.id}
                type="button"
                onClick={() => handleSelectVersion(v)}
                style={{
                  display: 'inline-flex',
                  alignItems: 'center',
                  gap: '0.45rem',
                  padding: '0.4rem 0.8rem',
                  borderRadius: '6px',
                  border: activeTab ? '1px solid #38bdf8' : '1px solid #334155',
                  backgroundColor: activeTab ? '#0369a1' : '#1e293b',
                  color: '#f8fafc',
                  fontSize: '0.82rem',
                  fontWeight: 600,
                  cursor: 'pointer'
                }}
              >
                <span>{formatVersion(v.version)}</span>
                <StatusBadge
                  status={v.status}
                  variant={v.status === 'Activated' ? 'success' : v.status === 'Deactivated' ? 'danger' : 'info'}
                />
              </button>
            );
          })}
        </div>
      )}

      {error && (
        <div
          style={{
            marginBottom: '1rem',
            padding: '0.85rem 1rem',
            backgroundColor: 'rgba(239, 68, 68, 0.12)',
            border: '1px solid rgba(239, 68, 68, 0.45)',
            borderRadius: '8px',
            color: '#fca5a5',
            display: 'flex',
            alignItems: 'center',
            gap: '0.5rem'
          }}
        >
          <AlertCircle size={16} />
          <span>{error}</span>
        </div>
      )}

      {successMsg && (
        <div
          style={{
            marginBottom: '1rem',
            padding: '0.85rem 1rem',
            backgroundColor: 'rgba(16, 185, 129, 0.12)',
            border: '1px solid rgba(16, 185, 129, 0.45)',
            borderRadius: '8px',
            color: '#6ee7b7',
            display: 'flex',
            alignItems: 'center',
            gap: '0.5rem'
          }}
        >
          <CheckCircle size={16} />
          <span>{successMsg}</span>
        </div>
      )}

      {selectedQuote && selectedQuote.status !== 'Draft' && (
        <div
          style={{
            marginBottom: '1rem',
            padding: '0.8rem 1rem',
            backgroundColor: 'rgba(245, 158, 11, 0.12)',
            border: '1px solid rgba(245, 158, 11, 0.4)',
            borderRadius: '8px',
            color: '#fcd34d',
            fontSize: '0.85rem',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            gap: '0.75rem'
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <Info size={16} />
            <span>
              Version {formatVersion(selectedQuote.version)} is <strong>{selectedQuote.status}</strong> and is immutable. Use{' '}
              <strong>Clone to New Version</strong> to create an editable Draft.
            </span>
          </div>
          {selectedQuote.deactivationReason && (
            <span style={{ fontSize: '0.8rem', color: '#fde68a' }}>
              Reason: {selectedQuote.deactivationReason}
            </span>
          )}
        </div>
      )}

      {/* Main Quotation Form */}
      <form onSubmit={handleSaveDraft}>
        <div
          style={{
            display: 'grid',
            gridTemplateColumns: '1.3fr 0.7fr',
            gap: '1.25rem',
            marginBottom: '1.25rem'
          }}
        >
          {/* Left Metadata Card */}
          <div
            style={{
              backgroundColor: '#1e293b',
              border: '1px solid #334155',
              borderRadius: '8px',
              padding: '1.25rem'
            }}
          >
            <h3 style={{ margin: '0 0 1rem', fontSize: '1rem', color: '#f8fafc' }}>
              Quotation Details
            </h3>

            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1rem' }}>
              <div style={{ gridColumn: '1 / -1' }}>
                <label style={{ display: 'block', fontSize: '0.8rem', color: '#94a3b8', marginBottom: '0.3rem' }}>
                  Reference Name *
                </label>
                <input
                  type="text"
                  required
                  disabled={!isEditable}
                  value={referenceName}
                  onChange={(e) => setReferenceName(e.target.value)}
                  placeholder="e.g. Effluent Testing Scope - Phase 1"
                  style={{
                    width: '100%',
                    padding: '0.55rem 0.75rem',
                    borderRadius: '6px',
                    backgroundColor: '#0f172a',
                    border: '1px solid #334155',
                    color: '#f8fafc'
                  }}
                />
              </div>

              <div>
                <label style={{ display: 'block', fontSize: '0.8rem', color: '#94a3b8', marginBottom: '0.3rem' }}>
                  Kind Attention Title
                </label>
                <select
                  disabled={!isEditable}
                  value={kindAttentionTitle}
                  onChange={(e) => setKindAttentionTitle(e.target.value)}
                  style={{
                    width: '100%',
                    padding: '0.55rem 0.75rem',
                    borderRadius: '6px',
                    backgroundColor: '#0f172a',
                    border: '1px solid #334155',
                    color: '#f8fafc'
                  }}
                >
                  <option value="Dr.">Dr.</option>
                  <option value="Mr.">Mr.</option>
                  <option value="Mrs.">Mrs.</option>
                  <option value="Miss.">Miss.</option>
                </select>
              </div>

              <div>
                <label style={{ display: 'block', fontSize: '0.8rem', color: '#94a3b8', marginBottom: '0.3rem' }}>
                  Kind Attention Name
                </label>
                <input
                  type="text"
                  disabled={!isEditable}
                  value={kindAttentionName}
                  onChange={(e) => setKindAttentionName(e.target.value)}
                  placeholder="Contact Person Name"
                  style={{
                    width: '100%',
                    padding: '0.55rem 0.75rem',
                    borderRadius: '6px',
                    backgroundColor: '#0f172a',
                    border: '1px solid #334155',
                    color: '#f8fafc'
                  }}
                />
              </div>

              <div>
                <label style={{ display: 'block', fontSize: '0.8rem', color: '#94a3b8', marginBottom: '0.3rem' }}>
                  Currency
                </label>
                <select
                  disabled={!isEditable}
                  value={currency}
                  onChange={(e) => setCurrency(e.target.value)}
                  style={{
                    width: '100%',
                    padding: '0.55rem 0.75rem',
                    borderRadius: '6px',
                    backgroundColor: '#0f172a',
                    border: '1px solid #334155',
                    color: '#f8fafc'
                  }}
                >
                  {currencies.length > 0 ? (
                    currencies.map((c) => (
                      <option key={c.code || c.id} value={c.code}>
                        {c.code} {c.symbol ? `(${c.symbol})` : ''}
                      </option>
                    ))
                  ) : (
                    <>
                      <option value="INR">INR (₹)</option>
                      <option value="USD">USD ($)</option>
                      <option value="EUR">EUR (€)</option>
                    </>
                  )}
                </select>
              </div>

              <div>
                <label style={{ display: 'block', fontSize: '0.8rem', color: '#94a3b8', marginBottom: '0.3rem' }}>
                  Address Type for Quotation / PI
                </label>
                <select
                  disabled={!isEditable}
                  value={selectedAddressType}
                  onChange={(e) => setSelectedAddressType(e.target.value)}
                  style={{
                    width: '100%',
                    padding: '0.55rem 0.75rem',
                    borderRadius: '6px',
                    backgroundColor: '#0f172a',
                    border: '1px solid #334155',
                    color: '#f8fafc'
                  }}
                >
                  <option value="BILLING">Billing Address</option>
                  <option value="SHIPPING">Shipping Address</option>
                </select>
              </div>

              <div>
                <label style={{ display: 'block', fontSize: '0.8rem', color: '#94a3b8', marginBottom: '0.3rem' }}>
                  Quotation Date
                </label>
                <input
                  type="date"
                  disabled={!isEditable}
                  value={quotationDate}
                  onChange={(e) => setQuotationDate(e.target.value)}
                  style={{
                    width: '100%',
                    padding: '0.55rem 0.75rem',
                    borderRadius: '6px',
                    backgroundColor: '#0f172a',
                    border: '1px solid #334155',
                    color: '#f8fafc'
                  }}
                />
              </div>

              <div>
                <label style={{ display: 'block', fontSize: '0.8rem', color: '#94a3b8', marginBottom: '0.3rem' }}>
                  Valid Until Date
                </label>
                <input
                  type="date"
                  disabled={!isEditable}
                  value={validUntilDate}
                  onChange={(e) => setValidUntilDate(e.target.value)}
                  style={{
                    width: '100%',
                    padding: '0.55rem 0.75rem',
                    borderRadius: '6px',
                    backgroundColor: '#0f172a',
                    border: '1px solid #334155',
                    color: '#f8fafc'
                  }}
                />
              </div>

              <div style={{ gridColumn: '1 / -1' }}>
                <label style={{ display: 'block', fontSize: '0.8rem', color: '#94a3b8', marginBottom: '0.3rem' }}>
                  Terms & Conditions
                </label>
                <textarea
                  rows={2}
                  disabled={!isEditable}
                  value={termsAndConditions}
                  onChange={(e) => setTermsAndConditions(e.target.value)}
                  style={{
                    width: '100%',
                    padding: '0.55rem 0.75rem',
                    borderRadius: '6px',
                    backgroundColor: '#0f172a',
                    border: '1px solid #334155',
                    color: '#f8fafc'
                  }}
                />
              </div>

              <div style={{ gridColumn: '1 / -1' }}>
                <label style={{ display: 'block', fontSize: '0.8rem', color: '#94a3b8', marginBottom: '0.3rem' }}>
                  Internal / Commercial Notes
                </label>
                <textarea
                  rows={2}
                  disabled={!isEditable}
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                  style={{
                    width: '100%',
                    padding: '0.55rem 0.75rem',
                    borderRadius: '6px',
                    backgroundColor: '#0f172a',
                    border: '1px solid #334155',
                    color: '#f8fafc'
                  }}
                />
              </div>
            </div>
          </div>

          {/* Right Account Address Preview Card */}
          <div
            style={{
              backgroundColor: '#1e293b',
              border: '1px solid #334155',
              borderRadius: '8px',
              padding: '1.25rem',
              display: 'flex',
              flexDirection: 'column',
              justifyContent: 'space-between'
            }}
          >
            <div>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.45rem', marginBottom: '0.85rem' }}>
                <Building2 size={17} color="#38bdf8" />
                <h3 style={{ margin: 0, fontSize: '1rem', color: '#f8fafc' }}>
                  {selectedAddressType === 'SHIPPING' ? 'Shipping' : 'Billing'} Address Preview
                </h3>
              </div>

              {selectedAddressObj ? (
                <div
                  style={{
                    backgroundColor: '#0f172a',
                    border: '1px solid #334155',
                    borderRadius: '6px',
                    padding: '0.9rem',
                    fontSize: '0.84rem',
                    color: '#cbd5e1',
                    lineHeight: 1.55
                  }}
                >
                  {selectedAddressObj.formatted ? (
                    <div>{selectedAddressObj.formatted}</div>
                  ) : (
                    <>
                      {(selectedAddressObj.office_plot_number || selectedAddressObj.officePlotNumber || selectedAddressObj.addressLine1) && (
                        <div>{selectedAddressObj.office_plot_number || selectedAddressObj.officePlotNumber || selectedAddressObj.addressLine1}</div>
                      )}
                      {(selectedAddressObj.street_address || selectedAddressObj.streetAddress || selectedAddressObj.addressLine2) && (
                        <div>{selectedAddressObj.street_address || selectedAddressObj.streetAddress || selectedAddressObj.addressLine2}</div>
                      )}
                      <div>
                        {[
                          selectedAddressObj.city,
                          selectedAddressObj.state,
                          selectedAddressObj.pin_code || selectedAddressObj.pinCode || selectedAddressObj.pincode
                        ]
                          .filter(Boolean)
                          .join(', ')}
                      </div>
                      {selectedAddressObj.country && <div>{selectedAddressObj.country}</div>}
                    </>
                  )}
                </div>
              ) : (
                <div
                  style={{
                    padding: '1rem',
                    backgroundColor: 'rgba(245, 158, 11, 0.1)',
                    border: '1px solid rgba(245, 158, 11, 0.35)',
                    borderRadius: '6px',
                    color: '#fcd34d',
                    fontSize: '0.82rem'
                  }}
                >
                  No {selectedAddressType.toLowerCase()} address found on Account. Please update the Account structured
                  addresses before activating.
                </div>
              )}

              {opportunity?.account?.gstNumber && (
                <div style={{ marginTop: '0.75rem', fontSize: '0.82rem', color: '#94a3b8' }}>
                  Account GSTIN: <strong style={{ color: '#e2e8f0' }}>{opportunity.account.gstNumber}</strong>
                </div>
              )}
            </div>

            {/* Draft vs Activated Financial Summary */}
            <div
              style={{
                marginTop: '1.25rem',
                paddingTop: '1rem',
                borderTop: '1px solid #334155'
              }}
            >
              <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.4rem', color: '#cbd5e1', fontSize: '0.86rem' }}>
                <span>Pre-Tax Draft Subtotal:</span>
                <strong style={{ color: '#f8fafc', fontSize: '1.05rem' }}>
                  {formatCurrency(isDraft ? draftSubtotal : selectedQuote?.subtotal, currency)}
                </strong>
              </div>

              {selectedQuote && selectedQuote.status !== 'Draft' ? (
                <div style={{ fontSize: '0.82rem', color: '#94a3b8', marginTop: '0.4rem' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                    <span>GST / Total Tax (Frozen):</span>
                    <span>{formatCurrency(selectedQuote.totalTax ?? selectedQuote.taxAmount, currency)}</span>
                  </div>
                  <div style={{ display: 'flex', justifyContent: 'space-between', color: '#34d399', fontWeight: 700, marginTop: '0.25rem' }}>
                    <span>Activated Grand Total:</span>
                    <span>{formatCurrency(selectedQuote.amount ?? selectedQuote.grandTotal, currency)}</span>
                  </div>
                </div>
              ) : (
                <div style={{ fontSize: '0.78rem', color: '#94a3b8', marginTop: '0.5rem' }}>
                  GST and discounts are intentionally NOT calculated during Draft saving. Official tax totals are
                  calculated atomically upon Activation.
                </div>
              )}
            </div>
          </div>
        </div>

        {/* Service Line Items Table */}
        <div
          style={{
            backgroundColor: '#1e293b',
            border: '1px solid #334155',
            borderRadius: '8px',
            padding: '1.25rem',
            marginBottom: '1.25rem'
          }}
        >
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.9rem' }}>
            <div>
              <h3 style={{ margin: 0, fontSize: '1rem', color: '#f8fafc' }}>Catalogue Services</h3>
              <p style={{ margin: '0.2rem 0 0', fontSize: '0.78rem', color: '#94a3b8' }}>
                Only approved active Services from the Product & Service Catalogue can be quoted.
              </p>
            </div>
            {isEditable && (
              <button
                type="button"
                onClick={handleAddLineItem}
                style={{
                  display: 'inline-flex',
                  alignItems: 'center',
                  gap: '0.35rem',
                  padding: '0.45rem 0.85rem',
                  borderRadius: '6px',
                  border: 'none',
                  backgroundColor: '#0284c7',
                  color: 'white',
                  fontWeight: 600,
                  fontSize: '0.82rem',
                  cursor: 'pointer'
                }}
              >
                <Plus size={14} />
                Add Service
              </button>
            )}
          </div>

          <div style={{ overflowX: 'auto' }}>
            <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.84rem' }}>
              <thead>
                <tr style={{ backgroundColor: '#0f172a', borderBottom: '1px solid #334155', color: '#94a3b8', textAlign: 'left' }}>
                  <th style={{ padding: '0.65rem 0.75rem', width: '48px' }}>Sr.</th>
                  <th style={{ padding: '0.65rem 0.75rem', minWidth: '240px' }}>Service</th>
                  <th style={{ padding: '0.65rem 0.75rem', width: '100px' }}>Qty</th>
                  <th style={{ padding: '0.65rem 0.75rem', width: '120px' }}>Unit Price</th>
                  <th style={{ padding: '0.65rem 0.75rem', minWidth: '180px' }}>Item Notes</th>
                  <th style={{ padding: '0.65rem 0.75rem', width: '130px', textAlign: 'right' }}>Pre-Tax Amount</th>
                  {isEditable && <th style={{ padding: '0.65rem 0.75rem', width: '50px' }}></th>}
                </tr>
              </thead>
              <tbody>
                {items.length === 0 ? (
                  <tr>
                    <td colSpan={isEditable ? 7 : 6} style={{ padding: '1.5rem', textAlign: 'center', color: '#94a3b8' }}>
                      No services added yet. Click &ldquo;Add Service&rdquo; to begin.
                    </td>
                  </tr>
                ) : (
                  items.map((it, idx) => (
                    <tr key={idx} style={{ borderBottom: '1px solid #334155' }}>
                      <td style={{ padding: '0.6rem 0.75rem', color: '#94a3b8' }}>{idx + 1}</td>
                      <td style={{ padding: '0.6rem 0.75rem' }}>
                        {isEditable ? (
                          <select
                            value={it.serviceId}
                            onChange={(e) => handleServiceChange(idx, e.target.value)}
                            style={{
                              width: '100%',
                              padding: '0.45rem',
                              borderRadius: '6px',
                              backgroundColor: '#0f172a',
                              border: '1px solid #334155',
                              color: '#f8fafc'
                            }}
                          >
                            <option value="">Select service...</option>
                            {services.map((s) => (
                              <option key={s.id} value={String(s.id)}>
                                {s.serviceCode || s.code ? `[${s.serviceCode || s.code}] ` : ''}
                                {s.name}
                              </option>
                            ))}
                          </select>
                        ) : (
                          <span style={{ color: '#f8fafc', fontWeight: 600 }}>
                            {it.serviceCode ? `[${it.serviceCode}] ` : ''}
                            {it.name}
                          </span>
                        )}
                      </td>
                      <td style={{ padding: '0.6rem 0.75rem' }}>
                        <input
                          type="number"
                          step="0.01"
                          min="0.01"
                          disabled={!isEditable}
                          value={it.quantity}
                          onChange={(e) =>
                            setItems((prev) =>
                              prev.map((r, i) => (i === idx ? { ...r, quantity: e.target.value } : r))
                            )
                          }
                          style={{
                            width: '100%',
                            padding: '0.45rem',
                            borderRadius: '6px',
                            backgroundColor: '#0f172a',
                            border: '1px solid #334155',
                            color: '#f8fafc'
                          }}
                        />
                      </td>
                      <td style={{ padding: '0.6rem 0.75rem' }}>
                        <input
                          type="number"
                          step="0.01"
                          min="0"
                          disabled={!isEditable}
                          value={it.unitPrice}
                          onChange={(e) =>
                            setItems((prev) =>
                              prev.map((r, i) => (i === idx ? { ...r, unitPrice: e.target.value } : r))
                            )
                          }
                          style={{
                            width: '100%',
                            padding: '0.45rem',
                            borderRadius: '6px',
                            backgroundColor: '#0f172a',
                            border: '1px solid #334155',
                            color: '#f8fafc'
                          }}
                        />
                      </td>
                      <td style={{ padding: '0.6rem 0.75rem' }}>
                        <input
                          type="text"
                          disabled={!isEditable}
                          value={it.notes}
                          onChange={(e) =>
                            setItems((prev) =>
                              prev.map((r, i) => (i === idx ? { ...r, notes: e.target.value } : r))
                            )
                          }
                          placeholder="Optional notes"
                          style={{
                            width: '100%',
                            padding: '0.45rem',
                            borderRadius: '6px',
                            backgroundColor: '#0f172a',
                            border: '1px solid #334155',
                            color: '#f8fafc'
                          }}
                        />
                      </td>
                      <td style={{ padding: '0.6rem 0.75rem', textAlign: 'right', fontWeight: 700, color: '#f8fafc' }}>
                        {formatCurrency(Number(it.quantity || 0) * Number(it.unitPrice || 0), currency)}
                      </td>
                      {isEditable && (
                        <td style={{ padding: '0.6rem 0.75rem', textAlign: 'center' }}>
                          <button
                            type="button"
                            onClick={() => handleRemoveItem(idx)}
                            style={{ background: 'none', border: 'none', color: '#ef4444', cursor: 'pointer' }}
                          >
                            <Trash2 size={15} />
                          </button>
                        </td>
                      )}
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>

          {isEditable && (
            <div style={{ display: 'flex', justifyContent: 'flex-end', marginTop: '1rem' }}>
              <button
                type="submit"
                disabled={saving}
                style={{
                  display: 'inline-flex',
                  alignItems: 'center',
                  gap: '0.45rem',
                  padding: '0.65rem 1.35rem',
                  borderRadius: '6px',
                  border: 'none',
                  backgroundColor: '#0284c7',
                  color: 'white',
                  fontWeight: 700,
                  cursor: saving ? 'not-allowed' : 'pointer'
                }}
              >
                <Save size={16} />
                {saving ? 'Saving Draft...' : isCreateMode ? 'Create Draft V1' : 'Save Draft Changes'}
              </button>
            </div>
          )}
        </div>
      </form>

      {/* ActivationConfirmModal */}
      {showActivateModal && (
        <div
          style={{
            position: 'fixed',
            inset: 0,
            backgroundColor: 'rgba(2, 6, 23, 0.82)',
            zIndex: 9999,
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            padding: '1rem'
          }}
        >
          <div
            style={{
              width: '100%',
              maxWidth: '540px',
              backgroundColor: '#1e293b',
              border: '1px solid #334155',
              borderRadius: '10px',
              padding: '1.5rem',
              color: '#f8fafc'
            }}
          >
            <h3 style={{ margin: '0 0 0.4rem', fontSize: '1.15rem' }}>
              Activate Quotation {selectedQuote?.quotationNumber} {formatVersion(selectedQuote?.version)}
            </h3>
            <p style={{ margin: '0 0 1rem', fontSize: '0.84rem', color: '#94a3b8' }}>
              Activating locks this version permanently, snapshots the selected Account address, calculates official GST via
              tax master configuration, and issues a new Proforma Invoice.
            </p>

            {currency && currency.toUpperCase() !== 'INR' && (
              <div
                style={{
                  marginBottom: '0.9rem',
                  padding: '0.7rem 0.85rem',
                  backgroundColor: 'rgba(14, 165, 233, 0.12)',
                  border: '1px solid rgba(56, 189, 248, 0.4)',
                  borderRadius: '6px',
                  color: '#bae6fd',
                  fontSize: '0.82rem'
                }}
              >
                <strong>Foreign Currency Tax Note ({currency}):</strong> Foreign currency quotations are NOT automatically
                tax-exempt. Choose <strong>EXEMPT</strong> only if zero-rated export applies, or keep the applicable GST
                configuration.
              </div>
            )}

            {actError && (
              <div
                style={{
                  marginBottom: '0.9rem',
                  padding: '0.7rem 0.85rem',
                  backgroundColor: 'rgba(239, 68, 68, 0.14)',
                  border: '1px solid rgba(239, 68, 68, 0.45)',
                  borderRadius: '6px',
                  color: '#fca5a5',
                  fontSize: '0.83rem'
                }}
              >
                {actError}
              </div>
            )}

            <div style={{ display: 'grid', gap: '0.85rem' }}>
              <div>
                <label style={{ display: 'block', fontSize: '0.8rem', color: '#94a3b8', marginBottom: '0.25rem' }}>
                  Tax Regime *
                </label>
                <select
                  value={actTaxType}
                  onChange={(e) => {
                    setActTaxType(e.target.value);
                    setActTaxConfigId('');
                  }}
                  style={{
                    width: '100%',
                    padding: '0.55rem',
                    borderRadius: '6px',
                    backgroundColor: '#0f172a',
                    border: '1px solid #334155',
                    color: '#f8fafc'
                  }}
                >
                  <option value="INTRA_STATE">Intra-State (CGST + SGST)</option>
                  <option value="INTER_STATE">Inter-State (IGST)</option>
                  <option value="EXEMPT">Tax Exempt (0%)</option>
                </select>
              </div>

              <div>
                <label style={{ display: 'block', fontSize: '0.8rem', color: '#94a3b8', marginBottom: '0.25rem' }}>
                  Tax Configuration {taxConfigs.length > 1 ? '(Select to resolve multiple active configs)' : '(Optional / Default)'}
                </label>
                <select
                  value={actTaxConfigId}
                  onChange={(e) => setActTaxConfigId(e.target.value)}
                  style={{
                    width: '100%',
                    padding: '0.55rem',
                    borderRadius: '6px',
                    backgroundColor: '#0f172a',
                    border: '1px solid #334155',
                    color: '#f8fafc'
                  }}
                >
                  <option value="">Auto-resolve default active tax configuration</option>
                  {taxConfigs
                    .filter((tc) => {
                      const t = String(tc.taxType || '').trim().toUpperCase();
                      return !t || t === actTaxType || t === 'GST';
                    })
                    .map((tc) => (
                      <option key={tc.id} value={String(tc.id)}>
                        {formatTaxConfigOption(tc)}
                      </option>
                    ))}
                </select>
              </div>

              {/* Optional Per-Line Activation Discounts (UQ-02) */}
              {(() => {
                const actItems = Array.isArray(selectedQuote?.items) && selectedQuote.items.length > 0 ? selectedQuote.items : items;
                const totalGross = actItems.reduce(
                  (sum, it) => sum + Math.round(Number(it.quantity || 0) * Number(it.unitPrice || 0) * 100) / 100,
                  0
                );
                const totalDisc = actItems.reduce((sum, it, idx) => {
                  const sr = Number(it.srNo || idx + 1);
                  const dKey = it.id ? String(it.id) : `sr-${sr}`;
                  const v = Number(actDiscounts[dKey] || 0);
                  return sum + (Number.isNaN(v) || v < 0 ? 0 : Math.round(v * 100) / 100);
                }, 0);
                const taxablePreview = Math.max(0, totalGross - totalDisc);
                return (
                  <div
                    style={{
                      backgroundColor: '#0f172a',
                      border: '1px solid #334155',
                      borderRadius: '6px',
                      padding: '0.75rem'
                    }}
                  >
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.5rem' }}>
                      <span style={{ fontSize: '0.8rem', fontWeight: 700, color: '#cbd5e1' }}>
                        Optional Line Discounts ({currency})
                      </span>
                      <span style={{ fontSize: '0.75rem', color: '#94a3b8' }}>
                        Taxable Subtotal Preview: <strong style={{ color: '#34d399' }}>{formatCurrency(taxablePreview, currency)}</strong>
                      </span>
                    </div>
                    <div style={{ maxHeight: '150px', overflowY: 'auto', display: 'grid', gap: '0.45rem' }}>
                      {actItems.map((it, idx) => {
                        const sr = Number(it.srNo || idx + 1);
                        const dKey = it.id ? String(it.id) : `sr-${sr}`;
                        const grossLine = Math.round(Number(it.quantity || 0) * Number(it.unitPrice || 0) * 100) / 100;
                        return (
                          <div
                            key={dKey}
                            style={{
                              display: 'grid',
                              gridTemplateColumns: '1fr auto 110px',
                              gap: '0.5rem',
                              alignItems: 'center',
                              fontSize: '0.78rem'
                            }}
                          >
                            <div style={{ color: '#e2e8f0', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                              #{sr} {it.itemName || it.name || 'Service'}
                            </div>
                            <span style={{ color: '#94a3b8', whiteSpace: 'nowrap' }}>
                              Gross: {formatCurrency(grossLine, currency)}
                            </span>
                            <input
                              type="number"
                              min="0"
                              max={grossLine}
                              step="0.01"
                              placeholder="0.00"
                              value={actDiscounts[dKey] ?? ''}
                              onChange={(e) =>
                                setActDiscounts((prev) => ({
                                  ...prev,
                                  [dKey]: e.target.value,
                                }))
                              }
                              style={{
                                width: '100%',
                                padding: '0.35rem 0.45rem',
                                borderRadius: '4px',
                                backgroundColor: '#1e293b',
                                border: '1px solid #334155',
                                color: '#f8fafc',
                                textAlign: 'right',
                                fontSize: '0.78rem'
                              }}
                            />
                          </div>
                        );
                      })}
                    </div>
                  </div>
                );
              })()}

              <div>
                <label style={{ display: 'block', fontSize: '0.8rem', color: '#94a3b8', marginBottom: '0.25rem' }}>
                  Proforma Invoice Date
                </label>
                <input
                  type="date"
                  value={actPiDate}
                  onChange={(e) => setActPiDate(e.target.value)}
                  style={{
                    width: '100%',
                    padding: '0.55rem',
                    borderRadius: '6px',
                    backgroundColor: '#0f172a',
                    border: '1px solid #334155',
                    color: '#f8fafc'
                  }}
                />
              </div>

              <div>
                <label style={{ display: 'block', fontSize: '0.8rem', color: '#94a3b8', marginBottom: '0.25rem' }}>
                  PI Issuance Notes
                </label>
                <input
                  type="text"
                  value={actNotes}
                  onChange={(e) => setActNotes(e.target.value)}
                  placeholder="Optional invoice remarks"
                  style={{
                    width: '100%',
                    padding: '0.55rem',
                    borderRadius: '6px',
                    backgroundColor: '#0f172a',
                    border: '1px solid #334155',
                    color: '#f8fafc'
                  }}
                />
              </div>

              {gstinMismatchPrompt && (
                <label
                  style={{
                    display: 'flex',
                    alignItems: 'flex-start',
                    gap: '0.5rem',
                    padding: '0.7rem',
                    backgroundColor: 'rgba(245, 158, 11, 0.12)',
                    border: '1px solid rgba(245, 158, 11, 0.45)',
                    borderRadius: '6px',
                    fontSize: '0.82rem',
                    color: '#fde68a',
                    cursor: 'pointer'
                  }}
                >
                  <input
                    type="checkbox"
                    checked={confirmStateMismatch}
                    onChange={(e) => setConfirmStateMismatch(e.target.checked)}
                    style={{ marginTop: '2px' }}
                  />
                  <span>
                    Confirm GSTIN state override ({gstinMismatchPrompt.message || 'GSTIN state differs from selected tax regime'}).
                  </span>
                </label>
              )}
            </div>

            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.65rem', marginTop: '1.25rem' }}>
              <button
                type="button"
                onClick={() => setShowActivateModal(false)}
                style={{
                  padding: '0.55rem 1rem',
                  borderRadius: '6px',
                  border: '1px solid #334155',
                  backgroundColor: '#0f172a',
                  color: '#cbd5e1',
                  cursor: 'pointer'
                }}
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={activating || (Boolean(gstinMismatchPrompt) && !confirmStateMismatch)}
                onClick={() => submitActivation(confirmStateMismatch)}
                style={{
                  padding: '0.55rem 1.15rem',
                  borderRadius: '6px',
                  border: 'none',
                  backgroundColor: '#10b981',
                  color: 'white',
                  fontWeight: 700,
                  cursor: activating ? 'not-allowed' : 'pointer'
                }}
              >
                {activating ? 'Activating...' : 'Confirm Activation'}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* ActiveConflictModal (409 ACTIVE_QUOTATION_EXISTS) */}
      {conflictDetail && (
        <div
          style={{
            position: 'fixed',
            inset: 0,
            backgroundColor: 'rgba(2, 6, 23, 0.85)',
            zIndex: 10000,
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            padding: '1rem'
          }}
        >
          <div
            style={{
              width: '100%',
              maxWidth: '540px',
              backgroundColor: '#1e293b',
              border: '1px solid #f59e0b',
              borderRadius: '10px',
              padding: '1.5rem',
              color: '#f8fafc'
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.55rem', marginBottom: '0.65rem', color: '#fbbf24' }}>
              <AlertTriangle size={20} />
              <h3 style={{ margin: 0, fontSize: '1.1rem' }}>Active Commercial Record Conflict</h3>
            </div>

            <p style={{ fontSize: '0.86rem', color: '#cbd5e1', lineHeight: 1.5 }}>
              {conflictDetail.message}
            </p>

            <div
              style={{
                backgroundColor: '#0f172a',
                border: '1px solid #334155',
                borderRadius: '6px',
                padding: '0.85rem',
                fontSize: '0.83rem',
                marginBottom: '1rem',
                color: '#cbd5e1'
              }}
            >
              {conflictDetail.activeQuotationNumber && (
                <div>
                  Active Quotation: <strong>{conflictDetail.activeQuotationNumber} {formatVersion(conflictDetail.activeVersion)}</strong>
                </div>
              )}
              {conflictDetail.activePiNumber && (
                <div>
                  Active Proforma Invoice: <strong>{conflictDetail.activePiNumber}</strong> (
                  {conflictDetail.activePiLifecycleOrigin || 'QUOTATION'})
                </div>
              )}
            </div>

            {conflictDetail.resolutionMode === 'DEACTIVATE_QUOTATION' && conflictDetail.activeQuotationId ? (
              <>
                <label style={{ display: 'block', fontSize: '0.8rem', color: '#94a3b8', marginBottom: '0.3rem' }}>
                  Deactivation Reason for {conflictDetail.activeQuotationNumber} {formatVersion(conflictDetail.activeVersion)} (Optional)
                </label>
                <input
                  type="text"
                  value={conflictReason}
                  onChange={(e) => setConflictReason(e.target.value)}
                  placeholder='Optional (defaults to "Deactivated by user")'
                  style={{
                    width: '100%',
                    padding: '0.55rem',
                    borderRadius: '6px',
                    backgroundColor: '#0f172a',
                    border: '1px solid #334155',
                    color: '#f8fafc',
                    marginBottom: '1rem'
                  }}
                />
                <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.65rem' }}>
                  <button
                    type="button"
                    onClick={() => setConflictDetail(null)}
                    style={{
                      padding: '0.5rem 1rem',
                      borderRadius: '6px',
                      border: '1px solid #334155',
                      backgroundColor: '#0f172a',
                      color: '#cbd5e1',
                      cursor: 'pointer'
                    }}
                  >
                    Cancel
                  </button>
                  <button
                    type="button"
                    disabled={resolvingConflict}
                    onClick={handleResolveConflictDeactivateQuotation}
                    style={{
                      padding: '0.5rem 1.1rem',
                      borderRadius: '6px',
                      border: 'none',
                      backgroundColor: '#f59e0b',
                      color: '#0f172a',
                      fontWeight: 700,
                      cursor: 'pointer'
                    }}
                  >
                    {resolvingConflict ? 'Deactivating & Activating...' : 'Deactivate Prior Quote & Activate This Version'}
                  </button>
                </div>
              </>
            ) : (
              <>
                <div
                  style={{
                    padding: '0.75rem',
                    backgroundColor: 'rgba(239, 68, 68, 0.1)',
                    border: '1px solid rgba(239, 68, 68, 0.35)',
                    borderRadius: '6px',
                    color: '#fca5a5',
                    fontSize: '0.83rem',
                    marginBottom: '1rem',
                    display: 'flex',
                    alignItems: 'flex-start',
                    gap: '0.5rem'
                  }}
                >
                  <ShieldAlert size={16} style={{ flexShrink: 0, marginTop: '2px' }} />
                  <span>
                    An orphaned/legacy Active PI exists without an owning active quotation. It cannot be deactivated via
                    quotation deactivation; a <strong>CRM_ADMIN</strong> must reconcile-deactivate it first.
                  </span>
                </div>

                {isExplicitCrmAdmin && conflictDetail.activePiId && (
                  <div style={{ marginBottom: '1rem' }}>
                    <label style={{ display: 'block', fontSize: '0.8rem', color: '#94a3b8', marginBottom: '0.3rem' }}>
                      CRM Admin Reconciliation Reason *
                    </label>
                    <input
                      type="text"
                      value={conflictReason}
                      onChange={(e) => setConflictReason(e.target.value)}
                      placeholder="Reason for closing orphaned active PI"
                      style={{
                        width: '100%',
                        padding: '0.55rem',
                        borderRadius: '6px',
                        backgroundColor: '#0f172a',
                        border: '1px solid #334155',
                        color: '#f8fafc'
                      }}
                    />
                  </div>
                )}

                <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.65rem' }}>
                  <button
                    type="button"
                    onClick={() => setConflictDetail(null)}
                    style={{
                      padding: '0.5rem 1rem',
                      borderRadius: '6px',
                      border: '1px solid #334155',
                      backgroundColor: '#0f172a',
                      color: '#cbd5e1',
                      cursor: 'pointer'
                    }}
                  >
                    Close
                  </button>
                  {conflictDetail.activePiId && (
                    <button
                      type="button"
                      onClick={() => navigate(`/crm/proforma-invoices/${conflictDetail.activePiId}`)}
                      style={{
                        display: 'inline-flex',
                        alignItems: 'center',
                        gap: '0.35rem',
                        padding: '0.5rem 0.9rem',
                        borderRadius: '6px',
                        border: '1px solid #38bdf8',
                        backgroundColor: 'transparent',
                        color: '#38bdf8',
                        cursor: 'pointer'
                      }}
                    >
                      <ExternalLink size={14} />
                      Inspect PI
                    </button>
                  )}
                  {isExplicitCrmAdmin && conflictDetail.activePiId && (
                    <button
                      type="button"
                      disabled={resolvingConflict}
                      onClick={handleResolveOrphanedPiAdmin}
                      style={{
                        padding: '0.5rem 1rem',
                        borderRadius: '6px',
                        border: 'none',
                        backgroundColor: '#ef4444',
                        color: 'white',
                        fontWeight: 700,
                        cursor: 'pointer'
                      }}
                    >
                      {resolvingConflict ? 'Reconciling...' : 'Reconcile Orphaned PI & Activate'}
                    </button>
                  )}
                </div>
              </>
            )}
          </div>
        </div>
      )}

      {/* Explicit Deactivate Modal */}
      {showDeactivateModal && (
        <div
          style={{
            position: 'fixed',
            inset: 0,
            backgroundColor: 'rgba(2, 6, 23, 0.82)',
            zIndex: 9999,
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            padding: '1rem'
          }}
        >
          <div
            style={{
              width: '100%',
              maxWidth: '460px',
              backgroundColor: '#1e293b',
              border: '1px solid #334155',
              borderRadius: '10px',
              padding: '1.5rem',
              color: '#f8fafc'
            }}
          >
            <h3 style={{ margin: '0 0 0.5rem' }}>
              Deactivate Quotation {selectedQuote?.quotationNumber} {formatVersion(selectedQuote?.version)}
            </h3>
            <p style={{ margin: '0 0 0.9rem', fontSize: '0.84rem', color: '#94a3b8' }}>
              Deactivating marks this quotation Inactive and marks any associated Active Proforma Invoice as Superseded
              (Issued) in history.
            </p>
            <label style={{ display: 'block', fontSize: '0.8rem', color: '#94a3b8', marginBottom: '0.3rem' }}>
              Reason (Optional)
            </label>
            <input
              type="text"
              value={deactivateReason}
              onChange={(e) => setDeactivateReason(e.target.value)}
              placeholder='Optional (defaults to "Deactivated by user")'
              style={{
                width: '100%',
                padding: '0.55rem',
                borderRadius: '6px',
                backgroundColor: '#0f172a',
                border: '1px solid #334155',
                color: '#f8fafc',
                marginBottom: '1rem'
              }}
            />
            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.65rem' }}>
              <button
                type="button"
                onClick={() => setShowDeactivateModal(false)}
                style={{
                  padding: '0.5rem 1rem',
                  borderRadius: '6px',
                  border: '1px solid #334155',
                  backgroundColor: '#0f172a',
                  color: '#cbd5e1',
                  cursor: 'pointer'
                }}
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={deactivating}
                onClick={handleDeactivateCurrentQuote}
                style={{
                  padding: '0.5rem 1rem',
                  borderRadius: '6px',
                  border: 'none',
                  backgroundColor: '#ef4444',
                  color: 'white',
                  fontWeight: 700,
                  cursor: deactivating ? 'not-allowed' : 'pointer'
                }}
              >
                {deactivating ? 'Deactivating...' : 'Confirm Deactivation'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
