import React, { useEffect, useMemo, useState } from 'react';
import { catalogueService } from '../../services/catalogueService';

/**
 * Searchable Currency Master lookup dropdown.
 * Loads active currencies dynamically from /crm/catalogue/currencies.
 */
export default function CurrencySelect({
  currencyId = '',
  currency = 'INR',
  onChange,
  disabled = false,
  className = 'form-select',
  showSearch = true,
  allowEmpty = false,
  emptyLabel = 'Select currency...',
}) {
  const [currencies, setCurrencies] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [search, setSearch] = useState('');

  useEffect(() => {
    let mounted = true;
    const loadCurrencies = async () => {
      setLoading(true);
      setError(null);
      try {
        const res = await catalogueService.getCurrencies({ includeInactive: false });
        if (!mounted) return;
        const list = res.data?.currencies || res.currencies || [];
        setCurrencies(Array.isArray(list) ? list : []);
      } catch (err) {
        if (!mounted) return;
        setError(err?.response?.data?.detail || 'Failed to load currencies');
        setCurrencies([]);
      } finally {
        if (mounted) setLoading(false);
      }
    };
    loadCurrencies();
    return () => {
      mounted = false;
    };
  }, []);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return currencies;
    return currencies.filter(
      (c) =>
        (c.code || '').toLowerCase().includes(q) ||
        (c.name || '').toLowerCase().includes(q) ||
        (c.symbol || '').toLowerCase().includes(q)
    );
  }, [currencies, search]);

  const resolvedValue = useMemo(() => {
    if (currencyId) {
      const byId = currencies.find((c) => c.id === currencyId);
      if (byId) return byId.id;
    }
    if (currency) {
      const byCode = currencies.find(
        (c) => (c.code || '').toUpperCase() === String(currency).trim().toUpperCase()
      );
      if (byCode) return byCode.id;
    }
    return currencyId || currency || '';
  }, [currencies, currencyId, currency]);

  const hasSelectedInFiltered = filtered.some((c) => c.id === resolvedValue);
  const selectedCurrencyObj = currencies.find((c) => c.id === resolvedValue);

  const handleSelectChange = (e) => {
    const val = e.target.value;
    if (!val) {
      onChange?.({ currencyId: '', currency: '' });
      return;
    }
    const matched = currencies.find((c) => c.id === val || c.code === val);
    if (matched) {
      onChange?.({ currencyId: matched.id, currency: matched.code });
    } else {
      onChange?.({ currencyId: '', currency: val });
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '0.35rem', width: '100%' }}>
      {showSearch && (
        <input
          type="text"
          className="form-input"
          placeholder="Search currency code or name..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          disabled={disabled || loading}
          aria-label="Search currency"
          style={{ width: '100%', fontSize: '0.82rem', padding: '0.35rem 0.6rem' }}
        />
      )}
      <select
        className={className}
        value={resolvedValue}
        onChange={handleSelectChange}
        disabled={disabled || loading}
        style={{ width: '100%' }}
      >
        {loading && <option value={resolvedValue}>Loading currencies...</option>}
        {!loading && allowEmpty && <option value="">{emptyLabel}</option>}
        {!loading && !hasSelectedInFiltered && selectedCurrencyObj && (
          <option value={selectedCurrencyObj.id}>
            {selectedCurrencyObj.code} — {selectedCurrencyObj.name} ({selectedCurrencyObj.symbol})
          </option>
        )}
        {!loading && !selectedCurrencyObj && currency && (
          <option value={currency}>{currency}</option>
        )}
        {!loading && filtered.length === 0 && (
          <option value="" disabled>
            {currencies.length === 0 ? 'No active currencies available' : 'No matching currencies'}
          </option>
        )}
        {!loading &&
          filtered.map((c) => (
            <option key={c.id} value={c.id}>
              {c.code} — {c.name} ({c.symbol})
            </option>
          ))}
      </select>
      {error && (
        <span style={{ fontSize: '0.75rem', color: 'var(--danger, #dc2626)' }}>
          {error}
        </span>
      )}
    </div>
  );
}
