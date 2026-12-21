import React, { useState, useEffect, useCallback, useMemo } from 'react';
import { Link } from 'react-router-dom';
import { ShieldAlert, RefreshCw, ChevronDown, ChevronRight } from 'lucide-react';
import misService from '../../services/misService';
import { PageHeader, FilterBar, FilterField, Select, DatePicker, Button } from '../../components/ui';
import { formatIstTime } from '../../components/mis/MisStatusPill';

const EDIT_ACTIONS = new Set([
  'ACTIVITY_UPDATED',
  'ACTIVITY_ADDED',
  'ACTIVITY_DELETED',
  'STATUS_UPDATED',
  'REMARKS_UPDATED',
]);

function buildSubmittedAndResubmittedRows(rawHistory) {
  if (!Array.isArray(rawHistory) || rawHistory.length === 0) return [];

  // Group events by misRecordId and process chronologically (oldest -> newest)
  const byRecord = new Map();
  for (const item of rawHistory) {
    const key = item.misRecordId;
    if (!byRecord.has(key)) byRecord.set(key, []);
    byRecord.get(key).push(item);
  }

  const output = [];

  for (const events of byRecord.values()) {
    const sorted = [...events].sort((a, b) => new Date(a.createdAt) - new Date(b.createdAt));
    let activeReopen = null;
    let pendingEdits = [];

    for (const ev of sorted) {
      if (ev.action === 'REOPENED') {
        activeReopen = ev;
        pendingEdits = [];
      } else if (EDIT_ACTIONS.has(ev.action)) {
        pendingEdits.push(ev);
      } else if (ev.action === 'SUBMITTED') {
        output.push({
          ...ev,
          displayAction: 'SUBMITTED',
          reopenedByName: null,
          reopenedAt: null,
          reopenDetails: null,
          changes: [],
        });
        activeReopen = null;
        pendingEdits = [];
      } else if (ev.action === 'RESUBMITTED') {
        output.push({
          ...ev,
          displayAction: 'RESUBMITTED',
          reopenedByName: activeReopen?.changedByName || null,
          reopenedAt: activeReopen?.createdAt || null,
          reopenDetails: activeReopen?.details || activeReopen?.fieldName || null,
          changes: pendingEdits,
        });
        activeReopen = null;
        pendingEdits = [];
      }
    }
  }

  return output.sort((a, b) => new Date(b.createdAt) - new Date(a.createdAt));
}

