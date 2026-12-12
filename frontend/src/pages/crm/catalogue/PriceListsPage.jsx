import React, { useState, useEffect, useCallback } from 'react';
import { Tags, Plus, Save, Trash2, AlertCircle, CheckCircle2, RefreshCw } from 'lucide-react';
import quotationService from '../../../services/quotationService';
import catalogueService from '../../../services/catalogueService';
import { PageHeader, Button } from '../../../components/ui';

const CURRENCIES = ['INR', 'USD', 'EUR', 'GBP'];

export default function PriceListsPage() {
  const [priceLists, setPriceLists] = useState([]);
  const [services, setServices] = useState([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(null);
  const [successMsg, setSuccessMsg] = useState(null);

  const [editingId, setEditingId] = useState(null);
  const [name, setName] = useState('');
  const [currency, setCurrency] = useState('INR');
  const [isActive, setIsActive] = useState(true);
  const [items, setItems] = useState([]);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [plRes, svcRes] = await Promise.all([
        quotationService.listPriceLists(false),
        catalogueService.getServices({ limit: 500 }),
      ]);
      setPriceLists(plRes.data?.price_lists || []);
      setServices(svcRes.data?.services || svcRes.data?.items || []);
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
    setName('');
    setCurrency('INR');
    setIsActive(true);
    setItems([]);
  };

  const handleEdit = (pl) => {
    setEditingId(pl.id);
    setName(pl.name || '');
    setCurrency(pl.currency || 'INR');
    setIsActive(Boolean(pl.is_active));
    setItems(
      (pl.items || []).map((it) => ({
        service_id: it.service_id,
        rate: Number(it.rate || 0),
        is_active: Boolean(it.is_active),
      }))
    );
    setError(null);
    setSuccessMsg(null);
  };

  const handleAddRow = () => {
    setItems((prev) => [...prev, { service_id: '', rate: 0, is_active: true }]);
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
            rate: svc ? Number(svc.standardPrice ?? svc.standard_price ?? 0) : row.rate,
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
    const validItems = items.filter((it) => it.service_id);
    setSaving(true);
    setError(null);
    setSuccessMsg(null);
    try {
      const payload = {
        name: name.trim(),
        currency,
        is_active: isActive,
        items: validItems.map((it) => ({
          service_id: it.service_id,
          rate: Number(it.rate || 0),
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

  return (
    <div className="page-body">
      <PageHeader
        title="Price Lists"
        subtitle="Manage CRM Price Lists and service-specific pricing from Service Master"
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

      <div style={{ display: 'grid', gridTemplateColumns: 'minmax(320px, 1fr) minmax(420px, 1.4fr)', gap: '1.25rem', alignItems: 'start' }}>
        {/* Left: Existing Price Lists */}
        <div className="crm-table-card">
          <div className="crm-table-container">
            <table className="crm-table">
              <thead>
                <tr>
                  <th>Name</th>
                  <th>Currency</th>
                  <th>Services</th>
                  <th>Status</th>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                {priceLists.length === 0 ? (
                  <tr>
                    <td colSpan={5} style={{ textAlign: 'center', padding: '2rem', color: 'var(--text-muted)' }}>
                      {loading ? 'Loading price lists...' : 'No price lists created yet.'}
                    </td>
                  </tr>
                ) : (
                  priceLists.map((pl) => (
                    <tr key={pl.id}>
                      <td style={{ fontWeight: 600 }}>{pl.name}</td>
                      <td>{pl.currency}</td>
                      <td>{(pl.items || []).length}</td>
                      <td>{pl.is_active ? 'Active' : 'Inactive'}</td>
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
            {editingId ? 'Edit Price List' : 'Create Price List'}
          </h2>

          <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr', gap: '0.75rem', marginBottom: '1rem' }}>
            <div>
              <label className="form-label" style={{ display: 'block', fontWeight: 600, marginBottom: '0.35rem' }}>
                Price List Name *
              </label>
              <input
                type="text"
                className="form-control"
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="e.g. Standard Domestic INR 2026"
                required
              />
            </div>
            <div>
              <label className="form-label" style={{ display: 'block', fontWeight: 600, marginBottom: '0.35rem' }}>
                Currency
              </label>
              <select className="form-control" value={currency} onChange={(e) => setCurrency(e.target.value)}>
                {CURRENCIES.map((c) => (
                  <option key={c} value={c}>{c}</option>
                ))}
              </select>
            </div>
          </div>

          <label style={{ display: 'inline-flex', alignItems: 'center', gap: '0.4rem', marginBottom: '1rem', fontSize: '0.875rem', fontWeight: 600 }}>
            <input type="checkbox" checked={isActive} onChange={(e) => setIsActive(e.target.checked)} />
            Active
          </label>

          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.75rem' }}>
            <strong style={{ fontSize: '0.9rem' }}>Associated Services & Rates</strong>
            <Button type="button" variant="secondary" onClick={handleAddRow} icon={Plus}>
              Add Service
            </Button>
          </div>

          <div className="crm-table-container" style={{ marginBottom: '1rem' }}>
            <table className="crm-table">
              <thead>
                <tr>
                  <th>Service</th>
                  <th style={{ width: '130px' }}>Rate ({currency})</th>
                  <th style={{ width: '60px' }}></th>
                </tr>
              </thead>
              <tbody>
                {items.length === 0 ? (
                  <tr>
                    <td colSpan={3} style={{ textAlign: 'center', padding: '1.5rem', color: 'var(--text-muted)' }}>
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
