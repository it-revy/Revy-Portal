import React, { useState, useEffect, useCallback } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { FileCheck, Plus, RefreshCw, AlertCircle, Search } from 'lucide-react';
import quotationService from '../../../services/quotationService';
import { useAuth } from '../../../context/AuthContext';
import { PageHeader, Button, SearchInput, Pagination } from '../../../components/ui';

export default function QuotationsListPage({ initialQuotations = null } = {}) {
  const navigate = useNavigate();
  const { hasPermission, isGlobalAdmin } = useAuth();
  const globalAdmin = typeof isGlobalAdmin === 'function' ? isGlobalAdmin() : Boolean(isGlobalAdmin);
  const canWrite = globalAdmin || hasPermission('crm.quotation.write') || hasPermission('*');

  const [quotations, setQuotations] = useState(initialQuotations || []);
  const [totalCount, setTotalCount] = useState(Array.isArray(initialQuotations) ? initialQuotations.length : 0);
  const [search, setSearch] = useState('');
  const [page, setPage] = useState(1);
  const pageSize = 20;
  const [loading, setLoading] = useState(!Array.isArray(initialQuotations));
  const [error, setError] = useState(null);

  const fetchQuotations = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await quotationService.listQuotations({
        search: search.trim() || undefined,
        limit: pageSize,
        offset: (page - 1) * pageSize,
      });
      if (res.data?.success) {
        setQuotations(res.data.quotations || []);
        setTotalCount(res.data.total ?? (res.data.quotations || []).length);
      } else {
        setQuotations([]);
        setTotalCount(0);
      }
    } catch (err) {
      setError(err.response?.data?.detail || err.message || 'Failed to load quotations.');
    } finally {
      setLoading(false);
    }
  }, [search, page]);

  useEffect(() => {
    fetchQuotations();
  }, [fetchQuotations]);

  const handleSearchSubmit = (e) => {
    e.preventDefault();
    setPage(1);
    fetchQuotations();
  };

  const totalPages = Math.ceil(totalCount / pageSize) || 1;

  return (
    <div className="page-body">
      <PageHeader
        title="Quotations"
        subtitle="Independent quotation records linked to Opportunities, Accounts, and Price Lists"
        icon={FileCheck}
        actions={
          <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
            <Button
              variant="secondary"
              onClick={fetchQuotations}
              disabled={loading}
              icon={RefreshCw}
            >
              Refresh
            </Button>
            {canWrite && (
              <Button
                variant="primary"
                onClick={() => navigate('/crm/quotations/new')}
                icon={Plus}
              >
                New Quotation
              </Button>
            )}
          </div>
        }
      />

      <div className="glass-panel" style={{ padding: '1rem', borderRadius: '8px', marginBottom: '1.25rem' }}>
        <form onSubmit={handleSearchSubmit} style={{ display: 'flex', gap: '0.5rem', maxWidth: '480px' }}>
          <div style={{ flex: 1 }}>
            <SearchInput
              placeholder="Search by Quotation ID, Title, Opportunity, Account..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              onClear={() => {
                setSearch('');
                setPage(1);
              }}
            />
          </div>
          <Button type="submit" variant="secondary" icon={Search}>
            Search
          </Button>
        </form>
      </div>

      {error && (
        <div style={{
          padding: '0.85rem 1.25rem',
          background: 'var(--danger-bg)',
          border: '1px solid var(--danger-border)',
          borderRadius: '8px',
          color: 'var(--danger-text)',
          marginBottom: '1.25rem',
          display: 'flex',
          alignItems: 'center',
          gap: '0.65rem',
        }}>
          <AlertCircle size={18} />
          <span>{error}</span>
        </div>
      )}

      <div className="crm-table-card">
        <div className="crm-table-container">
          <table className="crm-table">
            <thead>
              <tr>
                <th>Quotation ID</th>
                <th>Title</th>
                <th>Opportunity</th>
                <th>Account</th>
                <th>Price List</th>
                <th>Items</th>
                <th>Total Amount</th>
                <th className="sticky-actions-col">Actions</th>
              </tr>
            </thead>
            <tbody>
              {quotations.length === 0 ? (
                <tr>
                  <td colSpan={8} style={{ textAlign: 'center', padding: '3.5rem 1rem', color: 'var(--text-muted)' }}>
                    {loading ? 'Loading quotations...' : 'No quotations found. Create a new quotation to get started.'}
                  </td>
                </tr>
              ) : (
                quotations.map((q) => (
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
                    <td>
                      {q.opportunity_code ? `${q.opportunity_code} — ${q.opportunity_name || ''}` : (q.opportunity_name || '—')}
                    </td>
                    <td>{q.account_name || '—'}</td>
                    <td>{q.price_list_name || '—'}</td>
                    <td>{(q.items || []).length}</td>
                    <td style={{ whiteSpace: 'nowrap', fontWeight: 600 }}>
                      {q.currency || 'INR'} {Number(q.total_amount || 0).toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                    </td>
                    <td className="sticky-actions-col">
                      <Link
                        to={`/crm/quotations/${q.id}`}
                        className="crm-btn crm-btn-secondary crm-btn-sm"
                        style={{ textDecoration: 'none' }}
                      >
                        Open
                      </Link>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
        <Pagination
          currentPage={page}
          totalPages={totalPages}
          totalItems={totalCount}
          pageSize={pageSize}
          onPageChange={(newPage) => setPage(newPage)}
        />
      </div>
    </div>
  );
}
