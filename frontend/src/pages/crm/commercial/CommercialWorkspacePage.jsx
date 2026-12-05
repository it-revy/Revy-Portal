import React, { useState, useEffect, useCallback } from 'react';
import { useNavigate, useLocation, useSearchParams, Link } from 'react-router-dom';
import {
  FileText,
  Receipt,
  Eye,
  Edit,
  Printer,
  Plus,
  RefreshCw,
  ExternalLink,
  AlertCircle,
  Building2,
  Briefcase
} from 'lucide-react';
import { invoiceService } from '../../../services/invoiceService';
import { useAuth } from '../../../context/AuthContext';
import { PageHeader, StatusBadge, SearchInput, Pagination } from '../../../components/ui';

export default function CommercialWorkspacePage({ defaultTab = null, initialOpportunities = null }) {
  const navigate = useNavigate();
  const location = useLocation();
  const [searchParams, setSearchParams] = useSearchParams();
  const { hasPermission, isGlobalAdmin } = useAuth();

  const resolveInitialTab = () => {
    if (defaultTab) return defaultTab;
    const qp = searchParams.get('tab') || searchParams.get('view');
    if (qp === 'invoices') return 'invoices';
    if (location.pathname.includes('/invoices')) return 'invoices';
    return 'quotations';
  };

  const [activeTab, setActiveTab] = useState(resolveInitialTab);
  const [searchQuery, setSearchQuery] = useState(searchParams.get('search') || '');
  const [statusFilter, setStatusFilter] = useState(searchParams.get('status') || 'ALL');
  const [page, setPage] = useState(parseInt(searchParams.get('page') || '1', 10));
  const [pageSize, setPageSize] = useState(25);

  const [loading, setLoading] = useState(!Array.isArray(initialOpportunities));
  const [error, setError] = useState(null);
  const [opportunities, setOpportunities] = useState(initialOpportunities || []);
  const [totalCount, setTotalCount] = useState(Array.isArray(initialOpportunities) ? initialOpportunities.length : 0);

  const globalAdmin = typeof isGlobalAdmin === 'function' ? isGlobalAdmin() : Boolean(isGlobalAdmin);
  const canWriteQuotation = globalAdmin || hasPermission('crm.quotation.write') || hasPermission('*');

  const fetchOpportunities = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await invoiceService.getCommercialOpportunities({
        tab: activeTab,
        search: searchQuery || undefined,
        status: statusFilter !== 'ALL' ? statusFilter : undefined,
        page,
        pageSize,
      });
      if (res.data?.success) {
        setOpportunities(res.data.opportunities || []);
        setTotalCount(res.data.total ?? (res.data.opportunities || []).length);
      } else {
        setOpportunities([]);
        setTotalCount(0);
      }
    } catch (err) {
      setError(err.response?.data?.detail || err.message || 'Failed to load commercial opportunities.');
    } finally {
      setLoading(false);
    }
  }, [activeTab, searchQuery, statusFilter, page, pageSize]);

  useEffect(() => {
    fetchOpportunities();
  }, [fetchOpportunities]);

  useEffect(() => {
    if (defaultTab) {
      setActiveTab((prev) => (prev !== defaultTab ? defaultTab : prev));
    }
  }, [defaultTab]);

  const handleTabChange = (nextTab) => {
    setActiveTab(nextTab);
    setStatusFilter('ALL');
    setPage(1);
    setSearchParams({ tab: nextTab, ...(searchQuery ? { search: searchQuery } : {}) });
  };

  const handleOpenPiPrint = async (piId) => {
    try {
      const res = await invoiceService.getProformaInvoiceHtml(piId);
      invoiceService.openPreviewInNewTab(res.data);
    } catch (err) {
      setError(err.response?.data?.detail || err.message || 'Failed to open Proforma Invoice print preview.');
    }
  };

  const formatAmount = (amount, currency = 'INR') => {
    if (amount === null || amount === undefined) return '—';
    const num = Number(amount);
    if (Number.isNaN(num)) return '—';
    const symbols = { INR: '₹', USD: '$', EUR: '€', GBP: '£' };
    const sym = symbols[(currency || 'INR').toUpperCase()] || `${currency} `;
    return `${sym}${num.toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
  };

  return (
    <div style={{ padding: '1.5rem', maxWidth: '1400px', margin: '0 auto' }}>
      <PageHeader
        title="Commercial Workspace"
        subtitle="Manage opportunity quotations, activations, and read-only proforma invoice history"
        actions={
          <button
            onClick={fetchOpportunities}
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: '0.45rem',
              padding: '0.55rem 1rem',
              backgroundColor: '#1e293b',
              color: '#e2e8f0',
              border: '1px solid #334155',
              borderRadius: '6px',
              cursor: 'pointer',
              fontSize: '0.85rem',
              fontWeight: 600
            }}
          >
            <RefreshCw size={15} />
            Refresh
          </button>
        }
      />

      {!canWriteQuotation && (
        <div
          style={{
            marginBottom: '1rem',
            padding: '0.75rem 1rem',
            backgroundColor: 'rgba(14, 165, 233, 0.1)',
            border: '1px solid rgba(56, 189, 248, 0.35)',
            borderRadius: '8px',
            color: '#bae6fd',
            fontSize: '0.85rem',
            display: 'flex',
            alignItems: 'center',
            gap: '0.5rem'
          }}
        >
          <Eye size={16} />
          <span>Read-only commercial access active. You can inspect quotations and view/print Proforma Invoices.</span>
        </div>
      )}

      {/* Tabs + Filters */}
      <div
        style={{
          display: 'flex',
          flexWrap: 'wrap',
          justifyContent: 'space-between',
          alignItems: 'center',
          gap: '1rem',
          marginBottom: '1.25rem',
          backgroundColor: '#1e293b',
          padding: '0.9rem 1.1rem',
          borderRadius: '8px',
          border: '1px solid #334155'
        }}
      >
        <div style={{ display: 'flex', gap: '0.5rem' }}>
          <button
            type="button"
            onClick={() => handleTabChange('quotations')}
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: '0.45rem',
              padding: '0.55rem 1rem',
              borderRadius: '6px',
              border: activeTab === 'quotations' ? '1px solid #38bdf8' : '1px solid #334155',
              backgroundColor: activeTab === 'quotations' ? '#0284c7' : '#0f172a',
              color: '#ffffff',
              fontWeight: 600,
              fontSize: '0.85rem',
              cursor: 'pointer'
            }}
          >
            <FileText size={16} />
            Quotations
          </button>
          <button
            type="button"
            onClick={() => handleTabChange('invoices')}
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: '0.45rem',
              padding: '0.55rem 1rem',
              borderRadius: '6px',
              border: activeTab === 'invoices' ? '1px solid #38bdf8' : '1px solid #334155',
              backgroundColor: activeTab === 'invoices' ? '#0284c7' : '#0f172a',
              color: '#ffffff',
              fontWeight: 600,
              fontSize: '0.85rem',
              cursor: 'pointer'
            }}
          >
            <Receipt size={16} />
            Proforma Invoices
          </button>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', flexWrap: 'wrap' }}>
          <div style={{ minWidth: '260px' }}>
            <SearchInput
              value={searchQuery}
              onChange={(val) => {
                setSearchQuery(val);
                setPage(1);
              }}
              placeholder="Search opportunity, account, QT or PI number..."
            />
          </div>

          <select
            value={statusFilter}
            onChange={(e) => {
              setStatusFilter(e.target.value);
              setPage(1);
            }}
            style={{
              padding: '0.5rem 0.75rem',
              borderRadius: '6px',
              backgroundColor: '#0f172a',
              border: '1px solid #334155',
              color: '#e2e8f0',
              fontSize: '0.85rem'
            }}
          >
            <option value="ALL">All Statuses</option>
            {activeTab === 'quotations' ? (
              <>
                <option value="Draft">Draft</option>
                <option value="Activated">Activated</option>
              </>
            ) : (
              <>
                <option value="ACTIVE">Active PI</option>
                <option value="ISSUED">Issued (Superseded)</option>
              </>
            )}
          </select>
        </div>
      </div>

      {error && (
        <div
          style={{
            marginBottom: '1rem',
            padding: '0.85rem 1rem',
            backgroundColor: 'rgba(239, 68, 68, 0.12)',
            border: '1px solid rgba(239, 68, 68, 0.4)',
            borderRadius: '8px',
            color: '#fca5a5',
            display: 'flex',
            alignItems: 'center',
            gap: '0.5rem',
            fontSize: '0.88rem'
          }}
        >
          <AlertCircle size={16} />
          <span>{error}</span>
        </div>
      )}

      {/* Main Opportunity Table */}
      <div
        style={{
          backgroundColor: '#1e293b',
          borderRadius: '8px',
          border: '1px solid #334155',
          overflow: 'hidden'
        }}
      >
        <div style={{ overflowX: 'auto' }}>
          <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.86rem' }}>
            <thead>
              <tr style={{ backgroundColor: '#0f172a', borderBottom: '1px solid #334155', color: '#94a3b8', textAlign: 'left' }}>
                <th style={{ padding: '0.85rem 1rem' }}>Opportunity</th>
                <th style={{ padding: '0.85rem 1rem' }}>Account</th>
                <th style={{ padding: '0.85rem 1rem' }}>
                  {activeTab === 'quotations' ? 'Quotation Summary' : 'Proforma Invoice Summary'}
                </th>
                <th style={{ padding: '0.85rem 1rem' }}>Status</th>
                <th style={{ padding: '0.85rem 1rem', textAlign: 'right' }}>Amount</th>
                <th style={{ padding: '0.85rem 1rem', textAlign: 'right' }}>Actions</th>
              </tr>
            </thead>
            <tbody>
              {loading ? (
                <tr>
                  <td colSpan={6} style={{ padding: '2.5rem', textAlign: 'center', color: '#94a3b8' }}>
                    Loading commercial records...
                  </td>
                </tr>
              ) : opportunities.length === 0 ? (
                <tr>
                  <td colSpan={6} style={{ padding: '2.5rem', textAlign: 'center', color: '#94a3b8' }}>
                    No matching opportunities found.
                  </td>
                </tr>
              ) : (
                opportunities.map((opp) => {
                  const focusQuote = opp.activeQuotation || opp.latestQuotation;
                  const focusPi =
                    statusFilter === 'ISSUED'
                      ? opp.supersededPi || opp.latestPi
                      : opp.activePi || opp.latestPi;

                  return (
                    <tr key={opp.id} style={{ borderBottom: '1px solid #334155' }}>
                      <td style={{ padding: '0.9rem 1rem', verticalAlign: 'top' }}>
                        <div style={{ display: 'flex', alignItems: 'center', gap: '0.45rem', fontWeight: 700, color: '#f8fafc' }}>
                          <Briefcase size={14} color="#38bdf8" />
                          <Link
                            to={`/crm/opportunities/${opp.id}/edit`}
                            style={{ color: '#f8fafc', textDecoration: 'none' }}
                          >
                            {opp.name}
                          </Link>
                        </div>
                        <div style={{ fontSize: '0.76rem', color: '#94a3b8', marginTop: '0.2rem' }}>
                          {opp.opportunityId} • Stage: {opp.stage || 'N/A'}
                        </div>
                      </td>

                      <td style={{ padding: '0.9rem 1rem', verticalAlign: 'top', color: '#cbd5e1' }}>
                        <div style={{ display: 'flex', alignItems: 'center', gap: '0.35rem' }}>
                          <Building2 size={14} color="#94a3b8" />
                          <span>{opp.accountName || 'Unassigned'}</span>
                        </div>
                      </td>

                      <td style={{ padding: '0.9rem 1rem', verticalAlign: 'top' }}>
                        {activeTab === 'quotations' ? (
                          opp.quotationCount > 0 ? (
                            <div>
                              <div style={{ fontWeight: 600, color: '#38bdf8' }}>
                                {opp.quotationNumber || focusQuote?.quotationNumber}
                                {focusQuote?.version ? ` (${String(focusQuote.version).startsWith('V') ? focusQuote.version : `V${focusQuote.version}`})` : ''}
                              </div>
                              <div style={{ fontSize: '0.76rem', color: '#94a3b8', marginTop: '0.15rem' }}>
                                {opp.quotationCount} version{opp.quotationCount === 1 ? '' : 's'}
                                {focusQuote?.referenceName ? ` • ${focusQuote.referenceName}` : ''}
                              </div>
                            </div>
                          ) : (
                            <span style={{ color: '#94a3b8', fontStyle: 'italic' }}>No quotations yet</span>
                          )
                        ) : opp.piCount > 0 && focusPi ? (
                          <div>
                            <div style={{ fontWeight: 600, color: '#34d399' }}>{focusPi.piNumber}</div>
                            <div style={{ fontSize: '0.76rem', color: '#94a3b8', marginTop: '0.15rem' }}>
                              {opp.piCount} PI{opp.piCount === 1 ? '' : 's'}
                              {focusPi.quotationNumber ? ` • Quote ${focusPi.quotationNumber}` : ''}
                              {focusPi.quotationVersion ? ` ${String(focusPi.quotationVersion).startsWith('V') ? focusPi.quotationVersion : `V${focusPi.quotationVersion}`}` : ''}
                              {focusPi.lifecycleOrigin === 'LEGACY' ? ' • Legacy' : ''}
                            </div>
                          </div>
                        ) : (
                          <span style={{ color: '#94a3b8', fontStyle: 'italic' }}>No Proforma Invoice issued</span>
                        )}
                      </td>

                      <td style={{ padding: '0.9rem 1rem', verticalAlign: 'top' }}>
                        {activeTab === 'quotations' ? (
                          opp.activeQuotation ? (
                            <StatusBadge status="ACTIVE" label={`Activated ${String(opp.activeQuotation.version).startsWith('V') ? opp.activeQuotation.version : `V${opp.activeQuotation.version}`}`} />
                          ) : focusQuote ? (
                            <StatusBadge
                              status={focusQuote.status || 'Draft'}
                              variant={focusQuote.status === 'Deactivated' ? 'danger' : 'info'}
                            />
                          ) : (
                            <StatusBadge status="PENDING" label="Not Started" />
                          )
                        ) : focusPi ? (
                          <StatusBadge
                            status={focusPi.isActive ? 'ACTIVE' : 'ISSUED'}
                            label={focusPi.isActive ? 'Active PI' : 'Superseded (Issued)'}
                          />
                        ) : (
                          <StatusBadge status="PENDING" label="None" />
                        )}
                      </td>

                      <td style={{ padding: '0.9rem 1rem', verticalAlign: 'top', textAlign: 'right', fontWeight: 600, color: '#f8fafc' }}>
                        {activeTab === 'quotations'
                          ? focusQuote
                            ? formatAmount(focusQuote.amount ?? focusQuote.subtotal, focusQuote.currency || opp.currency)
                            : '—'
                          : focusPi
                            ? formatAmount(focusPi.grandTotal, focusPi.currency || opp.currency)
                            : '—'}
                      </td>

                      <td style={{ padding: '0.9rem 1rem', verticalAlign: 'top', textAlign: 'right' }}>
                        <div style={{ display: 'inline-flex', gap: '0.5rem', flexWrap: 'wrap', justifyContent: 'flex-end' }}>
                          {activeTab === 'quotations' ? (
                            opp.quotationCount === 0 ? (
                              canWriteQuotation ? (
                                <button
                                  type="button"
                                  onClick={() => navigate(`/crm/opportunities/${opp.id}/quotations`)}
                                  style={{
                                    display: 'inline-flex',
                                    alignItems: 'center',
                                    gap: '0.35rem',
                                    padding: '0.4rem 0.75rem',
                                    borderRadius: '6px',
                                    border: 'none',
                                    backgroundColor: '#0284c7',
                                    color: 'white',
                                    fontWeight: 600,
                                    fontSize: '0.8rem',
                                    cursor: 'pointer'
                                  }}
                                >
                                  <Plus size={14} />
                                  Create Draft Quotation
                                </button>
                              ) : (
                                <span style={{ color: '#64748b', fontSize: '0.78rem' }}>Read-only</span>
                              )
                            ) : (
                              <button
                                type="button"
                                onClick={() =>
                                  navigate(
                                    focusQuote?.id
                                      ? `/crm/quotations/${focusQuote.id}`
                                      : `/crm/opportunities/${opp.id}/quotations`
                                  )
                                }
                                style={{
                                  display: 'inline-flex',
                                  alignItems: 'center',
                                  gap: '0.35rem',
                                  padding: '0.4rem 0.75rem',
                                  borderRadius: '6px',
                                  border: '1px solid #334155',
                                  backgroundColor: '#0f172a',
                                  color: '#e2e8f0',
                                  fontWeight: 600,
                                  fontSize: '0.8rem',
                                  cursor: 'pointer'
                                }}
                              >
                                {canWriteQuotation && focusQuote?.status === 'Draft' ? <Edit size={14} /> : <Eye size={14} />}
                                {canWriteQuotation ? 'Open Quotations' : 'View Quotations'}
                              </button>
                            )
                          ) : (
                            focusPi && (
                              <>
                                <button
                                  type="button"
                                  onClick={() => navigate(`/crm/proforma-invoices/${focusPi.id}`)}
                                  style={{
                                    display: 'inline-flex',
                                    alignItems: 'center',
                                    gap: '0.35rem',
                                    padding: '0.4rem 0.75rem',
                                    borderRadius: '6px',
                                    border: '1px solid #334155',
                                    backgroundColor: '#0f172a',
                                    color: '#e2e8f0',
                                    fontWeight: 600,
                                    fontSize: '0.8rem',
                                    cursor: 'pointer'
                                  }}
                                >
                                  <Eye size={14} />
                                  View PI
                                </button>
                                <button
                                  type="button"
                                  onClick={() => handleOpenPiPrint(focusPi.id)}
                                  style={{
                                    display: 'inline-flex',
                                    alignItems: 'center',
                                    gap: '0.35rem',
                                    padding: '0.4rem 0.75rem',
                                    borderRadius: '6px',
                                    border: 'none',
                                    backgroundColor: '#0284c7',
                                    color: 'white',
                                    fontWeight: 600,
                                    fontSize: '0.8rem',
                                    cursor: 'pointer'
                                  }}
                                >
                                  <Printer size={14} />
                                  Print
                                </button>
                              </>
                            )
                          )}
                          <button
                            type="button"
                            onClick={() => navigate(`/crm/opportunities/${opp.id}/edit`)}
                            title="Open Opportunity Detail"
                            style={{
                              display: 'inline-flex',
                              alignItems: 'center',
                              padding: '0.4rem',
                              borderRadius: '6px',
                              border: '1px solid #334155',
                              backgroundColor: 'transparent',
                              color: '#94a3b8',
                              cursor: 'pointer'
                            }}
                          >
                            <ExternalLink size={14} />
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>

        <div style={{ padding: '0.75rem 1rem', borderTop: '1px solid #334155' }}>
          <Pagination
            page={page}
            pageSize={pageSize}
            total={totalCount}
            onPageChange={setPage}
            onPageSizeChange={(nextSize) => {
              setPageSize(nextSize);
              setPage(1);
            }}
          />
        </div>
      </div>
    </div>
  );
}
