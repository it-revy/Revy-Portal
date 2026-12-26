import React, { useState, useEffect, useMemo } from 'react';
import { useParams, useNavigate, useSearchParams } from 'react-router-dom';
import { ArrowLeft, Save, Plus, Trash2, AlertCircle, CheckCircle2, FileCheck } from 'lucide-react';
import quotationService from '../../../services/quotationService';
import crmService from '../../../services/crmService';
import { PageHeader, Button } from '../../../components/ui';

export default function QuotationDetailPage() {
  const { id } = useParams();
  const isNew = !id || id === 'new';
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const preselectedOppId = searchParams.get('opportunityId') || '';

  const [loading, setLoading] = useState(!isNew);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(null);
  const [successMsg, setSuccessMsg] = useState(null);

  const [opportunities, setOpportunities] = useState([]);
  const [accounts, setAccounts] = useState([]);
  const [priceLists, setPriceLists] = useState([]);

  const [quotationCode, setQuotationCode] = useState('');
  const [opportunityId, setOpportunityId] = useState('');
  const [accountId, setAccountId] = useState('');
  const [priceListId, setPriceListId] = useState('');
  const [currency, setCurrency] = useState('INR');
  const [notes, setNotes] = useState('');
  const [items, setItems] = useState([]);

  // Load lookup options (Opportunities, Accounts, Active Price Lists)
  useEffect(() => {
    async function loadLookups() {
      try {
        const [oppRes, accRes, plRes] = await Promise.allSettled([
          crmService.getOpportunities({ limit: 100 }),
          crmService.getAccounts({ limit: 100 }),
          quotationService.listPriceLists(true),
        ]);
        if (oppRes.status === 'fulfilled' && oppRes.value.data?.success) {
          setOpportunities(oppRes.value.data.opportunities || []);
        }
        if (accRes.status === 'fulfilled' && accRes.value.data?.success) {
          setAccounts(accRes.value.data.accounts || []);
        }
        if (plRes.status === 'fulfilled' && plRes.value.data?.success) {
          setPriceLists(plRes.value.data.price_lists || []);
        }
      } catch (err) {
        console.error('Failed to load quotation lookups:', err);
      }
    }
    loadLookups();
  }, []);

  // Pre-populate Opportunity, Account, and Account Currency when launched via + New Quote
  useEffect(() => {
    if (!isNew || !preselectedOppId) return;
    let cancelled = false;
    async function preloadOpportunityContext() {
      try {
        const res = await crmService.getOpportunity(preselectedOppId);
        const opp = res.data?.opportunity;
        if (!opp || cancelled) return;
        setOpportunities((prev) => (prev.some((o) => o.id === opp.id) ? prev : [opp, ...prev]));
        setOpportunityId(opp.id);
        const linkedAccId = opp.account?.id || opp.accountId || '';
        setAccountId(linkedAccId);
        const inheritedCurr = (opp.account?.currency || opp.currency || 'INR').toUpperCase();
        setCurrency(inheritedCurr);
        if (opp.priceListId) {
          setPriceListId(opp.priceListId);
        }
      } catch (err) {
        console.error('Failed to preload Opportunity context:', err);
      }
    }
    preloadOpportunityContext();
    return () => {
      cancelled = true;
    };
  }, [isNew, preselectedOppId]);

  // Load existing quotation when editing/viewing
  useEffect(() => {
    if (isNew) return;
    async function fetchQuotation() {
      setLoading(true);
      setError(null);
      try {
        const res = await quotationService.getQuotation(id);
        const q = res.data?.quotation;
        if (!q) throw new Error('Quotation not found.');
        setQuotationCode(q.quotation_id || '');
        setOpportunityId(q.opportunity_id || '');
        setAccountId(q.account_id || '');
        setPriceListId(q.price_list_id || '');
        setCurrency(q.currency || 'INR');
        setNotes(q.notes || '');
        setItems(
          (q.items || []).map((it) => ({
            service_id: it.service_id,
            service_name: it.service_name,
            description: it.description || '',
            quantity: Number(it.quantity || 1),
            rate: Number(it.rate || 0),
          }))
        );
      } catch (err) {
        setError(err.response?.data?.detail || err.message || 'Failed to load quotation.');
      } finally {
        setLoading(false);
      }
    }
    fetchQuotation();
  }, [id, isNew]);

  const selectedOpportunity = useMemo(
    () => opportunities.find((o) => o.id === opportunityId) || null,
    [opportunities, opportunityId]
  );

  const selectedPriceList = useMemo(
    () => priceLists.find((pl) => pl.id === priceListId) || null,
    [priceLists, priceListId]
  );

  const availablePriceListServices = useMemo(() => {
    if (!selectedPriceList) return [];
    return (selectedPriceList.items || []).filter((it) => it.is_active);
  }, [selectedPriceList]);

  const handleOpportunityChange = (nextOppId) => {
    setOpportunityId(nextOppId);
    const opp = opportunities.find((o) => o.id === nextOppId);
    if (opp) {
      if (opp.account?.id || opp.accountId || opp.account_id) {
        setAccountId(opp.account?.id || opp.accountId || opp.account_id);
      }
      const inheritedCurr = (opp.account?.currency || opp.currency || 'INR').toUpperCase();
      setCurrency(inheritedCurr);
    }
  };

  const compatiblePriceLists = useMemo(() => {
    if (!currency) return priceLists;
    return priceLists.filter((pl) => !pl.currency || pl.currency.toUpperCase() === currency.toUpperCase());
  }, [priceLists, currency]);

  useEffect(() => {
    if (isNew && !priceListId && compatiblePriceLists.length > 0) {
      setPriceListId(compatiblePriceLists[0].id);
    }
  }, [isNew, priceListId, compatiblePriceLists]);

  const handlePriceListChange = (nextPlId) => {
    setPriceListId(nextPlId);
    const pl = priceLists.find((p) => p.id === nextPlId);
    if (pl) {
      if (!preselectedOppId && !selectedOpportunity?.account?.currency && !selectedOpportunity?.currency) {
        setCurrency(pl.currency || 'INR');
      }
      // Update rates for any existing items present in the new price list
      const plMap = new Map((pl.items || []).map((it) => [it.service_id, it]));
      setItems((prev) =>
        prev
          .filter((row) => !row.service_id || plMap.has(row.service_id))
          .map((row) => {
            const match = plMap.get(row.service_id);
            return match ? { ...row, rate: Number(match.rate || 0) } : row;
          })
      );
    }
  };

  const handleAddItem = () => {
    setItems((prev) => [
      ...prev,
      { service_id: '', service_name: '', description: '', quantity: 1, rate: 0 },
    ]);
  };

  const handleSelectService = (index, serviceId) => {
    const plItem = availablePriceListServices.find((s) => s.service_id === serviceId);
    setItems((prev) =>
      prev.map((row, i) => {
        if (i !== index) return row;
        if (!plItem) {
          return { ...row, service_id: '', service_name: '', description: '', rate: 0 };
        }
        return {
          ...row,
          service_id: plItem.service_id,
          service_name: plItem.service_name || '',
          description: plItem.service_description || '',
          rate: Number(plItem.rate || 0),
        };
      })
    );
  };

  const handleItemFieldChange = (index, field, value) => {
    setItems((prev) =>
      prev.map((row, i) => (i === index ? { ...row, [field]: value } : row))
    );
  };

  const handleRemoveItem = (index) => {
    setItems((prev) => prev.filter((_, i) => i !== index));
  };

  const grandTotal = useMemo(
    () => items.reduce((sum, it) => sum + Number(it.quantity || 0) * Number(it.rate || 0), 0),
    [items]
  );

  const handleSave = async (e) => {
    e.preventDefault();
    if (!opportunityId) {
      setError('Please select an Opportunity reference.');
      return;
    }
    if (!priceListId) {
      setError('Please select a Price List.');
      return;
    }
    const validItems = items.filter((it) => it.service_id);
    if (validItems.length === 0) {
      setError('Please add at least one service item from the selected Price List.');
      return;
    }

    setSaving(true);
    setError(null);
    setSuccessMsg(null);

    try {
      const payload = {
        opportunity_id: opportunityId,
        account_id: accountId || null,
        price_list_id: priceListId,
        notes: notes.trim() || null,
        items: validItems.map((it, idx) => ({
          service_id: it.service_id,
          description: it.description,
          quantity: Number(it.quantity || 1),
          rate: Number(it.rate || 0),
          sort_order: idx,
        })),
      };

      if (isNew) {
        const res = await quotationService.createQuotation(payload);
        const created = res.data?.quotation;
        setSuccessMsg(`Quotation ${created?.quotation_id || ''} created.`);
        if (preselectedOppId) {
          navigate(`/crm/opportunities/${preselectedOppId}?tab=quotations`, { replace: true });
        } else if (created?.id) {
          navigate(`/crm/quotations/${created.id}`, { replace: true });
        }
      } else {
        const res = await quotationService.updateQuotation(id, payload);
        const updated = res.data?.quotation;
        setQuotationCode(updated?.quotation_id || quotationCode);
        setSuccessMsg('Quotation saved.');
      }
    } catch (err) {
      setError(err.response?.data?.detail || err.message || 'Failed to save quotation.');
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return (
      <div style={{ padding: '3rem', textAlign: 'center', color: 'var(--text-secondary)' }}>
        Loading Quotation...
      </div>
    );
  }

  return (
    <div className="page-body" style={{ maxWidth: '1150px' }}>
      <PageHeader
        title={isNew ? 'New Quotation' : `Quotation ${quotationCode}`}
        subtitle="Independent quotation record with Price List-driven service pricing"
        icon={FileCheck}
        breadcrumbs={[
          { label: 'CRM', to: '/crm/dashboard' },
          { label: 'Quotations', to: '/crm/quotations' },
          { label: isNew ? 'New' : quotationCode || 'Details' },
        ]}
        actions={
          <div style={{ display: 'flex', gap: '0.5rem' }}>
            {preselectedOppId || opportunityId ? (
              <Button
                variant="secondary"
                onClick={() => navigate(`/crm/opportunities/${preselectedOppId || opportunityId}?tab=quotations`)}
                icon={ArrowLeft}
              >
                Back to Opportunity
              </Button>
            ) : (
              <Button variant="secondary" onClick={() => navigate('/crm/quotations')} icon={ArrowLeft}>
                Back to Quotations
              </Button>
            )}
            <Button variant="primary" onClick={handleSave} disabled={saving} icon={Save}>
              {saving ? 'Saving...' : 'Save Quotation'}
            </Button>
          </div>
        }
      />

      {error && (
        <div style={{
          padding: '0.85rem 1.25rem',
          background: 'var(--danger-bg)',
          border: '1px solid var(--danger-border)',
          borderRadius: '8px',
          color: 'var(--danger-text)',
          marginBottom: '1rem',
          display: 'flex',
          alignItems: 'center',
          gap: '0.5rem',
        }}>
          <AlertCircle size={18} />
          <span>{error}</span>
        </div>
      )}

      {successMsg && (
        <div style={{
          padding: '0.85rem 1.25rem',
          background: 'var(--success-bg)',
          border: '1px solid var(--success-border)',
          borderRadius: '8px',
          color: 'var(--success-text)',
          marginBottom: '1rem',
          display: 'flex',
          alignItems: 'center',
          gap: '0.5rem',
        }}>
          <CheckCircle2 size={18} />
          <span>{successMsg}</span>
        </div>
      )}

      <form onSubmit={handleSave} style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
        {/* 1. Quotation Information, Opportunity & Account Reference, Price List Selection */}
        <div className="glass-panel" style={{ padding: '1.5rem', borderRadius: '10px' }}>
          <h2 style={{ fontSize: '1.1rem', fontWeight: 600, marginBottom: '1rem' }}>
            Quotation Information
          </h2>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))', gap: '1rem' }}>
            <div>
              <label className="form-label" style={{ display: 'block', fontWeight: 600, marginBottom: '0.35rem' }}>
                Quotation ID
              </label>
              <input
                type="text"
                className="form-control"
                value={isNew ? 'Auto-generated on save' : quotationCode}
                readOnly
                disabled
                style={{ background: '#f8fafc', cursor: 'not-allowed', fontWeight: 600 }}
              />
            </div>

            <div>
              <label className="form-label" style={{ display: 'block', fontWeight: 600, marginBottom: '0.35rem' }}>
                Opportunity Reference *
              </label>
              <select
                className="form-control"
                value={opportunityId}
                onChange={(e) => handleOpportunityChange(e.target.value)}
                disabled={Boolean(isNew && preselectedOppId)}
                required
              >
                <option value="">-- Select Opportunity --</option>
                {opportunities.map((opp) => (
                  <option key={opp.id} value={opp.id}>
                    {opp.opportunityId} — {opp.name}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="form-label" style={{ display: 'block', fontWeight: 600, marginBottom: '0.35rem' }}>
                Account Reference
              </label>
              <select
                className="form-control"
                value={accountId}
                onChange={(e) => setAccountId(e.target.value)}
                disabled={Boolean(isNew && preselectedOppId)}
              >
                <option value="">
                  {selectedOpportunity?.accountName ? `From Opportunity: ${selectedOpportunity.accountName}` : '-- None Selected --'}
                </option>
                {accounts.map((acc) => (
                  <option key={acc.id} value={acc.id}>
                    {acc.name} ({acc.accountId})
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="form-label" style={{ display: 'block', fontWeight: 600, marginBottom: '0.35rem' }}>
                Price List *
              </label>
              <select
                className="form-control"
                value={priceListId}
                onChange={(e) => handlePriceListChange(e.target.value)}
                disabled={Boolean(isNew && preselectedOppId && selectedOpportunity?.priceListId)}
                required
              >
                <option value="">-- Select Price List --</option>
                {compatiblePriceLists.map((pl) => (
                  <option key={pl.id} value={pl.id}>
                    {pl.name} ({pl.currency})
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="form-label" style={{ display: 'block', fontWeight: 600, marginBottom: '0.35rem' }}>
                Currency
              </label>
              <input
                type="text"
                className="form-control"
                value={currency}
                readOnly
                disabled
                style={{ background: '#f8fafc', cursor: 'not-allowed' }}
              />
            </div>
          </div>

          <div style={{ marginTop: '1rem' }}>
            <label className="form-label" style={{ display: 'block', fontWeight: 600, marginBottom: '0.35rem' }}>
              Notes
            </label>
            <textarea
              className="form-control"
              rows={2}
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="Optional quotation notes..."
            />
          </div>
        </div>

        {/* 2. Quotation Items Grid */}
        <div className="glass-panel" style={{ padding: '1.5rem', borderRadius: '10px' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem' }}>
            <div>
              <h2 style={{ fontSize: '1.1rem', fontWeight: 600, margin: 0 }}>Items</h2>
              <p style={{ fontSize: '0.825rem', color: 'var(--text-secondary)', margin: '0.2rem 0 0' }}>
                Select services from the chosen Price List. Total Amount = Quantity × Rate.
              </p>
            </div>
            <Button
              type="button"
              variant="secondary"
              onClick={handleAddItem}
              disabled={!priceListId}
              icon={Plus}
            >
              Add Item
            </Button>
          </div>

          {!priceListId ? (
            <div style={{ padding: '2rem', textAlign: 'center', color: 'var(--text-muted)', border: '1px dashed var(--border-color)', borderRadius: '8px' }}>
              Select a Price List above to view and add services.
            </div>
          ) : (
            <div className="crm-table-container">
              <table className="crm-table">
                <thead>
                  <tr>
                    <th style={{ minWidth: '220px' }}>Service Name</th>
                    <th style={{ minWidth: '240px' }}>Description</th>
                    <th style={{ width: '110px' }}>Quantity</th>
                    <th style={{ width: '130px' }}>Rate ({currency})</th>
                    <th style={{ width: '150px' }}>Total Amount ({currency})</th>
                    <th style={{ width: '70px' }}></th>
                  </tr>
                </thead>
                <tbody>
                  {items.length === 0 ? (
                    <tr>
                      <td colSpan={6} style={{ textAlign: 'center', padding: '2rem', color: 'var(--text-muted)' }}>
                        No items added yet. Click &quot;Add Item&quot; to select a service.
                      </td>
                    </tr>
                  ) : (
                    items.map((item, index) => {
                      const lineTotal = Number(item.quantity || 0) * Number(item.rate || 0);
                      return (
                        <tr key={index}>
                          <td>
                            <select
                              className="form-control"
                              value={item.service_id}
                              onChange={(e) => handleSelectService(index, e.target.value)}
                              required
                            >
                              <option value="">-- Select Service --</option>
                              {availablePriceListServices.map((s) => (
                                <option key={s.service_id} value={s.service_id}>
                                  {s.service_code ? `${s.service_code} — ` : ''}{s.service_name}
                                </option>
                              ))}
                            </select>
                          </td>
                          <td>
                            <input
                              type="text"
                              className="form-control"
                              value={item.description}
                              onChange={(e) => handleItemFieldChange(index, 'description', e.target.value)}
                              placeholder="Service description"
                            />
                          </td>
                          <td>
                            <input
                              type="number"
                              min="0.01"
                              step="0.01"
                              className="form-control"
                              value={item.quantity}
                              onChange={(e) => handleItemFieldChange(index, 'quantity', e.target.value)}
                              required
                            />
                          </td>
                          <td>
                            <input
                              type="number"
                              className="form-control"
                              value={item.rate}
                              readOnly
                              disabled
                              style={{ background: '#f8fafc', cursor: 'not-allowed' }}
                            />
                          </td>
                          <td style={{ fontWeight: 700, whiteSpace: 'nowrap' }}>
                            {currency} {lineTotal.toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                          </td>
                          <td>
                            <button
                              type="button"
                              onClick={() => handleRemoveItem(index)}
                              className="crm-btn crm-btn-secondary crm-btn-sm"
                              title="Remove item"
                            >
                              <Trash2 size={14} />
                            </button>
                          </td>
                        </tr>
                      );
                    })
                  )}
                </tbody>
              </table>
            </div>
          )}

          <div style={{ display: 'flex', justifyContent: 'flex-end', marginTop: '1rem', fontSize: '1.05rem', fontWeight: 700 }}>
            Total Amount: {currency} {grandTotal.toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
          </div>
        </div>
      </form>
    </div>
  );
}
