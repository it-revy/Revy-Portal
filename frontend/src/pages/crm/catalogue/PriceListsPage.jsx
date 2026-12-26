import React, { useState, useEffect, useCallback } from 'react';
import { Tags, Plus, Save, Trash2, AlertCircle, CheckCircle2, RefreshCw } from 'lucide-react';
import quotationService from '../../../services/quotationService';
import catalogueService from '../../../services/catalogueService';
import crmService from '../../../services/crmService';
import { PageHeader, Button } from '../../../components/ui';

export default function PriceListsPage() {
  const [priceLists, setPriceLists] = useState([]);
  const [services, setServices] = useState([]);
  const [currencies, setCurrencies] = useState([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(null);
  const [successMsg, setSuccessMsg] = useState(null);

  const [editingId, setEditingId] = useState(null);
  const [priceListCode, setPriceListCode] = useState('');
  const [name, setName] = useState('');
  const [startDate, setStartDate] = useState('');
  const [endDate, setEndDate] = useState('');
  const [currency, setCurrency] = useState('INR');
  const [isActive, setIsActive] = useState(true);
  const [createdAt, setCreatedAt] = useState('');
  const [createdByName, setCreatedByName] = useState('');
  const [items, setItems] = useState([]);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [plRes, svcRes, currRes] = await Promise.allSettled([
        quotationService.listPriceLists(false),
        catalogueService.getServices({ limit: 500 }),
        crmService.getCurrencies(true),
      ]);
      if (plRes.status === 'fulfilled') {
        setPriceLists(plRes.value.data?.price_lists || []);
      }
      if (svcRes.status === 'fulfilled') {
        const rawSvcs = svcRes.value.data?.services || svcRes.value.data?.items || [];
        setServices(rawSvcs.filter((s) => s && !s.isDeleted && !s.is_deleted));
      }
      if (currRes.status === 'fulfilled') {
        const currList = currRes.value.data?.currencies || [];
        setCurrencies(currList.filter((c) => c.isActive !== false && c.is_active !== false));
      }
    } catch (err) {
      setError(err.response?.data?.detail || err.message || 'Failed to load price lists.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const resetForm = () => {
    setEditingId(null);
    setPriceListCode('');
    setName('');
    setStartDate('');
    setEndDate('');
    setCurrency(currencies[0]?.code || 'INR');
    setIsActive(true);
    setCreatedAt('');
    setCreatedByName('');
    setItems([]);
  };

  const handleEdit = (pl) => {
    setEditingId(pl.id);
    setPriceListCode(pl.price_list_id || '');
    setName(pl.name || '');
    setStartDate(pl.start_date || '');
    setEndDate(pl.end_date || '');
    setCurrency(pl.currency || 'INR');
    setIsActive(Boolean(pl.is_active));
    setCreatedAt(pl.created_at ? new Date(pl.created_at).toLocaleDateString() : '');
    setCreatedByName(pl.created_by_name || '');
    setItems(
      (pl.items || []).map((it) => ({
        service_id: it.service_id,
        service_code: it.service_code || '',
        service_name: it.service_name || '',
        billing_unit: it.billing_unit || '',
        rate: Number(it.rate || 0),
        description: it.description || '',
        is_active: Boolean(it.is_active),
      }))
    );
    setError(null);
    setSuccessMsg(null);
  };

  const handleAddRow = () => {
    setItems((prev) => [
      ...prev,
      { service_id: '', service_code: '', service_name: '', billing_unit: '', rate: 0, description: '', is_active: true },
    ]);
  };

  const handleRowChange = (idx, field, val) => {
    setItems((prev) =>
      prev.map((row, i) => {
        if (i !== idx) return row;
        if (field === 'service_id') {
          const svc = services.find((s) => s.id === val);
          return {
            ...row,
            service_id: val,
            service_code: svc ? (svc.serviceCode || svc.service_code || '') : '',
            service_name: svc ? (svc.name || '') : '',
            billing_unit: svc ? (svc.billingUnitName || svc.billing_unit_name || svc.billingUnit?.name || '') : '',
            rate: svc ? Number(svc.standardPrice ?? svc.standard_price ?? 0) : row.rate,
            description: svc && !row.description ? (svc.description || '') : row.description,
          };
        }
        return { ...row, [field]: val };
      })
    );
  };

  const handleRemoveRow = (idx) => {
    setItems((prev) => prev.filter((_, i) => i !== idx));
  };

  const handleSave = async (e) => {
    e.preventDefault();
    if (!name.trim()) {
      setError('Price List Name is required.');
      return;
    }
    if (startDate && endDate && endDate < startDate) {
      setError('End Date cannot be earlier than Start Date.');
      return;
    }
    const validItems = items.filter((it) => it.service_id);
    const seenIds = new Set();
    for (const it of validItems) {
      if (seenIds.has(it.service_id)) {
        setError('Duplicate service entries are not allowed within the same Price List.');
        return;
      }
      seenIds.add(it.service_id);
    }

    setSaving(true);
    setError(null);
    setSuccessMsg(null);
    try {
      const selectedCurr = currencies.find((c) => c.code === currency);
      const payload = {
        name: name.trim(),
        start_date: startDate || null,
        end_date: endDate || null,
        currency_id: selectedCurr?.id || null,
        currency,
        is_active: isActive,
        items: validItems.map((it) => ({
          service_id: it.service_id,
          rate: Number(it.rate || 0),
          description: it.description?.trim() || null,
          is_active: Boolean(it.is_active),
        })),
      };
      if (editingId) {
        await quotationService.updatePriceList(editingId, payload);
        setSuccessMsg('Price List updated.');
      } else {
        await quotationService.createPriceList(payload);
        setSuccessMsg('Price List created.');
      }
      resetForm();
      await loadData();
    } catch (err) {
      setError(err.response?.data?.detail || err.message || 'Failed to save price list.');
    } finally {
      setSaving(false);
    }
  };

  const activeCurrencyObj = currencies.find((c) => c.code === currency);
  const currSymbol = activeCurrencyObj?.symbol || ({ INR: '₹', USD: '$', EUR: '€', GBP: '£' }[currency] || currency);

  return (
    <div className="page-body">
      <PageHeader
        title="Price Lists"
        subtitle="Manage time-based Price Lists and service-specific pricing from Service Master"
        icon={Tags}
        actions={
          <div style={{ display: 'flex', gap: '0.5rem' }}>
            <Button variant="secondary" onClick={loadData} disabled={loading} icon={RefreshCw}>
              Refresh
            </Button>
            <Button variant="primary" onClick={resetForm} icon={Plus}>
              New Price List
            </Button>
          </div>
        }
      />

      {error && (
        <div style={{ padding: '0.85rem 1.25rem', background: 'var(--danger-bg)', border: '1px solid var(--danger-border)', borderRadius: '8px', color: 'var(--danger-text)', marginBottom: '1rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <AlertCircle size={18} />
          <span>{error}</span>
        </div>
      )}

      {successMsg && (
        <div style={{ padding: '0.85rem 1.25rem', background: 'var(--success-bg)', border: '1px solid var(--success-border)', borderRadius: '8px', color: 'var(--success-text)', marginBottom: '1rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <CheckCircle2 size={18} />
          <span>{successMsg}</span>
        </div>
      )}

      <div style={{ display: 'grid', gridTemplateColumns: 'minmax(320px, 1fr) minmax(520px, 1.6fr)', gap: '1.25rem', alignItems: 'start' }}>
        {/* Left: Existing Price Lists */}
        <div className="crm-table-card">
          <div className="crm-table-container">
            <table className="crm-table">
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Name</th>
                  <th>Validity Period</th>
                  <th>Currency</th>
                  <th>Services</th>
                  <th>Status</th>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                {priceLists.length === 0 ? (
                  <tr>
                    <td colSpan={7} style={{ textAlign: 'center', padding: '2rem', color: 'var(--text-muted)' }}>
                      {loading ? 'Loading price lists...' : 'No price lists created yet.'}
                    </td>
                  </tr>
                ) : (
                  priceLists.map((pl) => (
                    <tr key={pl.id}>
                      <td style={{ fontFamily: 'monospace', fontSize: '0.8rem', whiteSpace: 'nowrap' }}>
                        {pl.price_list_id || '—'}
                      </td>
                      <td style={{ fontWeight: 600 }}>{pl.name}</td>
                      <td style={{ fontSize: '0.8rem', whiteSpace: 'nowrap', color: 'var(--text-secondary)' }}>
                        {pl.start_date || pl.end_date
                          ? `${pl.start_date || '—'} to ${pl.end_date || '—'}`
                          : 'Always Valid'}
                      </td>
                      <td>{pl.currency}{pl.currency_symbol ? ` (${pl.currency_symbol})` : ''}</td>
                      <td>{(pl.items || []).length}</td>
                      <td>
                        <span className={`status-badge ${pl.is_active ? 'success' : 'absent'}`}>
                          {pl.is_active ? 'Active' : 'Inactive'}
                        </span>
                      </td>
                      <td>
                        <button
                          type="button"
                          onClick={() => handleEdit(pl)}
                          className="crm-btn crm-btn-secondary crm-btn-sm"
                        >
                          Edit
                        </button>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>

        {/* Right: Create / Edit Price List */}
        <form onSubmit={handleSave} className="glass-panel" style={{ padding: '1.5rem', borderRadius: '10px' }}>
          <h2 style={{ fontSize: '1.1rem', fontWeight: 600, marginBottom: '1rem' }}>
            {editingId ? `Edit Price List ${priceListCode ? `(${priceListCode})` : ''}` : 'Create Price List'}
          </h2>

          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))', gap: '0.75rem', marginBottom: '0.85rem' }}>
            <div>
              <label className="form-label" style={{ display: 'block', fontWeight: 600, marginBottom: '0.35rem' }}>
                Price List ID
              </label>
              <input
                type="text"
                className="form-control"
                value={editingId ? (priceListCode || '—') : 'Auto-generated on save'}
                readOnly
                disabled
                style={{ background: '#f8fafc', cursor: 'not-allowed', fontWeight: 600 }}
              />
            </div>
            <div>
              <label className="form-label" style={{ display: 'block', fontWeight: 600, marginBottom: '0.35rem' }}>
                Price List Name *
              </label>
              <input
                type="text"
                className="form-control"
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="e.g. FY 2026-27"
                required
              />
            </div>
            <div>
              <label className="form-label" style={{ display: 'block', fontWeight: 600, marginBottom: '0.35rem' }}>
                Currency *
              </label>
              <select className="form-control" value={currency} onChange={(e) => setCurrency(e.target.value)}>
                {(currencies.length > 0 ? currencies : [{ code: 'INR', name: 'Indian Rupee', symbol: '₹' }]).map((c) => (
                  <option key={c.code} value={c.code}>
                    {c.code} {c.symbol ? `(${c.symbol})` : ''} — {c.name || c.code}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))', gap: '0.75rem', marginBottom: '0.85rem' }}>
            <div>
              <label className="form-label" style={{ display: 'block', fontWeight: 600, marginBottom: '0.35rem' }}>
                Start Date
              </label>
              <input
                type="date"
                className="form-control"
                value={startDate}
                onChange={(e) => setStartDate(e.target.value)}
              />
            </div>
            <div>
              <label className="form-label" style={{ display: 'block', fontWeight: 600, marginBottom: '0.35rem' }}>
                End Date
              </label>
              <input
                type="date"
                className="form-control"
                value={endDate}
                onChange={(e) => setEndDate(e.target.value)}
              />
            </div>
            <div style={{ display: 'flex', alignItems: 'flex-end', paddingBottom: '0.45rem' }}>
              <label style={{ display: 'inline-flex', alignItems: 'center', gap: '0.4rem', fontSize: '0.875rem', fontWeight: 600 }}>
                <input type="checkbox" checked={isActive} onChange={(e) => setIsActive(e.target.checked)} />
                Active
              </label>
            </div>
          </div>

          {editingId && (createdAt || createdByName) && (
            <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)', marginBottom: '0.85rem' }}>
              {createdAt && <span>Created: {createdAt}</span>}
              {createdAt && createdByName && <span> • </span>}
              {createdByName && <span>Created By: {createdByName}</span>}
            </div>
          )}

          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.75rem' }}>
            <strong style={{ fontSize: '0.9rem' }}>Associated Services & Pricing</strong>
            <Button type="button" variant="secondary" size="sm" onClick={handleAddRow} icon={Plus}>
              Add Service
            </Button>
          </div>

          <div className="crm-table-container" style={{ marginBottom: '1rem' }}>
            <table className="crm-table">
              <thead>
                <tr>
                  <th>Service</th>
                  <th>Code</th>
                  <th>Unit</th>
                  <th style={{ width: '130px' }}>Unit Price ({currSymbol})</th>
                  <th>Description</th>
                  <th style={{ width: '50px' }}></th>
                </tr>
              </thead>
              <tbody>
                {items.length === 0 ? (
                  <tr>
                    <td colSpan={6} style={{ textAlign: 'center', padding: '1.5rem', color: 'var(--text-muted)' }}>
                      No services added to this price list.
                    </td>
                  </tr>
                ) : (
                  items.map((row, idx) => (
                    <tr key={idx}>
                      <td>
                        <select
                          className="form-control"
                          value={row.service_id}
                          onChange={(e) => handleRowChange(idx, 'service_id', e.target.value)}
                          required
                        >
                          <option value="">-- Select Service --</option>
                          {services.map((svc) => (
                            <option key={svc.id} value={svc.id}>
                              {svc.serviceCode || svc.service_code} — {svc.name}
                            </option>
                          ))}
                        </select>
                      </td>
                      <td style={{ fontFamily: 'monospace', fontSize: '0.8rem', whiteSpace: 'nowrap' }}>
                        {row.service_code || '—'}
                      </td>
                      <td style={{ fontSize: '0.82rem', whiteSpace: 'nowrap' }}>
                        {row.billing_unit || '—'}
                      </td>
                      <td>
                        <input
                          type="number"
                          min="0"
                          step="0.01"
                          className="form-control"
                          value={row.rate}
                          onChange={(e) => handleRowChange(idx, 'rate', e.target.value)}
                          required
                        />
                      </td>
                      <td>
                        <input
                          type="text"
                          className="form-control"
                          value={row.description || ''}
                          onChange={(e) => handleRowChange(idx, 'description', e.target.value)}
                          placeholder="Optional..."
                        />
                      </td>
                      <td>
                        <button
                          type="button"
                          onClick={() => handleRemoveRow(idx)}
                          className="crm-btn crm-btn-secondary crm-btn-sm"
                          title="Remove service"
                        >
                          <Trash2 size={14} />
                        </button>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>

          <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.5rem' }}>
            {editingId && (
              <Button type="button" variant="secondary" onClick={resetForm}>
                Cancel
              </Button>
            )}
            <Button type="submit" variant="primary" disabled={saving} icon={Save}>
              {saving ? 'Saving...' : editingId ? 'Update Price List' : 'Save Price List'}
            </Button>
          </div>
        </form>
      </div>
    </div>
  );
}
