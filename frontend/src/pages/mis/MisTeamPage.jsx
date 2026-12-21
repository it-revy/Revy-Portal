import React, { useState, useEffect, useCallback } from 'react';
import { Users, RefreshCw, CheckCircle2, Save } from 'lucide-react';
import misService from '../../services/misService';
import { PageHeader, FilterBar, FilterField, Select, Button } from '../../components/ui';

export default function MisTeamPage() {
  const [members, setMembers] = useState([]);
  const [deptFilter, setDeptFilter] = useState('ALL');
  const [loading, setLoading] = useState(true);
  const [savingId, setSavingId] = useState(null);
  const [edits, setEdits] = useState({});
  const [error, setError] = useState(null);
  const [successMsg, setSuccessMsg] = useState(null);

  const loadMembers = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await misService.getTeamMembers(deptFilter);
      const list = res.data?.members || [];
      setMembers(list);
      const initEdits = {};
      list.forEach(m => {
        initEdits[m.userId] = {
          departmentCode: m.misDepartmentCode || 'LAB',
          roleCode: (m.misRoleCode && ['MIS_EMPLOYEE', 'MIS_DEPT_ADMIN', 'MIS_MANAGER'].includes(m.misRoleCode))
            ? m.misRoleCode
            : 'MIS_EMPLOYEE'
        };
      });
      setEdits(initEdits);
    } catch (err) {
      setError(err.response?.data?.message || 'Failed to load MIS team.');
    } finally {
      setLoading(false);
    }
  }, [deptFilter]);

  useEffect(() => {
    loadMembers();
  }, [loadMembers]);

  const handleSaveAssignment = async (userId) => {
    const cfg = edits[userId];
    if (!cfg) return;
    setSavingId(userId);
    setError(null);
    try {
      await misService.assignTeamMember({
        userId,
        departmentCode: cfg.departmentCode,
        roleCode: cfg.roleCode
      });
      setSuccessMsg('MIS department and role assignment saved.');
      setTimeout(() => setSuccessMsg(null), 3500);
      loadMembers();
    } catch (err) {
      setError(err.response?.data?.message || 'Failed to save assignment.');
    } finally {
      setSavingId(null);
    }
  };

  return (
    <div className="page-body">
      <PageHeader
        title="MIS Team & Department Mapping"
        subtitle="Map existing REVY Portal users into the 3 MIS departments (Lab, IT, Admin) and assign MIS roles without creating duplicate accounts."
        icon={Users}
        breadcrumbs={[
          { label: 'MIS', to: '/mis/daily' },
          { label: 'MIS Team & Depts' }
        ]}
        actions={
          <Button variant="secondary" icon={RefreshCw} onClick={loadMembers} disabled={loading}>
            Refresh
          </Button>
        }
      />

      <FilterBar>
        <FilterField label="Filter MIS Department">
          <Select
            size="md"
            value={deptFilter}
            onChange={e => setDeptFilter(e.target.value)}
            options={[
              { value: 'ALL', label: 'All Portal Users' },
              { value: 'LAB', label: 'Lab' },
              { value: 'IT', label: 'IT' },
              { value: 'ADMIN', label: 'Admin' }
            ]}
          />
        </FilterField>
      </FilterBar>

      {error && (
        <div style={{ padding: '0.85rem 1rem', background: '#fef2f2', border: '1px solid #fecaca', borderRadius: '8px', color: '#991b1b', margin: '1rem 0' }}>
          {error}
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
          <div style={{ padding: '2.5rem', textAlign: 'center', color: 'var(--text-muted)' }}>Loading portal users...</div>
        ) : (
          <div style={{ overflowX: 'auto' }}>
            <table className="revy-table" style={{ width: '100%', borderCollapse: 'collapse' }}>
              <thead>
                <tr style={{ background: '#f8fafc', borderBottom: '2px solid var(--color-border)', textAlign: 'left' }}>
                  <th style={{ padding: '10px 12px' }}>User / Employee</th>
                  <th style={{ padding: '10px 12px' }}>Current MIS Status</th>
                  <th style={{ padding: '10px 12px' }}>MIS Department (Lab / IT / Admin)</th>
                  <th style={{ padding: '10px 12px' }}>MIS Role</th>
                  <th style={{ padding: '10px 12px', textAlign: 'right' }}>Action</th>
                </tr>
              </thead>
              <tbody>
                {members.map(m => {
                  const rowEdit = edits[m.userId] || { departmentCode: 'LAB', roleCode: 'MIS_EMPLOYEE' };
                  return (
                    <tr key={m.userId} style={{ borderBottom: '1px solid #f1f5f9' }}>
                      <td style={{ padding: '10px 12px' }}>
                        <div style={{ fontWeight: 700 }}>{m.name}</div>
                        <div style={{ fontSize: '0.76rem', color: 'var(--text-muted)' }}>
                          @{m.username} {m.employeeId ? `• ${m.employeeId}` : ''} {m.bmsDepartment ? `• (${m.bmsDepartment})` : ''}
                        </div>
                      </td>
                      <td style={{ padding: '10px 12px', fontSize: '0.82rem' }}>
                        {m.misDepartmentName ? (
                          <span style={{ padding: '2px 8px', borderRadius: '4px', background: '#ecfdf5', color: '#047857', fontWeight: 600 }}>
                            {m.misDepartmentName} ({m.misRoleCode?.replace(/_/g, ' ')})
                          </span>
                        ) : (
                          <span style={{ color: 'var(--text-muted)', fontStyle: 'italic' }}>Not Assigned</span>
                        )}
                      </td>
                      <td style={{ padding: '10px 12px' }}>
                        <select
                          className="form-select"
                          value={rowEdit.departmentCode}
                          onChange={e => setEdits(prev => ({
                            ...prev,
                            [m.userId]: { ...rowEdit, departmentCode: e.target.value }
                          }))}
                        >
                          <option value="LAB">Lab</option>
                          <option value="IT">IT</option>
                          <option value="ADMIN">Admin</option>
                        </select>
                      </td>
                      <td style={{ padding: '10px 12px' }}>
                        <select
                          className="form-select"
                          value={rowEdit.roleCode}
                          onChange={e => setEdits(prev => ({
                            ...prev,
                            [m.userId]: { ...rowEdit, roleCode: e.target.value }
                          }))}
                        >
                          <option value="MIS_EMPLOYEE">MIS Employee</option>
                          <option value="MIS_DEPT_ADMIN">Department Admin</option>
                          <option value="MIS_MANAGER">MIS Admin</option>
                        </select>
                      </td>
                      <td style={{ padding: '10px 12px', textAlign: 'right' }}>
                        <Button
                          variant="primary"
                          size="sm"
                          icon={Save}
                          disabled={savingId === m.userId}
                          onClick={() => handleSaveAssignment(m.userId)}
                        >
                          {savingId === m.userId ? 'Saving...' : 'Assign'}
                        </Button>
                      </td>
                    </tr>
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
