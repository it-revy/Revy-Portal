import React, { useState } from 'react';
import { NavLink, useLocation } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import {
  BarChart3,
  CalendarDays,
  History,
  Users,
  ClipboardCheck,
  FileSpreadsheet,
  ShieldAlert,
  LayoutGrid,
  ChevronLeft,
  Menu,
  X
} from 'lucide-react';

const MisSidebar = ({
  misContext,
  isMobileOpen,
  onCloseMobile,
  isCollapsed: propIsCollapsed,
  onToggleCollapse
}) => {
  const { user, isGlobalAdmin } = useAuth();
  const location = useLocation();

  const [isCollapsedInternal, setIsCollapsedInternal] = useState(false);
  const isCollapsed = propIsCollapsed !== undefined ? propIsCollapsed : isCollapsedInternal;
  const toggleCollapse = onToggleCollapse || (() => setIsCollapsedInternal(!isCollapsedInternal));

  const handleLinkClick = () => {
    if (onCloseMobile) onCloseMobile();
  };

  const globalAdminActive = typeof isGlobalAdmin === 'function' ? isGlobalAdmin() : Boolean(isGlobalAdmin);
  const canViewDeptOrManager = Boolean(
    misContext?.canViewDepartmentJuniors || misContext?.canViewAllDepartments || globalAdminActive
  );
  const canViewAuditHistory = Boolean(misContext?.canViewAuditHistory || globalAdminActive);
  const canManageTeam = Boolean(misContext?.canManageTeam || globalAdminActive);

  const primaryRoleLabel = misContext?.isDirector
    ? 'DIRECTOR'
    : misContext?.isItAdmin
    ? 'IT ADMIN'
    : (misContext?.misRoleCode || 'MIS EMPLOYEE').replace(/_/g, ' ');

  const isDailyActive = location.pathname === '/mis' || location.pathname === '/mis/daily';
  const isMyHistoryActive = location.pathname.startsWith('/mis/my-history');
  const isReviewActive = location.pathname.startsWith('/mis/department') || location.pathname.startsWith('/mis/manager');
  const isReportActive = location.pathname.startsWith('/mis/report');
  const isAuditActive = location.pathname.startsWith('/mis/audit-history');
  const isTeamActive = location.pathname.startsWith('/mis/team');

  const navContent = (
    <>
      {/* Brand Header */}
      <div style={{
        display: 'flex',
        alignItems: 'center',
        justifyContent: isCollapsed && !isMobileOpen ? 'center' : 'space-between',
        marginBottom: '1rem',
        padding: '0 0.25rem'
      }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.65rem' }}>
          <div style={{
            width: '36px',
            height: '36px',
            borderRadius: '8px',
            background: 'linear-gradient(135deg, #4f46e5, #3730a3)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            flexShrink: 0,
            boxShadow: '0 4px 10px rgba(79, 70, 229, 0.3)'
          }}>
            <BarChart3 size={20} color="white" />
          </div>
          {(!isCollapsed || isMobileOpen) && (
            <div>
              <h2 style={{ fontSize: '1.05rem', fontWeight: 700, color: 'white', lineHeight: 1.1 }}>REVY</h2>
              <span style={{ fontSize: '0.65rem', color: '#c7d2fe', textTransform: 'uppercase', letterSpacing: '0.04em', fontWeight: 600 }}>
                MIS Workspace
              </span>
            </div>
          )}
        </div>

        {isMobileOpen && (
          <button onClick={onCloseMobile} className="sidebar-header-toggle-btn" title="Close menu">
            <X size={18} />
          </button>
        )}
      </div>

      {/* Nav List */}
      <nav style={{ display: 'flex', flexDirection: 'column', gap: '0.35rem', flex: 1, overflowY: 'auto' }}>
        <NavLink
          to="/portal"
          onClick={handleLinkClick}
          style={{
            display: 'flex',
            alignItems: 'center',
            gap: '0.65rem',
            padding: '0.65rem 0.85rem',
            borderRadius: '8px',
            color: '#c7d2fe',
            background: 'rgba(79, 70, 229, 0.18)',
            border: '1px solid rgba(129, 140, 248, 0.3)',
            textDecoration: 'none',
            fontSize: '0.85rem',
            fontWeight: 600,
            marginBottom: '0.75rem'
          }}
          title="Return to Central Services Portal"
        >
          <LayoutGrid size={18} color="#818cf8" style={{ flexShrink: 0 }} />
          {(!isCollapsed || isMobileOpen) && <span>← All Services</span>}
        </NavLink>

        {(!isCollapsed || isMobileOpen) && (
          <div style={{
            fontSize: '0.68rem',
            textTransform: 'uppercase',
            letterSpacing: '0.05em',
            color: '#64748b',
            padding: '0.4rem 0.5rem 0.2rem',
            fontWeight: 700
          }}>
            My MIS
          </div>
        )}

        <NavLink
          to="/mis/daily"
          onClick={handleLinkClick}
          className={`nav-item ${isDailyActive ? 'active' : ''}`}
          title="Daily MIS Entry"
        >
          <CalendarDays size={18} />
          {(!isCollapsed || isMobileOpen) && <span>Daily MIS Entry</span>}
        </NavLink>

        <NavLink
          to="/mis/my-history"
          onClick={handleLinkClick}
          className={`nav-item ${isMyHistoryActive ? 'active' : ''}`}
          title="My MIS History"
        >
          <History size={18} />
          {(!isCollapsed || isMobileOpen) && <span>My MIS History</span>}
        </NavLink>

        {(!isCollapsed || isMobileOpen) && (
          <div style={{
            fontSize: '0.68rem',
            textTransform: 'uppercase',
            letterSpacing: '0.05em',
            color: '#64748b',
            padding: '0.9rem 0.5rem 0.2rem',
            fontWeight: 700
          }}>
            {misContext?.canUseReopenOrUnlock ? 'Department & MIS Admin Review' : 'Organization MIS'}
          </div>
        )}

        <NavLink
          to="/mis/department"
          onClick={handleLinkClick}
          className={`nav-item ${isReviewActive ? 'active' : ''}`}
          title="All Department MIS"
        >
          <ClipboardCheck size={18} />
          {(!isCollapsed || isMobileOpen) && (
            <span>All Department MIS</span>
          )}
        </NavLink>

        {canViewDeptOrManager && (
          <NavLink
            to="/mis/report"
            onClick={handleLinkClick}
            className={`nav-item ${isReportActive ? 'active' : ''}`}
            title="Consolidated Daily Work Plan Report"
          >
            <FileSpreadsheet size={18} />
            {(!isCollapsed || isMobileOpen) && <span>Daily Plan Report</span>}
          </NavLink>
        )}

        {(canViewAuditHistory || canManageTeam) && (
          <>
            {(!isCollapsed || isMobileOpen) && (
              <div style={{
                fontSize: '0.68rem',
                textTransform: 'uppercase',
                letterSpacing: '0.05em',
                color: '#64748b',
                padding: '0.9rem 0.5rem 0.2rem',
                fontWeight: 700
              }}>
                Administration & Audit
              </div>
            )}

            {canViewAuditHistory && (
              <NavLink
                to="/mis/audit-history"
                onClick={handleLinkClick}
                className={`nav-item ${isAuditActive ? 'active' : ''}`}
                title="MIS History"
              >
                <ShieldAlert size={18} />
                {(!isCollapsed || isMobileOpen) && <span>MIS History</span>}
              </NavLink>
            )}

            {canManageTeam && (
              <NavLink
                to="/mis/team"
                onClick={handleLinkClick}
                className={`nav-item ${isTeamActive ? 'active' : ''}`}
                title="MIS Departments & Team Mapping"
              >
                <Users size={18} />
                {(!isCollapsed || isMobileOpen) && <span>MIS Team & Depts</span>}
              </NavLink>
            )}
          </>
        )}
      </nav>

      {/* Footer Collapse Toggle */}
      <div style={{ borderTop: '1px solid rgba(255,255,255,0.08)', paddingTop: '0.75rem', marginTop: '0.75rem' }}>
        {(!isCollapsed || isMobileOpen) && (
          <div style={{ fontSize: '0.72rem', color: '#94a3b8', marginBottom: '0.5rem', padding: '0 0.5rem' }}>
            <div style={{ fontWeight: 600, color: '#e2e8f0' }}>{user?.name || user?.username}</div>
            <div>{primaryRoleLabel}{misContext?.departmentName ? ` • ${misContext.departmentName}` : ''}</div>
          </div>
        )}
        {!isMobileOpen && (
          <button
            onClick={toggleCollapse}
            className="nav-item"
            style={{ width: '100%', background: 'transparent', border: 'none', cursor: 'pointer', justifyContent: isCollapsed ? 'center' : 'flex-start' }}
            title={isCollapsed ? 'Expand Sidebar' : 'Collapse Sidebar'}
          >
            {isCollapsed ? <Menu size={18} /> : <ChevronLeft size={18} />}
            {!isCollapsed && <span>Collapse</span>}
          </button>
        )}
      </div>
    </>
  );

  return (
    <>
      <aside className={`sidebar ${isCollapsed ? 'collapsed' : ''}`}>
        {navContent}
      </aside>
      {isMobileOpen && (
        <div className="mobile-sidebar-backdrop" onClick={onCloseMobile}>
          <aside className="sidebar mobile-open" onClick={e => e.stopPropagation()}>
            {navContent}
          </aside>
        </div>
      )}
    </>
  );
};

export default MisSidebar;