export default function MisAuditHistoryPage() {
  const [history, setHistory] = useState([]);
  const [expandedRows, setExpandedRows] = useState({});
  const [teamMembers, setTeamMembers] = useState([]);
  const [departmentFilter, setDepartmentFilter] = useState('ALL');
  const [userFilter, setUserFilter] = useState('ALL');
  const [misDate, setMisDate] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const fetchHistory = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [histRes, teamRes] = await Promise.all([
        misService.getAuditHistory({
          department: departmentFilter,
          userId: userFilter,
          misDate: misDate || undefined
        }),
        misService.getTeamMembers('ALL')
      ]);
      setHistory(histRes.data?.history || []);
      setTeamMembers(teamRes.data?.members || []);
    } catch (err) {
      setError(err.response?.data?.message || 'Access denied or failed to load MIS history.');
    } finally {
      setLoading(false);
    }
  }, [departmentFilter, userFilter, misDate]);

  useEffect(() => {
    fetchHistory();
  }, [fetchHistory]);

  const rows = useMemo(() => buildSubmittedAndResubmittedRows(history), [history]);

  const toggleExpand = (id) => {
    setExpandedRows(prev => ({ ...prev, [id]: !prev[id] }));
  };

  return (
    <div className="page-body">
      <PageHeader
        title="MIS History"
        subtitle="Restricted to MIS Admin, Director, and IT Admin. Tracks exact before-and-after values for every submission, reopen, activity edit, status/remarks edit, and resubmission."
        icon={ShieldAlert}
        breadcrumbs={[
          { label: 'MIS', to: '/mis/daily' },
          { label: 'MIS History' }
        ]}
        actions={
          <Button variant="secondary" icon={RefreshCw} onClick={fetchHistory} disabled={loading}>
            Refresh
          </Button>
        }
      />

      <FilterBar>
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.75rem', alignItems: 'center' }}>
          <FilterField label="Department">
            <Select
              size="md"
              value={departmentFilter}
              onChange={e => setDepartmentFilter(e.target.value)}
              options={[
                { value: 'ALL', label: 'All' },
                { value: 'LAB', label: 'Lab' },
                { value: 'IT', label: 'IT' },
                { value: 'ADMIN', label: 'Admin' }
              ]}
            />
          </FilterField>

          <FilterField label="MIS Owner">
            <Select
              size="md"
              value={userFilter}
              onChange={e => setUserFilter(e.target.value)}
              options={[
                { value: 'ALL', label: 'All Users' },
                ...teamMembers.map(m => ({ value: m.userId, label: m.name }))
              ]}
            />
          </FilterField>

          <FilterField label="MIS Date">
            <DatePicker value={misDate} onChange={e => setMisDate(e.target.value)} />
          </FilterField>

          {misDate && (
            <Button variant="secondary" size="sm" onClick={() => setMisDate('')}>
              Clear Date
            </Button>
          )}
        </div>
      </FilterBar>

      {error && (
        <div style={{ padding: '0.85rem 1rem', background: '#fef2f2', border: '1px solid #fecaca', borderRadius: '8px', color: '#991b1b', margin: '1rem 0' }}>
          {error}
        </div>
      )}

      <div className="glass-panel" style={{ padding: '1rem', marginTop: '1rem' }}>
        {loading ? (
          <div style={{ padding: '3rem', textAlign: 'center', color: 'var(--text-muted)' }}>Loading MIS history...</div>
        ) : rows.length === 0 ? (
          <div style={{ padding: '3rem', textAlign: 'center', color: 'var(--text-muted)' }}>No MIS history entries found.</div>
        ) : (
          <div style={{ overflowX: 'auto' }}>
            <table className="revy-table" style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.84rem' }}>
              <thead>
                <tr style={{ background: '#f8fafc', borderBottom: '2px solid var(--color-border)', textAlign: 'left' }}>
                  <th style={{ padding: '9px 10px' }}>Action Timestamp</th>
                  <th style={{ padding: '9px 10px' }}>MIS Record &amp; Date</th>
                  <th style={{ padding: '9px 10px' }}>Owner</th>
                  <th style={{ padding: '9px 10px' }}>Changed By</th>
                  <th style={{ padding: '9px 10px' }}>Action &amp; Field</th>
                </tr>
              </thead>
              <tbody>
                {rows.map(item => {
                  const isResubmitted = item.displayAction === 'RESUBMITTED';
                  const isExpanded = Boolean(expandedRows[item.id]);

                  return (
                    <React.Fragment key={item.id}>
                      <tr style={{ borderBottom: '1px solid #f1f5f9', verticalAlign: 'top' }}>
                        <td style={{ padding: '9px 10px', whiteSpace: 'nowrap', color: 'var(--text-secondary)' }}>
                          {formatIstTime(item.createdAt)}
                        </td>
                        <td style={{ padding: '9px 10px', whiteSpace: 'nowrap' }}>
                          <div style={{ fontWeight: 700, fontFamily: 'monospace' }}>{item.misCode}</div>
                          <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                            {item.misDate} • {item.departmentName}
                          </div>
                        </td>
                        <td style={{ padding: '9px 10px', fontWeight: 600 }}>
                          {item.ownerUserId && item.misDate ? (
                            <Link
                              to={`/mis/department?userId=${encodeURIComponent(item.ownerUserId)}&date=${encodeURIComponent(item.misDate)}`}
                              title={`Open ${item.ownerName}'s MIS for ${item.misDate}`}
                              style={{ color: '#1d4ed8', textDecoration: 'underline', textUnderlineOffset: '2px' }}
                            >
                              {item.ownerName}
                            </Link>
                          ) : (
                            item.ownerName
                          )}
                        </td>
                        <td style={{ padding: '9px 10px', fontWeight: 600, color: '#1d4ed8' }}>{item.changedByName}</td>
                        <td style={{ padding: '9px 10px' }}>
                          {isResubmitted ? (
                            <button
                              type="button"
                              onClick={() => toggleExpand(item.id)}
                              style={{
                                display: 'inline-flex',
                                alignItems: 'center',
                                gap: '6px',
                                padding: '3px 8px',
                                borderRadius: '6px',
                                border: '1px solid #bbf7d0',
                                background: '#dcfce7',
                                color: '#166534',
                                fontSize: '0.74rem',
                                fontWeight: 700,
                                cursor: 'pointer'
                              }}
                            >
                              <span>RESUBMITTED</span>
                              {isExpanded ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
                            </button>
                          ) : (
                            <span style={{
                              display: 'inline-block',
                              padding: '3px 8px',
                              borderRadius: '6px',
                              fontSize: '0.74rem',
                              fontWeight: 700,
                              background: '#f1f5f9',
                              color: '#334155'
                            }}>
                              SUBMITTED
                            </span>
                          )}
                        </td>
                      </tr>

                      {isResubmitted && isExpanded && (
                        <tr style={{ background: '#f8fafc', borderBottom: '1px solid #e2e8f0' }}>
                          <td colSpan={5} style={{ padding: '0.85rem 1.25rem' }}>
                            <div style={{ display: 'flex', flexWrap: 'wrap', gap: '1.5rem', marginBottom: '0.75rem', fontSize: '0.82rem' }}>
                              <div>
                                <span style={{ color: 'var(--text-muted)' }}>Reopened By: </span>
                                <strong>{item.reopenedByName || '—'}</strong>
                              </div>
                              <div>
                                <span style={{ color: 'var(--text-muted)' }}>When Reopened: </span>
                                <strong>{item.reopenedAt ? formatIstTime(item.reopenedAt) : '—'}</strong>
                              </div>
                              {item.reopenDetails && (
                                <div>
                                  <span style={{ color: 'var(--text-muted)' }}>Reopen Reason / Scope: </span>
                                  <span>{item.reopenDetails}</span>
                                </div>
                              )}
                            </div>

                            {item.changes.length === 0 ? (
                              <div style={{ fontSize: '0.8rem', color: 'var(--text-muted)', fontStyle: 'italic' }}>
                                No field value changes recorded before resubmission.
                              </div>
                            ) : (
                              <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.8rem', background: '#ffffff', border: '1px solid #e2e8f0', borderRadius: '6px' }}>
                                <thead>
                                  <tr style={{ background: '#f1f5f9', textAlign: 'left', borderBottom: '1px solid #e2e8f0' }}>
                                    <th style={{ padding: '6px 10px' }}>Field</th>
                                    <th style={{ padding: '6px 10px' }}>Previous Value</th>
                                    <th style={{ padding: '6px 10px' }}>After Value</th>
                                  </tr>
                                </thead>
                                <tbody>
                                  {item.changes.map(ch => (
                                    <tr key={ch.id} style={{ borderBottom: '1px solid #f1f5f9', verticalAlign: 'top' }}>
                                      <td style={{ padding: '6px 10px', fontWeight: 600, color: '#334155' }}>
                                        {ch.fieldName || ch.action}
                                      </td>
                                      <td style={{ padding: '6px 10px', background: '#fef2f2', color: '#991b1b', whiteSpace: 'pre-wrap' }}>
                                        {ch.previousValue ?? '—'}
                                      </td>
                                      <td style={{ padding: '6px 10px', background: '#f0fdf4', color: '#166534', whiteSpace: 'pre-wrap' }}>
                                        {ch.newValue ?? '—'}
                                      </td>
                                    </tr>
                                  ))}
                                </tbody>
                              </table>
                            )}
                          </td>
                        </tr>
                      )}
                    </React.Fragment>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
