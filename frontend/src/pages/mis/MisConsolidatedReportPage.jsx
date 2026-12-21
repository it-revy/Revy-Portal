import React, { useState, useEffect, useCallback } from 'react';
import {
  FileSpreadsheet,
  RefreshCw,
  UserX,
  Trash2,
  RotateCcw,
  X
} from 'lucide-react';
import misService from '../../services/misService';
import { PageHeader, FilterBar, FilterField, Select, DatePicker, Button } from '../../components/ui';
import { MisWorkflowBadge, MisActivityStatusBadge } from '../../components/mis/MisStatusPill';
import ReopenMisModal from '../../components/mis/ReopenMisModal';

export default function MisConsolidatedReportPage({ misContext }) {
  const isManagerView = Boolean(misContext?.canViewAllDepartments);
  const canMarkAbsence = Boolean(misContext?.canMarkAbsence);

  const [misDate, setMisDate] = useState(misContext?.todayIst || new Date().toISOString().slice(0, 10));
  const [departmentFilter, setDepartmentFilter] = useState(isManagerView ? 'ALL' : (misContext?.departmentCode || 'ALL'));
  const [report, setReport] = useState(null);
  const [teamMembers, setTeamMembers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  // Reopen Modal
  const [reopenTarget, setReopenTarget] = useState(null);
  const [reopening, setReopening] = useState(false);

  // Absence Modal (Director / Manager)
  const [absenceModalOpen, setAbsenceModalOpen] = useState(false);
  const [absenceForm, setAbsenceForm] = useState({
    userId: '',
    reason: '',
    preApproved: true
  });
  const [savingAbsence, setSavingAbsence] = useState(false);

  const loadReport = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await misService.getConsolidatedReport({
        misDate,
        department: departmentFilter
      });
      setReport(res.data?.report || null);
      if (canMarkAbsence) {
        const teamRes = await misService.getTeamMembers('ALL');
        setTeamMembers(teamRes.data?.members || []);
      }
    } catch (err) {
      setError(err.response?.data?.message || 'Failed to load Daily Work Plan & Update Report.');
    } finally {
      setLoading(false);
    }
  }, [misDate, departmentFilter, canMarkAbsence]);

  useEffect(() => {
    loadReport();
  }, [loadReport]);

  const handleConfirmReopen = async (recordId, reopenScope, reason) => {
    setReopening(true);
    try {
      await misService.reopenRecord(recordId, reopenScope, reason);
      setReopenTarget(null);
      loadReport();
    } catch (err) {
      setError(err.response?.data?.message || 'Failed to reopen MIS.');
    } finally {
      setReopening(false);
    }
  };

  const handleMarkAbsence = async (e) => {
    e.preventDefault();
    if (!absenceForm.userId || !absenceForm.reason.trim()) return;
    setSavingAbsence(true);
    try {
      await misService.markAbsence({
        userId: absenceForm.userId,
        absenceDate: misDate,
        reason: absenceForm.reason.trim(),
        preApproved: Boolean(absenceForm.preApproved)
      });
      setAbsenceModalOpen(false);
      setAbsenceForm({ userId: '', reason: '', preApproved: true });
      loadReport();
    } catch (err) {
      setError(err.response?.data?.message || 'Failed to mark absence.');
    } finally {
      setSavingAbsence(false);
    }
  };

  const handleRemoveAbsence = async (absenceId) => {
    try {
      await misService.removeAbsence(absenceId);
      loadReport();
    } catch (err) {
      setError(err.response?.data?.message || 'Failed to remove absence.');
    }
  };

  return (
    <div className="page-body">
      <PageHeader
        title="Daily Work Plan & Update Report"
        subtitle={`REVY Consolidated MIS Format • Date: ${misDate}`}
        icon={FileSpreadsheet}
        breadcrumbs={[
          { label: 'MIS', to: '/mis/daily' },
          { label: 'Daily Plan Report' }
        ]}
        actions={
          <div style={{ display: 'flex', gap: '0.5rem' }}>
            {canMarkAbsence && (
              <Button variant="secondary" icon={UserX} onClick={() => setAbsenceModalOpen(true)}>
                Mark Absence
              </Button>
            )}
            <Button variant="secondary" icon={RefreshCw} onClick={loadReport} disabled={loading}>
              Refresh
            </Button>
          </div>
        }
      />

      <FilterBar>
        <div style={{ display: 'flex', gap: '0.75rem', alignItems: 'center', flexWrap: 'wrap' }}>
          <FilterField label="Report Date">
            <DatePicker value={misDate} onChange={e => setMisDate(e.target.value)} />
          </FilterField>

          {isManagerView && (
            <FilterField label="Department">
              <Select
                size="md"
                value={departmentFilter}
                onChange={e => setDepartmentFilter(e.target.value)}
                options={[
                  { value: 'ALL', label: 'All Departments (Lab, IT, Admin)' },
                  { value: 'LAB', label: 'Lab' },
                  { value: 'IT', label: 'IT' },
                  { value: 'ADMIN', label: 'Admin' }
                ]}
              />
            </FilterField>
          )}
        </div>
      </FilterBar>

      {error && (
        <div style={{ padding: '0.85rem 1rem', background: '#fef2f2', border: '1px solid #fecaca', borderRadius: '8px', color: '#991b1b', margin: '1rem 0' }}>
          {error}
        </div>
      )}

      {loading ? (
        <div className="glass-panel" style={{ padding: '3rem', textAlign: 'center', marginTop: '1rem', color: 'var(--text-muted)' }}>
          Loading daily report...
        </div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem', marginTop: '1rem' }}>
          {(report?.departments || []).map(deptGroup => (
            <div key={deptGroup.departmentCode} className="glass-panel" style={{ padding: '1rem', overflowX: 'auto' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.75rem' }}>
                <h3 style={{ margin: 0, fontSize: '1rem', fontWeight: 700, color: 'var(--text-primary)' }}>
                  Department: {deptGroup.departmentName} ({deptGroup.entries.length} entries)
                </h3>
                <span style={{ fontSize: '0.78rem', color: 'var(--text-muted)' }}>Date: {report?.misDate}</span>
              </div>

              <table style={{ width: '100%', borderCollapse: 'collapse', border: '1px solid #cbd5e1', fontSize: '0.86rem' }}>
                <thead>
                  <tr style={{ background: '#f8fafc', borderBottom: '2px solid #94a3b8' }}>
                    <th style={{ padding: '8px 12px', border: '1px solid #cbd5e1', textAlign: 'left', width: '44%' }}>
                      Experiment / Activity Planned
                    </th>
                    <th style={{ padding: '8px 12px', border: '1px solid #cbd5e1', textAlign: 'center', width: '15%' }}>
                      Assigned To
                    </th>
                    <th style={{ padding: '8px 12px', border: '1px solid #cbd5e1', textAlign: 'center', width: '15%' }}>
                      Progress Update
                    </th>
                    <th style={{ padding: '8px 12px', border: '1px solid #cbd5e1', textAlign: 'left', width: '26%' }}>
                      Remarks
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {deptGroup.entries.length === 0 ? (
                    <tr>
                      <td colSpan={4} style={{ padding: '1.25rem', textAlign: 'center', color: 'var(--text-muted)', border: '1px solid #cbd5e1' }}>
                        No MIS entries submitted for {deptGroup.departmentName} on {report?.misDate}.
                      </td>
                    </tr>
                  ) : (
                    deptGroup.entries.map(entry => (
                      <tr key={entry.id} style={{ borderBottom: '1px solid #cbd5e1', verticalAlign: 'middle' }}>
                        {/* Grouped Numbered Activities */}
                        <td style={{ padding: '10px 12px', border: '1px solid #cbd5e1', verticalAlign: 'top' }}>
                          {(entry.activities || []).map((act, idx) => (
                            <div key={act.id} style={{ marginBottom: idx < entry.activities.length - 1 ? '4px' : 0, lineHeight: 1.45 }}>
                              <strong>{idx + 1}.</strong> {act.plannedActivity}
                            </div>
                          ))}
                        </td>

                        {/* Assigned To */}
                        <td style={{ padding: '10px 12px', border: '1px solid #cbd5e1', textAlign: 'center', fontWeight: 600 }}>
                          <div>{entry.ownerName}</div>
                          <div style={{ marginTop: '4px' }}>
                            <MisWorkflowBadge status={entry.workflowStatus} />
                          </div>
                          {entry.canReopen && (
                            <div style={{ marginTop: '6px' }}>
                              <button
                                type="button"
                                onClick={() => setReopenTarget(entry)}
                                className="btn btn-secondary"
                                style={{ padding: '2px 7px', fontSize: '0.72rem', display: 'inline-flex', alignItems: 'center', gap: '3px' }}
                              >
                                <RotateCcw size={11} /> Reopen
                              </button>
                            </div>
                          )}
                        </td>

                        {/* Progress Update (per activity line) */}
                        <td style={{ padding: '10px 12px', border: '1px solid #cbd5e1', verticalAlign: 'top', textAlign: 'center' }}>
                          <div style={{ display: 'flex', flexDirection: 'column', gap: '5px', alignItems: 'center' }}>
                            {(entry.activities || []).map((act, idx) => (
                              <div key={act.id} style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>
                                <span style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>{idx + 1}.</span>
                                <MisActivityStatusBadge status={act.activityStatus} />
                              </div>
                            ))}
                          </div>
                        </td>

                        {/* Remarks (per activity line) */}
                        <td style={{ padding: '10px 12px', border: '1px solid #cbd5e1', verticalAlign: 'top' }}>
                          {(entry.activities || []).map((act, idx) => (
                            <div key={act.id} style={{ marginBottom: idx < entry.activities.length - 1 ? '4px' : 0, color: act.remarks ? 'var(--text-primary)' : 'var(--text-muted)' }}>
                              <span style={{ fontSize: '0.75rem', fontWeight: 600 }}>{idx + 1}.</span> {act.remarks || '—'}
                            </div>
                          ))}
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          ))}

          {/* Absence Section (matching Excel screenshot bottom rows) */}
          <div className="glass-panel" style={{ padding: '1rem', overflowX: 'auto' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.65rem' }}>
              <h3 style={{ margin: 0, fontSize: '0.95rem', fontWeight: 700 }}>
                Absences / On Leave ({report?.misDate})
              </h3>
              {canMarkAbsence && (
                <Button variant="secondary" size="sm" icon={UserX} onClick={() => setAbsenceModalOpen(true)}>
                  Add Absence
                </Button>
              )}
            </div>

            <table style={{ width: '100%', borderCollapse: 'collapse', border: '1px solid #cbd5e1', fontSize: '0.86rem' }}>
              <thead>
                <tr style={{ background: '#f8fafc', borderBottom: '2px solid #94a3b8' }}>
                  <th style={{ padding: '8px 12px', border: '1px solid #cbd5e1', textAlign: 'left', width: '25%' }}>Employee Name</th>
                  <th style={{ padding: '8px 12px', border: '1px solid #cbd5e1', textAlign: 'left', width: '20%' }}>Department</th>
                  <th style={{ padding: '8px 12px', border: '1px solid #cbd5e1', textAlign: 'left', width: '35%' }}>Reason for Absence</th>
                  <th style={{ padding: '8px 12px', border: '1px solid #cbd5e1', textAlign: 'center', width: '15%' }}>Pre-approved / Informed (Yes/No)</th>
                  {canMarkAbsence && <th style={{ padding: '8px 12px', border: '1px solid #cbd5e1', textAlign: 'center', width: '5%' }}>Action</th>}
                </tr>
              </thead>
              <tbody>
                {(report?.absences || []).length === 0 ? (
                  <tr>
                    <td colSpan={canMarkAbsence ? 5 : 4} style={{ padding: '0.9rem', textAlign: 'center', color: 'var(--text-muted)', border: '1px solid #cbd5e1' }}>
                      No absences recorded for {report?.misDate}.
                    </td>
                  </tr>
                ) : (
                  report.absences.map(ab => (
                    <tr key={ab.id} style={{ borderBottom: '1px solid #cbd5e1' }}>
                      <td style={{ padding: '8px 12px', border: '1px solid #cbd5e1', fontWeight: 600 }}>{ab.employeeName}</td>
                      <td style={{ padding: '8px 12px', border: '1px solid #cbd5e1' }}>{ab.departmentName}</td>
                      <td style={{ padding: '8px 12px', border: '1px solid #cbd5e1' }}>{ab.reason}</td>
                      <td style={{ padding: '8px 12px', border: '1px solid #cbd5e1', textAlign: 'center', fontWeight: 700, color: ab.preApproved ? '#166534' : '#b91c1c' }}>
                        {ab.preApproved ? 'Yes' : 'No'}
                      </td>
                      {canMarkAbsence && (
                        <td style={{ padding: '8px 12px', border: '1px solid #cbd5e1', textAlign: 'center' }}>
                          <button
                            type="button"
                            onClick={() => handleRemoveAbsence(ab.id)}
                            style={{ background: 'none', border: 'none', color: '#dc2626', cursor: 'pointer' }}
                            title="Remove Absence"
                          >
                            <Trash2 size={14} />
                          </button>
                        </td>
                      )}
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}

      <ReopenMisModal
        isOpen={Boolean(reopenTarget)}
        onClose={() => setReopenTarget(null)}
        record={reopenTarget}
        onConfirm={handleConfirmReopen}
        submitting={reopening}
      />

      {/* Mark Absence Modal (Director / Manager) */}
      {absenceModalOpen && (
        <div className="modal-overlay" onClick={() => setAbsenceModalOpen(false)}>
          <div className="modal-content" style={{ maxWidth: '460px' }} onClick={e => e.stopPropagation()}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem' }}>
              <h3 style={{ margin: 0, fontSize: '1.05rem', fontWeight: 700 }}>Mark Absence ({misDate})</h3>
              <button type="button" onClick={() => setAbsenceModalOpen(false)} style={{ background: 'none', border: 'none', cursor: 'pointer' }}>
                <X size={18} />
              </button>
            </div>
            <form onSubmit={handleMarkAbsence} style={{ display: 'flex', flexDirection: 'column', gap: '0.85rem' }}>
              <div>
                <label className="form-label">Employee *</label>
                <select
                  className="form-select"
                  value={absenceForm.userId}
                  onChange={e => setAbsenceForm({ ...absenceForm, userId: e.target.value })}
                  required
                >
                  <option value="">Select Employee...</option>
                  {teamMembers.map(m => (
                    <option key={m.userId} value={m.userId}>
                      {m.name} ({m.misDepartmentName || 'Unassigned'})
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="form-label">Reason for Absence *</label>
                <input
                  type="text"
                  className="form-control"
                  placeholder="e.g. Casual Leave, Medical, Personal Work"
                  value={absenceForm.reason}
                  onChange={e => setAbsenceForm({ ...absenceForm, reason: e.target.value })}
                  required
                />
              </div>
              <div>
                <label className="form-label">Pre-approved / Informed? *</label>
                <select
                  className="form-select"
                  value={absenceForm.preApproved ? 'YES' : 'NO'}
                  onChange={e => setAbsenceForm({ ...absenceForm, preApproved: e.target.value === 'YES' })}
                >
                  <option value="YES">Yes</option>
                  <option value="NO">No</option>
                </select>
              </div>
              <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.5rem', marginTop: '0.5rem' }}>
                <Button type="button" variant="secondary" onClick={() => setAbsenceModalOpen(false)}>Cancel</Button>
                <Button type="submit" variant="primary" disabled={savingAbsence}>
                  {savingAbsence ? 'Saving...' : 'Save Absence'}
                </Button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
