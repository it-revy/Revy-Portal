import React, { useState } from 'react';
import { RotateCcw, X, AlertCircle } from 'lucide-react';
import { Button } from '../ui';

export default function ReopenMisModal({
  isOpen,
  onClose,
  record,
  onConfirm,
  submitting = false
}) {
  const [reopenScope, setReopenScope] = useState('STATUS_REMARKS');
  const [reason, setReason] = useState('');

  if (!isOpen || !record) return null;

  const handleSubmit = (e) => {
    e.preventDefault();
    onConfirm(record.id, reopenScope, reason.trim());
  };

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal-content" style={{ maxWidth: '520px' }} onClick={e => e.stopPropagation()}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem' }}>
          <h3 style={{ margin: 0, fontSize: '1.1rem', fontWeight: 700, display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <RotateCcw size={18} color="#d97706" />
            <span>Reopen MIS for Correction</span>
          </h3>
          <button type="button" onClick={onClose} style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'var(--text-muted)' }}>
            <X size={18} />
          </button>
        </div>

        <div style={{ padding: '0.75rem 1rem', background: '#fffbeb', border: '1px solid #fde68a', borderRadius: '6px', marginBottom: '1rem', fontSize: '0.85rem', color: '#92400e', display: 'flex', gap: '0.5rem' }}>
          <AlertCircle size={16} style={{ flexShrink: 0, marginTop: '2px' }} />
          <div>
            Reopening <strong>{record.ownerName}</strong>&apos;s MIS for <strong>{record.misDate}</strong>. Only the owner can edit and resubmit it after reopening.
          </div>
        </div>

        <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
          <div>
            <label className="form-label" style={{ fontWeight: 600 }}>Select Reopen Choice *</label>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem', marginTop: '0.25rem' }}>
              <label style={{
                display: 'flex',
                alignItems: 'flex-start',
                gap: '0.6rem',
                padding: '0.75rem',
                borderRadius: '6px',
                border: reopenScope === 'STATUS_REMARKS' ? '2px solid var(--accent-primary)' : '1px solid var(--color-border)',
                background: reopenScope === 'STATUS_REMARKS' ? '#eff6ff' : '#ffffff',
                cursor: 'pointer'
              }}>
                <input
                  type="radio"
                  name="reopenScope"
                  value="STATUS_REMARKS"
                  checked={reopenScope === 'STATUS_REMARKS'}
                  onChange={() => setReopenScope('STATUS_REMARKS')}
                  style={{ marginTop: '3px' }}
                />
                <div>
                  <div style={{ fontWeight: 600, fontSize: '0.9rem' }}>Status &amp; Remarks Only</div>
                  <div style={{ fontSize: '0.78rem', color: 'var(--text-secondary)' }}>
                    Employee can fill missing Status (Pending / In Progress / Complete) and Remarks. Planned Activities remain locked.
                  </div>
                </div>
              </label>

              <label style={{
                display: 'flex',
                alignItems: 'flex-start',
                gap: '0.6rem',
                padding: '0.75rem',
                borderRadius: '6px',
                border: reopenScope === 'ACTIVITY' ? '2px solid var(--accent-primary)' : '1px solid var(--color-border)',
                background: reopenScope === 'ACTIVITY' ? '#eff6ff' : '#ffffff',
                cursor: 'pointer'
              }}>
                <input
                  type="radio"
                  name="reopenScope"
                  value="ACTIVITY"
                  checked={reopenScope === 'ACTIVITY'}
                  onChange={() => setReopenScope('ACTIVITY')}
                  style={{ marginTop: '3px' }}
                />
                <div>
                  <div style={{ fontWeight: 600, fontSize: '0.9rem' }}>Planned Activities</div>
                  <div style={{ fontSize: '0.78rem', color: 'var(--text-secondary)' }}>
                    Employee can correct, add, or remove Planned Activities and resubmit.
                  </div>
                </div>
              </label>
            </div>
          </div>

          <div>
            <label className="form-label" style={{ fontWeight: 600 }}>Reason / Remarks for Reopening (Optional)</label>
            <textarea
              className="form-control"
              rows={2}
              placeholder="e.g. Missed updating yesterday's completion status or fix activity #2..."
              value={reason}
              onChange={e => setReason(e.target.value)}
            />
          </div>

          <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.5rem' }}>
            <Button type="button" variant="secondary" onClick={onClose} disabled={submitting}>
              Cancel
            </Button>
            <Button type="submit" variant="primary" disabled={submitting}>
              {submitting ? 'Reopening...' : 'Reopen MIS'}
            </Button>
          </div>
        </form>
      </div>
    </div>
  );
}
