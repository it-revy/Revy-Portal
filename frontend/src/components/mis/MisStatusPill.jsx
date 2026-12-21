import React from 'react';

export function MisWorkflowBadge({ status }) {
  const s = (status || 'Draft').toLowerCase();
  let bg = '#f1f5f9';
  let color = '#475569';
  let border = '#cbd5e1';

  if (s === 'submitted') {
    bg = '#eff6ff';
    color = '#1d4ed8';
    border = '#bfdbfe';
  } else if (s === 'reopened for correction') {
    bg = '#fffbeb';
    color = '#b45309';
    border = '#fde68a';
  } else if (s === 'resubmitted') {
    bg = '#ecfdf5';
    color = '#047857';
    border = '#a7f3d0';
  } else if (s === 'cancelled - on leave') {
    bg = '#fef2f2';
    color = '#b91c1c';
    border = '#fecaca';
  }

  return (
    <span style={{
      display: 'inline-flex',
      alignItems: 'center',
      padding: '3px 9px',
      borderRadius: '999px',
      fontSize: '0.75rem',
      fontWeight: 700,
      background: bg,
      color,
      border: `1px solid ${border}`,
      whiteSpace: 'nowrap'
    }}>
      {status || 'Draft'}
    </span>
  );
}

export function MisActivityStatusBadge({ status }) {
  const s = (status || 'Pending').toLowerCase();
  let bg = '#fef3c7';
  let color = '#92400e';

  if (s === 'in progress') {
    bg = '#e0f2fe';
    color = '#0369a1';
  } else if (s === 'complete') {
    bg = '#dcfce7';
    color = '#166534';
  }

  return (
    <span style={{
      display: 'inline-block',
      padding: '2px 8px',
      borderRadius: '4px',
      fontSize: '0.75rem',
      fontWeight: 600,
      background: bg,
      color,
      whiteSpace: 'nowrap'
    }}>
      {status || 'Pending'}
    </span>
  );
}

export function formatIstTime(isoStr) {
  if (!isoStr) return '—';
  try {
    return new Date(isoStr).toLocaleString('en-IN', {
      timeZone: 'Asia/Kolkata',
      day: '2-digit',
      month: 'short',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
      hour12: true
    });
  } catch {
    return isoStr;
  }
}
