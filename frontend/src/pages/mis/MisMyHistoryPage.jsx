import React, { useState, useEffect, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import { History, ExternalLink, RefreshCw } from 'lucide-react';
import misService from '../../services/misService';
import { PageHeader, FilterBar, FilterField, DatePicker, Button } from '../../components/ui';
import { MisWorkflowBadge, MisActivityStatusBadge, formatIstTime } from '../../components/mis/MisStatusPill';

export default function MisMyHistoryPage({ misContext }) {
  const navigate = useNavigate();
  const [records, setRecords] = useState([]);
  const [fromDate, setFromDate] = useState('');
  const [toDate, setToDate] = useState('');
  const [loading, setLoading] = useState(true);

  const fetchMyHistory = useCallback(async () => {
    setLoading(true);
    try {
      const res = await misService.getMyRecords({ fromDate, toDate });
      setRecords(res.data?.records || []);
    } catch (err) {
      console.error('Failed to fetch MIS history:', err);
    } finally {
      setLoading(false);
    }
  }, [fromDate, toDate]);

  useEffect(() => {
    fetchMyHistory();
  }, [fetchMyHistory]);

  return (
    <div className="page-body">
      <PageHeader
        title="My MIS History"
        subtitle={`Personal MIS submissions and reopening status (${misContext?.departmentName || 'Unassigned'})`}
        icon={History}
        breadcrumbs={[
          { label: 'MIS', to: '/mis/daily' },
          { label: 'My MIS History' }
        ]}
        actions={
          <Button variant="secondary" icon={RefreshCw} onClick={fetchMyHistory} disabled={loading}>
            Refresh
          </Button>
        }
      />

      <FilterBar>
        <div style={{ display: 'flex', gap: '0.75rem', alignItems: 'center', flexWrap: 'wrap' }}>
          <FilterField label="From Date">
            <DatePicker value={fromDate} onChange={e => setFromDate(e.target.value)} />
          </FilterField>
          <FilterField label="To Date">
            <DatePicker value={toDate} onChange={e => setToDate(e.target.value)} />
          </FilterField>
          {(fromDate || toDate) && (
            <Button variant="secondary" size="sm" onClick={() => { setFromDate(''); setToDate(''); }}>
              Reset
            </Button>
          )}
        </div>
      </FilterBar>

      <div className="glass-panel" style={{ padding: '1rem', marginTop: '1rem' }}>
        {loading ? (
          <div style={{ padding: '2.5rem', textAlign: 'center', color: 'var(--text-muted)' }}>Loading your MIS records...</div>
        ) : records.length === 0 ? (
          <div style={{ padding: '2.5rem', textAlign: 'center', color: 'var(--text-muted)' }}>No MIS records found.</div>
        ) : (
          <div style={{ overflowX: 'auto' }}>
            <table className="revy-table" style={{ width: '100%', borderCollapse: 'collapse' }}>
              <thead>
                <tr style={{ background: '#f8fafc', borderBottom: '2px solid var(--color-border)', textAlign: 'left' }}>
                  <th style={{ padding: '10px 12px' }}>Date</th>
                  <th style={{ padding: '10px 12px' }}>MIS Code</th>
                  <th style={{ padding: '10px 12px' }}>Workflow Status</th>
                  <th style={{ padding: '10px 12px' }}>Planned Activities &amp; Progress</th>
                  <th style={{ padding: '10px 12px' }}>Submitted / Resubmitted</th>
                  <th style={{ padding: '10px 12px', textAlign: 'right' }}>Action</th>
                </tr>
              </thead>
              <tbody>
                {records.map(rec => (
                  <tr key={rec.id} style={{ borderBottom: '1px solid #f1f5f9', verticalAlign: 'top' }}>
                    <td style={{ padding: '10px 12px', fontWeight: 700, whiteSpace: 'nowrap' }}>{rec.misDate}</td>
                    <td style={{ padding: '10px 12px', fontFamily: 'monospace', fontSize: '0.82rem' }}>{rec.misCode}</td>
                    <td style={{ padding: '10px 12px' }}>
                      <MisWorkflowBadge status={rec.workflowStatus} />
                      {rec.workflowStatus === 'Reopened for Correction' && rec.reopenReason && (
                        <div style={{ fontSize: '0.75rem', color: '#b45309', marginTop: '4px' }}>
                          {rec.reopenReason}
                        </div>
                      )}
                    </td>
                    <td style={{ padding: '10px 12px' }}>
                      <div style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
                        {(rec.activities || []).map((act, idx) => (
                          <div key={act.id} style={{ fontSize: '0.83rem', display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
                            <span><strong>{idx + 1}.</strong> {act.plannedActivity}</span>
                            <MisActivityStatusBadge status={act.activityStatus} />
                            {act.remarks && <span style={{ color: 'var(--text-muted)', fontSize: '0.78rem' }}>— {act.remarks}</span>}
                          </div>
                        ))}
                      </div>
                    </td>
                    <td style={{ padding: '10px 12px', fontSize: '0.78rem', color: 'var(--text-secondary)' }}>
                      <div>Sub: {formatIstTime(rec.submittedAt)}</div>
                      {rec.resubmittedAt && <div style={{ color: '#047857', fontWeight: 600 }}>Resub: {formatIstTime(rec.resubmittedAt)}</div>}
                    </td>
                    <td style={{ padding: '10px 12px', textAlign: 'right' }}>
                      <Button
                        variant="secondary"
                        size="sm"
                        icon={ExternalLink}
                        onClick={() => navigate(`/mis/daily?date=${rec.misDate}`)}
                      >
                        Open
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
