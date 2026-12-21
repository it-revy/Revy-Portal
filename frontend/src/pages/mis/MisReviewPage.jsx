import React, { useState, useEffect, useCallback } from 'react';
import { useSearchParams } from 'react-router-dom';
import {
  ClipboardCheck,
  RotateCcw,
  RefreshCw,
  CalendarPlus,
  CheckCircle2,
  AlertCircle,
  X
} from 'lucide-react';
import misService from '../../services/misService';
import { PageHeader, FilterBar, FilterField, Select, DatePicker, Button } from '../../components/ui';
import { MisWorkflowBadge, MisActivityStatusBadge, formatIstTime } from '../../components/mis/MisStatusPill';
import ReopenMisModal from '../../components/mis/ReopenMisModal';

export default function MisReviewPage({ misContext }) {
  const [searchParams] = useSearchParams();
  const canUseReopenOrUnlock = Boolean(misContext?.canUseReopenOrUnlock);

  const [records, setRecords] = useState([]);
  const [teamMembers, setTeamMembers] = useState([]);
  const [departmentFilter, setDepartmentFilter] = useState(searchParams.get('department') || 'ALL');
  const [userFilter, setUserFilter] = useState(searchParams.get('userId') || 'ALL');
  const [misDate, setMisDate] = useState(searchParams.get('date') || misContext?.todayIst || '');
  const [statusFilter, setStatusFilter] = useState('ALL');

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [successMsg, setSuccessMsg] = useState(null);

  // Reopen Modal
  const [reopenTarget, setReopenTarget] = useState(null);
  const [reopening, setReopening] = useState(false);

  // Unlock Missed Date Modal
  const [unlockModalOpen, setUnlockModalOpen] = useState(false);
  const [unlockForm, setUnlockForm] = useState({
    userId: '',
    misDate: misContext?.todayIst || '',
    reopenScope: 'ACTIVITY',
    reason: ''
  });
  const [unlocking, setUnlocking] = useState(false);

  const fetchReviewData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [recRes, teamRes] = await Promise.all([
        misService.getReviewRecords({
          department: departmentFilter,
          userId: userFilter,
          misDate: misDate || undefined,
          workflowStatus: statusFilter,
          scope: 'all'
        }),
        misService.getTeamMembers(departmentFilter)
      ]);
      setRecords(recRes.data?.records || []);
      setTeamMembers(teamRes.data?.members || []);
    } catch (err) {
      setError(err.response?.data?.message || 'Failed to load department MIS records.');
    } finally {
      setLoading(false);
    }
  }, [departmentFilter, userFilter, misDate, statusFilter]);

  useEffect(() => {
    const paramUser = searchParams.get('userId');
    const paramDate = searchParams.get('date');
    const paramDept = searchParams.get('department');
    if (paramDept) setDepartmentFilter(paramDept);
    if (paramUser) setUserFilter(paramUser);
    if (paramDate) setMisDate(paramDate);
  }, [searchParams]);

  useEffect(() => {
    fetchReviewData();
  }, [fetchReviewData]);

  const handleConfirmReopen = async (recordId, reopenScope, reason) => {
    setReopening(true);
    setError(null);
    try {
      await misService.reopenRecord(recordId, reopenScope, reason);
      setReopenTarget(null);
      setSuccessMsg('MIS reopened for owner correction.');
      setTimeout(() => setSuccessMsg(null), 4000);
      fetchReviewData();
    } catch (err) {
      setError(err.response?.data?.message || 'Failed to reopen MIS.');
    } finally {
      setReopening(false);
    }
  };

  const handleUnlockMissedDate = async (e) => {
    e.preventDefault();
    if (!unlockForm.userId || !unlockForm.misDate) return;
    setUnlocking(true);
    setError(null);
    try {
      await misService.unlockMissedDate(unlockForm);
      setUnlockModalOpen(false);
      setSuccessMsg('Past date unlocked/reopened for employee submission.');
      setTimeout(() => setSuccessMsg(null), 4000);
      fetchReviewData();
    } catch (err) {
      setError(err.response?.data?.message || 'Failed to unlock past date.');
    } finally {
      setUnlocking(false);
    }
  };

  return (
    <div className="page-body">
      <PageHeader
        title="All Department MIS"
        subtitle={
          canUseReopenOrUnlock
            ? "View MIS entries across Lab, IT, and Admin. Department administrators can reopen records in their own department; MIS Admin/Director/IT Admin can reopen across departments."
            : "View MIS entries across Lab, IT, and Admin using the filters below."
        }
        icon={ClipboardCheck}
        breadcrumbs={[
          { label: 'MIS', to: '/mis/daily' },
          { label: 'All Department MIS' }
        ]}
        actions={
          <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
            {canUseReopenOrUnlock && (
              <Button variant="secondary" icon={CalendarPlus} onClick={() => setUnlockModalOpen(true)}>
                Unlock Missed Date
              </Button>
            )}
            <Button variant="secondary" icon={RefreshCw} onClick={fetchReviewData} disabled={loading}>
              Refresh
            </Button>
          </div>
        }
      />

      <FilterBar>
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.75rem', alignItems: 'center' }}>
          <FilterField label="Department">
            <Select
              size="md"
              value={departmentFilter}
              onChange={e => { setDepartmentFilter(e.target.value); setUserFilter('ALL'); }}
              options={[
                { value: 'ALL', label: 'All' },
                { value: 'LAB', label: 'Lab' },
                { value: 'IT', label: 'IT' },
                { value: 'ADMIN', label: 'Admin' }
              ]}
            />
          </FilterField>

          <FilterField label="Employee">
            <Select
              size="md"
              value={userFilter}
              onChange={e => setUserFilter(e.target.value)}
              options={[
                { value: 'ALL', label: 'All Employees' },
                ...teamMembers.map(m => ({ value: m.userId, label: `${m.name}${m.misDepartmentName ? ` (${m.misDepartmentName})` : ''}` }))
              ]}
            />
          </FilterField>

          <FilterField label="Date">
            <DatePicker value={misDate} onChange={e => setMisDate(e.target.value)} />
          </FilterField>

          <FilterField label="MIS Status">
            <Select
              size="md"
              value={statusFilter}
              onChange={e => setStatusFilter(e.target.value)}
              options={[
                { value: 'ALL', label: 'All' },
                { value: 'Draft', label: 'Draft' },
                { value: 'Submitted', label: 'Submitted' },
                { value: 'Reopened for Correction', label: 'Reopened for Correction' },
                { value: 'Resubmitted', label: 'Resubmitted' }
              ]}
            />
          </FilterField>

          {misDate && (
            <Button variant="secondary" size="sm" onClick={() => setMisDate('')}>
              All Dates
            </Button>
          )}
        </div>
      </FilterBar>

      {error && (
        <div style={{ padding: '0.85rem 1rem', background: '#fef2f2', border: '1px solid #fecaca', borderRadius: '8px', color: '#991b1b', margin: '1rem 0', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <AlertCircle size={17} />
          <span>{error}</span>
        </div>
      )}

      {successMsg && (
        <div style={{ padding: '0.85rem 1rem', background: '#ecfdf5', border: '1px solid #a7f3d0', borderRadius: '8px', color: '#065f46', margin: '1rem 0', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <CheckCircle2 size={17} />
          <span>{successMsg}</span>
        </div>
      )}

      <div className="glass-panel" style={{ padding: '1rem', marginTop: '1rem' }}>
        {loading ? (
          <div style={{ padding: '3rem', textAlign: 'center', color: 'var(--text-muted)' }}>Loading MIS records...</div>
        ) : records.length === 0 ? (
          <div style={{ padding: '3rem', textAlign: 'center', color: 'var(--text-muted)' }}>No MIS records matching your filters.</div>
        ) : (
          <div style={{ overflowX: 'auto' }}>
            <table className="revy-table" style={{ width: '100%', borderCollapse: 'collapse' }}>
              <thead>
                <tr style={{ background: '#f8fafc', borderBottom: '2px solid var(--color-border)', textAlign: 'left' }}>
                  <th style={{ padding: '10px 12px', whiteSpace: 'nowrap' }}>Date &amp; Dept</th>
                  <th style={{ padding: '10px 12px' }}>Assigned To</th>
                  <th style={{ padding: '10px 12px', minWidth: '340px' }}>Planned Activities, Status &amp; Remarks</th>
                  <th style={{ padding: '10px 12px' }}>Workflow &amp; Timestamps</th>
                  <th style={{ padding: '10px 12px', textAlign: 'right' }}>Administrator Action</th>
                </tr>
              </thead>
              <tbody>
                {records.map(rec => (
                  <tr key={rec.id} style={{ borderBottom: '1px solid #f1f5f9', verticalAlign: 'top' }}>
                    <td style={{ padding: '10px 12px', whiteSpace: 'nowrap' }}>
                      <div style={{ fontWeight: 700 }}>{rec.misDate}</div>
                      <span style={{ fontSize: '0.75rem', padding: '2px 6px', borderRadius: '4px', background: '#f1f5f9', color: '#334155', fontWeight: 600 }}>
                        {rec.departmentName}
                      </span>
                    </td>
                    <td style={{ padding: '10px 12px' }}>
                      <div style={{ fontWeight: 700 }}>{rec.ownerName}</div>
                      <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                        {rec.ownerMisRole?.replace(/_/g, ' ')}
                      </div>
                    </td>
                    <td style={{ padding: '10px 12px' }}>
                      {(rec.activities || []).length === 0 ? (
                        <span style={{ color: 'var(--text-muted)', fontStyle: 'italic', fontSize: '0.82rem' }}>Awaiting employee entry</span>
                      ) : (
                        <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
                          {rec.activities.map((act, idx) => (
                            <div key={act.id} style={{ fontSize: '0.85rem', padding: '4px 0', borderBottom: idx < rec.activities.length - 1 ? '1px dashed #e2e8f0' : 'none' }}>
                              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: '0.5rem' }}>
                                <span><strong>{idx + 1}.</strong> {act.plannedActivity}</span>
                                <MisActivityStatusBadge status={act.activityStatus} />
                              </div>
                              {act.remarks && (
                                <div style={{ fontSize: '0.78rem', color: 'var(--text-secondary)', marginTop: '2px' }}>
                                  Remarks: {act.remarks}
                                </div>
                              )}
                            </div>
                          ))}
                        </div>
                      )}
                    </td>
                    <td style={{ padding: '10px 12px', fontSize: '0.78rem' }}>
                      <div style={{ marginBottom: '4px' }}>
                        <MisWorkflowBadge status={rec.workflowStatus} />
                      </div>
                      <div style={{ color: 'var(--text-secondary)' }}>Sub: {formatIstTime(rec.submittedAt)}</div>
                      {rec.resubmittedAt && <div style={{ color: '#047857', fontWeight: 600 }}>Resub: {formatIstTime(rec.resubmittedAt)}</div>}
                      {rec.reopenedByName && (
                        <div style={{ color: '#b45309' }}>
                          Reopened by {rec.reopenedByName} ({rec.reopenScope === 'ACTIVITY' ? 'Activities' : 'Status/Remarks'})
                        </div>
                      )}
                    </td>
                    <td style={{ padding: '10px 12px', textAlign: 'right' }}>
                      {rec.canReopen ? (
                        <Button
                          variant="secondary"
                          size="sm"
                          icon={RotateCcw}
                          onClick={() => setReopenTarget(rec)}
                        >
                          Reopen
                        </Button>
                      ) : (
                        <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                          {rec.isOwner ? 'Own Record' : '—'}
                        </span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Reopen Modal (Choice: Status & Remarks OR Planned Activities) */}
      <ReopenMisModal
        isOpen={Boolean(reopenTarget)}
        onClose={() => setReopenTarget(null)}
        record={reopenTarget}
        onConfirm={handleConfirmReopen}
        submitting={reopening}
      />

      {/* Unlock Missed Past Date Modal */}
      {unlockModalOpen && (
        <div className="modal-overlay" onClick={() => setUnlockModalOpen(false)}>
          <div className="modal-content" style={{ maxWidth: '480px' }} onClick={e => e.stopPropagation()}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem' }}>
              <h3 style={{ margin: 0, fontSize: '1.05rem', fontWeight: 700 }}>Unlock Missed Past Date</h3>
              <button type="button" onClick={() => setUnlockModalOpen(false)} style={{ background: 'none', border: 'none', cursor: 'pointer' }}>
                <X size={18} />
              </button>
            </div>
            <form onSubmit={handleUnlockMissedDate} style={{ display: 'flex', flexDirection: 'column', gap: '0.85rem' }}>
              <div>
                <label className="form-label">Employee *</label>
                <select
                  className="form-select"
                  value={unlockForm.userId}
                  onChange={e => setUnlockForm({ ...unlockForm, userId: e.target.value })}
                  required
                >
                  <option value="">Select Employee...</option>
                  {teamMembers
                    .filter(m => m.userId !== misContext?.userId && (misContext?.isManagerTier || m.misDepartmentCode === misContext?.departmentCode))
                    .map(m => (
                      <option key={m.userId} value={m.userId}>
                        {m.name} ({m.misDepartmentName || 'Unmapped'})
                      </option>
                    ))}
                </select>
              </div>
              <div>
                <label className="form-label">MIS Date *</label>
                <DatePicker
                  value={unlockForm.misDate}
                  max={misContext?.todayIst}
                  onChange={e => setUnlockForm({ ...unlockForm, misDate: e.target.value })}
                />
              </div>
              <div>
                <label className="form-label">Reason (Optional)</label>
                <input
                  type="text"
                  className="form-control"
                  placeholder="e.g. Missed yesterday's entry"
                  value={unlockForm.reason}
                  onChange={e => setUnlockForm({ ...unlockForm, reason: e.target.value })}
                />
              </div>
              <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.5rem', marginTop: '0.5rem' }}>
                <Button type="button" variant="secondary" onClick={() => setUnlockModalOpen(false)}>Cancel</Button>
                <Button type="submit" variant="primary" disabled={unlocking}>
                  {unlocking ? 'Unlocking...' : 'Unlock Date'}
                </Button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
