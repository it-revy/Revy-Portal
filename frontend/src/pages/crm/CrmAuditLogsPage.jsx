import React, { useState, useEffect, useCallback } from 'react';
import {
  ShieldCheck,
  Download,
  RefreshCw,
  AlertCircle,
  Lock
} from 'lucide-react';
import { invoiceService } from '../../services/invoiceService';
import { useAuth } from '../../context/AuthContext';
import { PageHeader, SearchInput, Pagination } from '../../components/ui';

export default function CrmAuditLogsPage({ initialLogs = null }) {
  const { user, getModuleRole } = useAuth();
  const crmModuleRole = typeof getModuleRole === 'function' ? getModuleRole('CRM') : null;
  const isExplicitCrmAdmin =
    crmModuleRole === 'CRM_ADMIN' || (Array.isArray(user?.roles) && user.roles.includes('CRM_ADMIN'));

  const [actionFilter, setActionFilter] = useState('ALL');
  const [entityTypeFilter, setEntityTypeFilter] = useState('ALL');
  const [search, setSearch] = useState('');
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(50);

  const [loading, setLoading] = useState(!Array.isArray(initialLogs));
  const [exporting, setExporting] = useState(false);
  const [error, setError] = useState(null);
  const [logs, setLogs] = useState(initialLogs || []);
  const [total, setTotal] = useState(Array.isArray(initialLogs) ? initialLogs.length : 0);

  const fetchLogs = useCallback(async () => {
    if (!isExplicitCrmAdmin) {
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const res = await invoiceService.getCrmAuditLogs({
        action: actionFilter,
        entityType: entityTypeFilter,
        search: search || undefined,
        dateFrom: dateFrom || undefined,
        dateTo: dateTo || undefined,
        page,
        pageSize,
      });
      setLogs(res.data?.logs || res.data?.items || []);
      setTotal(res.data?.total ?? (res.data?.logs || []).length);
    } catch (err) {
      setError(err.response?.data?.detail || err.message || 'Failed to load CRM audit history.');
    } finally {
      setLoading(false);
    }
  }, [isExplicitCrmAdmin, actionFilter, entityTypeFilter, search, dateFrom, dateTo, page, pageSize]);

  useEffect(() => {
    fetchLogs();
  }, [fetchLogs]);

  const handleExportCsv = async () => {
    if (!isExplicitCrmAdmin) return;
    setExporting(true);
    setError(null);
    try {
      const res = await invoiceService.exportCrmAuditLogs({
        action: actionFilter,
        entityType: entityTypeFilter,
        search: search || undefined,
        dateFrom: dateFrom || undefined,
        dateTo: dateTo || undefined,
      });
      const blob = new Blob([res.data], { type: 'text/csv;charset=utf-8;' });
      const url = window.URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', `crm_audit_logs_${new Date().toISOString().split('T')[0]}.csv`);
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(url);
    } catch (err) {
      setError(err.response?.data?.detail || err.message || 'Failed to export CRM audit logs.');
    } finally {
      setExporting(false);
    }
  };

  if (!isExplicitCrmAdmin) {
    return (
      <div style={{ padding: '2rem', maxWidth: '720px', margin: '2rem auto' }}>
        <div
          style={{
            backgroundColor: '#1e293b',
            border: '1px solid #ef4444',
            borderRadius: '10px',
            padding: '2rem',
            textAlign: 'center',
            color: '#fca5a5'
          }}
        >
          <Lock size={36} style={{ marginBottom: '0.75rem', color: '#ef4444' }} />
          <h2 style={{ margin: '0 0 0.5rem', color: '#f8fafc' }}>CRM Admin Access Required</h2>
          <p style={{ margin: 0, fontSize: '0.9rem', color: '#cbd5e1' }}>
            Per governance decision P3-DEC-07, CRM audit history is restricted strictly to users with the{' '}
            <strong>CRM_ADMIN</strong> role.
          </p>
        </div>
      </div>
    );
  }

  return (
    <div style={{ padding: '1.5rem', maxWidth: '1400px', margin: '0 auto' }}>
      <PageHeader
        title="CRM Audit Logs"
        subtitle="Append-only CRM commercial, account, and catalogue audit trail (CRM_ADMIN only)"
        actions={
          <div style={{ display: 'flex', gap: '0.6rem' }}>
            <button
              type="button"
              onClick={fetchLogs}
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
                cursor: 'pointer'
              }}
            >
              <RefreshCw size={15} />
              Refresh
            </button>
            <button
              type="button"
              onClick={handleExportCsv}
              disabled={exporting}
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
                cursor: exporting ? 'not-allowed' : 'pointer'
              }}
            >
              <Download size={15} />
              {exporting ? 'Exporting...' : 'Export CSV'}
            </button>
          </div>
        }
      />

      {/* Filters */}
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: '1.3fr 1fr 1fr 0.8fr 0.8fr',
          gap: '0.75rem',
          marginBottom: '1.25rem',
          backgroundColor: '#1e293b',
          padding: '1rem',
          borderRadius: '8px',
          border: '1px solid #334155'
        }}
      >
        <SearchInput
          value={search}
          onChange={(val) => {
            setSearch(val);
            setPage(1);
          }}
          placeholder="Search actor, record ID, version ref, reason..."
        />

        <select
          value={entityTypeFilter}
          onChange={(e) => {
            setEntityTypeFilter(e.target.value);
            setPage(1);
          }}
          style={{
            padding: '0.5rem 0.7rem',
            borderRadius: '6px',
            backgroundColor: '#0f172a',
            border: '1px solid #334155',
            color: '#f8fafc',
            fontSize: '0.84rem'
          }}
        >
          <option value="ALL">All Entity Types</option>
          <option value="QUOTATION">QUOTATION</option>
          <option value="PROFORMA_INVOICE">PROFORMA_INVOICE</option>
          <option value="ACCOUNT">ACCOUNT</option>
          <option value="OPPORTUNITY">OPPORTUNITY</option>
          <option value="LEAD">LEAD</option>
          <option value="SERVICE">SERVICE</option>
          <option value="PACKAGE">PACKAGE</option>
        </select>

        <select
          value={actionFilter}
          onChange={(e) => {
            setActionFilter(e.target.value);
            setPage(1);
          }}
          style={{
            padding: '0.5rem 0.7rem',
            borderRadius: '6px',
            backgroundColor: '#0f172a',
            border: '1px solid #334155',
            color: '#f8fafc',
            fontSize: '0.84rem'
          }}
        >
          <option value="ALL">All Actions</option>
          <option value="CRM_QUOTATION_CREATED">CRM_QUOTATION_CREATED</option>
          <option value="CRM_QUOTATION_UPDATED">CRM_QUOTATION_UPDATED</option>
          <option value="CRM_QUOTATION_ITEMS_UPDATED">CRM_QUOTATION_ITEMS_UPDATED</option>
          <option value="CRM_QUOTATION_VERSION_CREATED">CRM_QUOTATION_VERSION_CREATED</option>
          <option value="CRM_QUOTATION_ACTIVATED">CRM_QUOTATION_ACTIVATED</option>
          <option value="CRM_QUOTATION_ACTIVATION_CONFLICT">CRM_QUOTATION_ACTIVATION_CONFLICT</option>
          <option value="CRM_QUOTATION_DEACTIVATED">CRM_QUOTATION_DEACTIVATED</option>
          <option value="CRM_FINANCIAL_CALCULATED">CRM_FINANCIAL_CALCULATED</option>
          <option value="CRM_PROFORMA_INVOICE_CREATED">CRM_PROFORMA_INVOICE_CREATED</option>
          <option value="CRM_PI_SNAPSHOT_CREATED">CRM_PI_SNAPSHOT_CREATED</option>
          <option value="CRM_PROFORMA_INVOICE_DEACTIVATED">CRM_PROFORMA_INVOICE_DEACTIVATED</option>
          <option value="CRM_ORPHANED_PI_RECONCILED_DEACTIVATED">CRM_ORPHANED_PI_RECONCILED_DEACTIVATED</option>
          <option value="CRM_ACCOUNT_CREATED">CRM_ACCOUNT_CREATED</option>
          <option value="CRM_ACCOUNT_UPDATED">CRM_ACCOUNT_UPDATED</option>
          <option value="CRM_ACCOUNT_PARENT_CHANGED">CRM_ACCOUNT_PARENT_CHANGED</option>
          <option value="CRM_ACCOUNT_ADDRESS_RECONCILED">CRM_ACCOUNT_ADDRESS_RECONCILED</option>
          <option value="CRM_LEAD_CREATED">CRM_LEAD_CREATED</option>
          <option value="CRM_LEAD_QUALIFIED">CRM_LEAD_QUALIFIED</option>
          <option value="CRM_OPPORTUNITY_CREATED">CRM_OPPORTUNITY_CREATED</option>
          <option value="CRM_OPPORTUNITY_STAGE_CHANGED">CRM_OPPORTUNITY_STAGE_CHANGED</option>
        </select>

        <input
          type="date"
          value={dateFrom}
          onChange={(e) => {
            setDateFrom(e.target.value);
            setPage(1);
          }}
          style={{
            padding: '0.5rem',
            borderRadius: '6px',
            backgroundColor: '#0f172a',
            border: '1px solid #334155',
            color: '#f8fafc',
            fontSize: '0.84rem'
          }}
        />

        <input
          type="date"
          value={dateTo}
          onChange={(e) => {
            setDateTo(e.target.value);
            setPage(1);
          }}
          style={{
            padding: '0.5rem',
            borderRadius: '6px',
            backgroundColor: '#0f172a',
            border: '1px solid #334155',
            color: '#f8fafc',
            fontSize: '0.84rem'
          }}
        />
      </div>

      {error && (
        <div
          style={{
            marginBottom: '1rem',
            padding: '0.8rem 1rem',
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

      {/* Table */}
      <div
        style={{
          backgroundColor: '#1e293b',
          borderRadius: '8px',
          border: '1px solid #334155',
          overflow: 'hidden'
        }}
      >
        <div style={{ overflowX: 'auto' }}>
          <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.83rem' }}>
            <thead>
              <tr style={{ backgroundColor: '#0f172a', borderBottom: '1px solid #334155', color: '#94a3b8', textAlign: 'left' }}>
                <th style={{ padding: '0.8rem 0.9rem' }}>Timestamp</th>
                <th style={{ padding: '0.8rem 0.9rem' }}>Actor</th>
                <th style={{ padding: '0.8rem 0.9rem' }}>Action</th>
                <th style={{ padding: '0.8rem 0.9rem' }}>Entity</th>
                <th style={{ padding: '0.8rem 0.9rem' }}>Record / Version Ref</th>
                <th style={{ padding: '0.8rem 0.9rem' }}>Reason</th>
                <th style={{ padding: '0.8rem 0.9rem' }}>Details</th>
              </tr>
            </thead>
            <tbody>
              {loading ? (
                <tr>
                  <td colSpan={7} style={{ padding: '2rem', textAlign: 'center', color: '#94a3b8' }}>
                    Loading audit trail...
                  </td>
                </tr>
              ) : logs.length === 0 ? (
                <tr>
                  <td colSpan={7} style={{ padding: '2rem', textAlign: 'center', color: '#94a3b8' }}>
                    No CRM audit events match the selected filters.
                  </td>
                </tr>
              ) : (
                logs.map((entry) => (
                  <tr key={entry.id} style={{ borderBottom: '1px solid #334155' }}>
                    <td style={{ padding: '0.75rem 0.9rem', color: '#cbd5e1', whiteSpace: 'nowrap' }}>
                      {entry.timestamp ? new Date(entry.timestamp).toLocaleString() : '—'}
                    </td>
                    <td style={{ padding: '0.75rem 0.9rem' }}>
                      <div style={{ fontWeight: 600, color: '#f8fafc' }}>
                        {entry.performedBy?.employeeName || entry.actorUsername || entry.actorUserId || 'System'}
                      </div>
                      <div style={{ fontSize: '0.74rem', color: '#94a3b8' }}>
                        {entry.performedBy?.roleUsed || entry.actorRole || 'CRM'}
                      </div>
                    </td>
                    <td style={{ padding: '0.75rem 0.9rem' }}>
                      <span
                        style={{
                          display: 'inline-flex',
                          alignItems: 'center',
                          gap: '0.3rem',
                          padding: '2px 7px',
                          borderRadius: '4px',
                          backgroundColor: '#0f172a',
                          border: '1px solid #334155',
                          color: '#38bdf8',
                          fontFamily: 'monospace',
                          fontSize: '0.76rem'
                        }}
                      >
                        <ShieldCheck size={12} />
                        {entry.action}
                      </span>
                    </td>
                    <td style={{ padding: '0.75rem 0.9rem', color: '#cbd5e1' }}>{entry.entityType || 'CRM'}</td>
                    <td style={{ padding: '0.75rem 0.9rem' }}>
                      <div style={{ color: '#e2e8f0', fontWeight: 600 }}>{entry.targetRecordId || '—'}</div>
                      {entry.versionReference && (
                        <div style={{ fontSize: '0.75rem', color: '#34d399' }}>{entry.versionReference}</div>
                      )}
                    </td>
                    <td style={{ padding: '0.75rem 0.9rem', color: '#cbd5e1' }}>{entry.reason || '—'}</td>
                    <td style={{ padding: '0.75rem 0.9rem', color: '#94a3b8', maxWidth: '280px' }}>
                      {entry.details && typeof entry.details === 'object'
                        ? Object.entries(entry.details)
                            .slice(0, 4)
                            .map(([k, v]) => `${k}: ${typeof v === 'object' ? JSON.stringify(v) : v}`)
                            .join(' • ')
                        : String(entry.details || '—')}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        <div style={{ padding: '0.75rem 1rem', borderTop: '1px solid #334155' }}>
          <Pagination
            page={page}
            pageSize={pageSize}
            total={total}
            onPageChange={setPage}
            onPageSizeChange={(next) => {
              setPageSize(next);
              setPage(1);
            }}
          />
        </div>
      </div>
    </div>
  );
}
