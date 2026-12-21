import React, { useState, useEffect, useCallback } from 'react';
import { useSearchParams } from 'react-router-dom';
import {
  CalendarDays,
  Plus,
  Trash2,
  Send,
  Save,
  Lock,
  AlertTriangle,
  CheckCircle2,
  RefreshCw,
  Clock
} from 'lucide-react';
import misService from '../../services/misService';
import { PageHeader, Button, DatePicker } from '../../components/ui';
import { MisWorkflowBadge, formatIstTime } from '../../components/mis/MisStatusPill';

const emptyRow = (sortOrder = 1) => ({
  id: null,
  sortOrder,
  plannedActivity: '',
  activityStatus: 'Pending',
  remarks: ''
});

export default function MisDailyEntryPage({ misContext }) {
  const [searchParams, setSearchParams] = useSearchParams();
  const initialDate = searchParams.get('date') || misContext?.todayIst || new Date().toISOString().slice(0, 10);

  const [selectedDate, setSelectedDate] = useState(initialDate);
  const [todayIst, setTodayIst] = useState(misContext?.todayIst || initialDate);
  const [record, setRecord] = useState(null);
  const [rows, setRows] = useState([emptyRow(1)]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(null);
  const [successMsg, setSuccessMsg] = useState(null);

  const loadRecordForDate = useCallback(async (dateVal) => {
    setLoading(true);
    setError(null);
    try {
      const res = await misService.getMyRecordByDate(dateVal);
      const serverToday = res.data?.todayIst || misContext?.todayIst;
      if (serverToday) setTodayIst(serverToday);
      const rec = res.data?.record || null;
      setRecord(rec);
      if (rec && Array.isArray(rec.activities) && rec.activities.length > 0) {
        setRows(
          rec.activities.map((a, idx) => ({
            id: a.id,
            sortOrder: a.sortOrder || idx + 1,
            plannedActivity: a.plannedActivity || '',
            activityStatus: a.activityStatus || 'Pending',
            remarks: a.remarks || ''
          }))
        );
      } else {
        setRows([emptyRow(1)]);
      }
    } catch (err) {
      setError(err.response?.data?.message || 'Failed to load MIS entry.');
    } finally {
      setLoading(false);
    }
  }, [misContext?.todayIst]);

  useEffect(() => {
    if (!searchParams.get('date') && misContext?.todayIst) {
      setSelectedDate(misContext.todayIst);
      setTodayIst(misContext.todayIst);
    }
  }, [searchParams, misContext?.todayIst]);

  useEffect(() => {
    loadRecordForDate(selectedDate);
  }, [selectedDate, loadRecordForDate]);

  const handleDateChange = (e) => {
    const val = e.target.value;
    if (!val) return;
    if (todayIst && val > todayIst) {
      setError(`Future dates (${val}) are not allowed. Only today's date (${todayIst}) or past dates can be viewed.`);
      return;
    }
    setSelectedDate(val);
    setSearchParams({ date: val });
    setSuccessMsg(null);
  };

  const isFutureDate = Boolean(todayIst && selectedDate > todayIst);
  const isPastWithoutRecord = !record && selectedDate < todayIst;
  const canEditActivities = isFutureDate ? false : (record ? Boolean(record.canEditActivities) : !isPastWithoutRecord);
  const canEditStatusRemarks = isFutureDate ? false : (record ? Boolean(record.canEditStatusRemarks) : !isPastWithoutRecord);
  const isReopened = record?.workflowStatus === 'Reopened for Correction';

  const handleAddRow = () => {
    if (!canEditActivities) return;
    setRows(prev => [...prev, emptyRow(prev.length + 1)]);
  };

  const handleRemoveRow = (idx) => {
    if (!canEditActivities || rows.length <= 1) return;
    setRows(prev => prev.filter((_, i) => i !== idx).map((r, i) => ({ ...r, sortOrder: i + 1 })));
  };

  const handleRowChange = (idx, field, val) => {
    setRows(prev =>
      prev.map((row, i) => (i === idx ? { ...row, [field]: val } : row))
    );
  };

  const showSuccess = (msg) => {
    setSuccessMsg(msg);
    setTimeout(() => setSuccessMsg(null), 4500);
  };

  // Save Draft OR Submit new record
  const handleSaveOrSubmit = async (submitNow) => {
    const validRows = rows.filter(r => r.plannedActivity.trim() !== '');
    if (validRows.length === 0) {
      setError('Please enter at least one Planned Activity.');
      return;
    }

    setSaving(true);
    setError(null);
    try {
      const payloadActivities = validRows.map((r, idx) => ({
        id: r.id || undefined,
        sortOrder: idx + 1,
        plannedActivity: r.plannedActivity.trim(),
        activityStatus: r.activityStatus || 'Pending',
        remarks: r.remarks?.trim() || ''
      }));

      if (!record) {
        const res = await misService.saveOrSubmitRecord({
          misDate: selectedDate,
          activities: payloadActivities,
          submit: submitNow
        });
        setRecord(res.data.record);
        showSuccess(submitNow ? 'Daily MIS submitted! Planned activities are now locked.' : 'Draft saved successfully.');
      } else if (canEditActivities) {
        // Save activities first
        await misService.updateActivities(record.id, payloadActivities);
        if (submitNow) {
          const subRes = await misService.submitOrResubmit(record.id);
          setRecord(subRes.data.record);
          showSuccess(isReopened ? 'Corrected MIS resubmitted successfully!' : 'Daily MIS submitted!');
        } else {
          await loadRecordForDate(selectedDate);
          showSuccess('Planned activities saved.');
        }
      }
      await loadRecordForDate(selectedDate);
    } catch (err) {
      setError(err.response?.data?.message || err.response?.data?.detail || 'Failed to save MIS.');
    } finally {
      setSaving(false);
    }
  };

  // Update Status & Remarks (after submission or when Reopened for STATUS_REMARKS)
  const handleSaveStatusRemarks = async (resubmitAfter = false) => {
    if (!record) return;
    setSaving(true);
    setError(null);
    try {
      const items = rows
        .filter(r => r.id)
        .map(r => ({
          activityId: r.id,
          activityStatus: r.activityStatus || 'Pending',
          remarks: r.remarks?.trim() || ''
        }));

      await misService.updateStatusAndRemarks(record.id, items, !resubmitAfter);
      if (resubmitAfter && record.canResubmit) {
        await misService.submitOrResubmit(record.id);
        showSuccess('Status & Remarks updated and MIS resubmitted!');
      } else {
        showSuccess('Status & Remarks submitted and locked.');
      }
      await loadRecordForDate(selectedDate);
    } catch (err) {
      setError(err.response?.data?.message || err.response?.data?.detail || 'Failed to update status/remarks.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="page-body">
      <PageHeader
        title="Daily MIS Entry"
        subtitle={`Department: ${misContext?.departmentName || 'Unassigned'} • Daily reset at 12:00 AM IST (Current Date: ${todayIst})`}
        icon={CalendarDays}
        breadcrumbs={[
          { label: 'MIS', to: '/mis/daily' },
          { label: 'Daily MIS Entry' }
        ]}
        actions={
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', flexWrap: 'wrap' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
              <span style={{ fontSize: '0.8rem', fontWeight: 600, color: 'var(--text-secondary)' }}>MIS Date:</span>
              <DatePicker value={selectedDate} max={todayIst} onChange={handleDateChange} />
            </div>
            {record && <MisWorkflowBadge status={record.workflowStatus} />}
          </div>
        }
      />

      {/* Department warning if not mapped yet */}
      {!misContext?.departmentId && (
        <div style={{ padding: '0.9rem 1rem', background: '#fffbeb', border: '1px solid #fde68a', borderRadius: '8px', color: '#92400e', marginBottom: '1rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <AlertTriangle size={18} />
          <span>Your account is not yet assigned to Lab, IT, or Admin in MIS. Ask MIS Admin / IT Admin / Director to assign your department in <strong>MIS Team &amp; Depts</strong>.</span>
        </div>
      )}

      {/* Reopened Banner */}
      {isReopened && (
        <div style={{ padding: '0.9rem 1rem', background: '#fffbeb', border: '1px solid #f59e0b', borderRadius: '8px', color: '#92400e', marginBottom: '1rem', display: 'flex', alignItems: 'flex-start', gap: '0.65rem' }}>
          <AlertTriangle size={18} style={{ flexShrink: 0, marginTop: '2px' }} />
          <div>
            <div style={{ fontWeight: 700, fontSize: '0.92rem' }}>
              Reopened for Correction ({record.reopenScope === 'ACTIVITY' ? 'Planned Activities' : 'Status & Remarks'})
            </div>
            <div style={{ fontSize: '0.82rem', marginTop: '2px' }}>
              Reopened by <strong>{record.reopenedByName || 'Senior'}</strong> on {formatIstTime(record.reopenedAt)}.
              {record.reopenReason ? ` Reason: "${record.reopenReason}"` : ''} Please make your updates and click <strong>Resubmit MIS</strong>.
            </div>
          </div>
        </div>
      )}

      {/* Lock Notice */}
      {record && record.lockReason && !isReopened && (
        <div style={{ padding: '0.75rem 1rem', background: '#f8fafc', border: '1px solid var(--color-border)', borderRadius: '8px', color: 'var(--text-secondary)', marginBottom: '1rem', display: 'flex', alignItems: 'center', gap: '0.5rem', fontSize: '0.85rem' }}>
          <Lock size={15} />
          <span>{record.lockReason}</span>
        </div>
      )}

      {isFutureDate && (
        <div style={{ padding: '1rem', background: '#fef2f2', border: '1px solid #fecaca', borderRadius: '8px', color: '#991b1b', marginBottom: '1rem', display: 'flex', alignItems: 'center', gap: '0.5rem', fontSize: '0.875rem' }}>
          <Lock size={16} />
          <span>Future-date MIS entries ({selectedDate}) are not allowed. Please select today&apos;s date ({todayIst}).</span>
        </div>
      )}

      {isPastWithoutRecord && (
        <div style={{ padding: '1rem', background: '#fef2f2', border: '1px solid #fecaca', borderRadius: '8px', color: '#991b1b', marginBottom: '1rem', display: 'flex', alignItems: 'center', gap: '0.5rem', fontSize: '0.875rem' }}>
          <Lock size={16} />
          <span>No MIS was submitted for {selectedDate}. Direct past-date creation closes at 12:00 AM IST. Ask your Department Admin or MIS Admin to unlock/reopen this date if needed.</span>
        </div>
      )}

      {error && (
        <div style={{ padding: '0.85rem 1rem', background: '#fef2f2', border: '1px solid #fecaca', borderRadius: '8px', color: '#991b1b', marginBottom: '1rem', fontSize: '0.875rem' }}>
          {error}
        </div>
      )}

      {successMsg && (
        <div style={{ padding: '0.85rem 1rem', background: '#ecfdf5', border: '1px solid #a7f3d0', borderRadius: '8px', color: '#065f46', marginBottom: '1rem', display: 'flex', alignItems: 'center', gap: '0.5rem', fontSize: '0.875rem' }}>
          <CheckCircle2 size={17} />
          <span>{successMsg}</span>
        </div>
      )}

      {/* Main Entry Table Card */}
      <div className="glass-panel" style={{ padding: '1.25rem' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem', flexWrap: 'wrap', gap: '0.75rem' }}>
          <div>
            <h3 style={{ margin: 0, fontSize: '1.05rem', fontWeight: 700 }}>
              Planned Activities &amp; Progress ({selectedDate})
            </h3>
            <span style={{ fontSize: '0.78rem', color: 'var(--text-muted)' }}>
              {record?.misCode ? `${record.misCode} • ` : ''}
              {record?.submittedAt ? `Submitted: ${formatIstTime(record.submittedAt)}` : 'Not yet submitted'}
              {record?.resubmittedAt ? ` • Resubmitted: ${formatIstTime(record.resubmittedAt)}` : ''}
            </span>
          </div>
        </div>

        {loading ? (
          <div style={{ padding: '3rem', textAlign: 'center', color: 'var(--text-secondary)' }}>
            <RefreshCw size={22} className="spin" style={{ margin: '0 auto 0.5rem', display: 'block' }} />
            Loading daily MIS...
          </div>
        ) : (
          <div style={{ overflowX: 'auto' }}>
            <table className="revy-table" style={{ width: '100%', borderCollapse: 'collapse' }}>
              <thead>
                <tr style={{ background: '#f8fafc', borderBottom: '2px solid var(--color-border)', textAlign: 'left' }}>
                  <th style={{ padding: '10px 12px', width: '48px' }}>#</th>
                  <th style={{ padding: '10px 12px', minWidth: '340px' }}>
                    Experiment / Activity Planned { !canEditActivities && <Lock size={12} style={{ display: 'inline', marginLeft: '4px', color: 'var(--text-muted)' }} /> }
                  </th>
                  <th style={{ padding: '10px 12px', width: '170px' }}>
                    Activity Status { !canEditStatusRemarks && <Lock size={12} style={{ display: 'inline', marginLeft: '4px', color: 'var(--text-muted)' }} /> }
                  </th>
                  <th style={{ padding: '10px 12px', minWidth: '240px' }}>
                    Remarks { !canEditStatusRemarks && <Lock size={12} style={{ display: 'inline', marginLeft: '4px', color: 'var(--text-muted)' }} /> }
                  </th>
                  {canEditActivities && <th style={{ padding: '10px 12px', width: '64px', textAlign: 'center' }}>Remove</th>}
                </tr>
              </thead>
              <tbody>
                {rows.map((row, idx) => (
                  <tr key={row.id || `new-${idx}`} style={{ borderBottom: '1px solid #f1f5f9', verticalAlign: 'top' }}>
                    <td style={{ padding: '10px 12px', fontWeight: 700, color: 'var(--text-secondary)' }}>
                      {idx + 1}.
                    </td>
                    <td style={{ padding: '8px 12px' }}>
                      {canEditActivities ? (
                        <textarea
                          className="form-control"
                          rows={2}
                          placeholder={`Describe planned activity #${idx + 1}...`}
                          value={row.plannedActivity}
                          onChange={e => handleRowChange(idx, 'plannedActivity', e.target.value)}
                          style={{ width: '100%', resize: 'vertical' }}
                        />
                      ) : (
                        <div style={{ padding: '6px 8px', background: '#f8fafc', borderRadius: '6px', border: '1px solid #e2e8f0', fontSize: '0.875rem', whiteSpace: 'pre-wrap' }}>
                          {row.plannedActivity || '—'}
                        </div>
                      )}
                    </td>
                    <td style={{ padding: '8px 12px' }}>
                      <select
                        className="form-select"
                        value={row.activityStatus}
                        disabled={!canEditStatusRemarks && !(canEditActivities && !row.id)}
                        onChange={e => handleRowChange(idx, 'activityStatus', e.target.value)}
                      >
                        <option value="Pending">Pending</option>
                        <option value="In Progress">In Progress</option>
                        <option value="Complete">Complete</option>
                      </select>
                    </td>
                    <td style={{ padding: '8px 12px' }}>
                      {canEditStatusRemarks || (canEditActivities && !row.id) ? (
                        <input
                          type="text"
                          className="form-control"
                          placeholder="Add progress remarks..."
                          value={row.remarks}
                          onChange={e => handleRowChange(idx, 'remarks', e.target.value)}
                        />
                      ) : (
                        <div style={{ padding: '6px 8px', background: '#f8fafc', borderRadius: '6px', border: '1px solid #e2e8f0', fontSize: '0.85rem', color: row.remarks ? 'var(--text-primary)' : 'var(--text-muted)' }}>
                          {row.remarks || '—'}
                        </div>
                      )}
                    </td>
                    {canEditActivities && (
                      <td style={{ padding: '8px 12px', textAlign: 'center' }}>
                        <button
                          type="button"
                          onClick={() => handleRemoveRow(idx)}
                          disabled={rows.length <= 1}
                          style={{ background: 'none', border: 'none', color: rows.length <= 1 ? '#cbd5e1' : '#dc2626', cursor: rows.length <= 1 ? 'not-allowed' : 'pointer', padding: '6px' }}
                          title="Remove row"
                        >
                          <Trash2 size={16} />
                        </button>
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {/* Action Footer */}
        <div style={{ marginTop: '1.25rem', paddingTop: '1rem', borderTop: '1px solid var(--color-border)', display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.75rem' }}>
          <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)', display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
            <Clock size={14} />
            <span>After submission, Planned Activities, Status, and Remarks are locked and can only be edited when reopened by your department administrator.</span>
          </div>

          <div style={{ display: 'flex', gap: '0.65rem', flexWrap: 'wrap' }}>
            {canEditActivities && (
              <Button type="button" variant="secondary" icon={Plus} onClick={handleAddRow}>
                Add Activity Row
              </Button>
            )}

            {/* Draft / Initial Submit */}
            {(!record || record.workflowStatus === 'Draft') && canEditActivities && (
              <>
                <Button type="button" variant="secondary" icon={Save} disabled={saving} onClick={() => handleSaveOrSubmit(false)}>
                  {saving ? 'Saving...' : 'Save Draft'}
                </Button>
                <Button type="button" variant="primary" icon={Send} disabled={saving} onClick={() => handleSaveOrSubmit(true)}>
                  {saving ? 'Submitting...' : 'Submit MIS'}
                </Button>
              </>
            )}

            {/* Submitted / Resubmitted same-day Status & Remarks update */}
            {record && (record.workflowStatus === 'Submitted' || record.workflowStatus === 'Resubmitted') && canEditStatusRemarks && (
              <Button type="button" variant="primary" icon={Send} disabled={saving} onClick={() => handleSaveStatusRemarks(false)}>
                {saving ? 'Submitting...' : 'Submit Status & Remarks'}
              </Button>
            )}

            {/* Reopened for Correction -> Save & Resubmit */}
            {isReopened && (
              <>
                {record.reopenScope === 'ACTIVITY' ? (
                  <Button type="button" variant="primary" icon={Send} disabled={saving} onClick={() => handleSaveOrSubmit(true)}>
                    {saving ? 'Resubmitting...' : 'Save & Resubmit MIS'}
                  </Button>
                ) : (
                  <Button type="button" variant="primary" icon={Send} disabled={saving} onClick={() => handleSaveStatusRemarks(true)}>
                    {saving ? 'Resubmitting...' : 'Save & Resubmit MIS'}
                  </Button>
                )}
              </>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
