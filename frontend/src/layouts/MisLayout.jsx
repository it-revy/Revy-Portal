import React, { useState, useEffect, useCallback } from 'react';
import { Navigate, Link, useLocation } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import misService from '../services/misService';
import MisSidebar from '../components/MisSidebar';
import Header from '../components/Header';
import ForcePasswordChangeModal from '../components/ForcePasswordChangeModal';
import ErrorBoundary from '../components/ErrorBoundary';

export default function MisLayout({ children, requireManagerTier = false, requireSeniorTier = false }) {
  const { user, loading, hasPermission, hasRole, hasModuleAccess, isGlobalAdmin } = useAuth();
  const location = useLocation();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [misContext, setMisContext] = useState(null);
  const [ctxLoading, setCtxLoading] = useState(true);
  const [sidebarCollapsed, setSidebarCollapsed] = useState(() => {
    try {
      return localStorage.getItem('revy_mis_sidebar_collapsed') === 'true';
    } catch {
      return false;
    }
  });

  const toggleSidebarCollapse = () => {
    setSidebarCollapsed(prev => {
      const next = !prev;
      try {
        localStorage.setItem('revy_mis_sidebar_collapsed', String(next));
      } catch {}
      return next;
    });
  };

  const globalAdminActive = typeof isGlobalAdmin === 'function' ? isGlobalAdmin() : Boolean(isGlobalAdmin);

  const canAccessMis = globalAdminActive ||
    hasModuleAccess('MIS') ||
    hasRole('MIS_EMPLOYEE') ||
    hasRole('MIS_DEPT_ADMIN') ||
    hasRole('MIS_MANAGER') ||
    hasRole('MIS_ADMIN') ||
    hasPermission('mis.own.view') ||
    hasPermission('*');

  const fetchMisContext = useCallback(async () => {
    if (!user || !canAccessMis) {
      setCtxLoading(false);
      return;
    }
    try {
      const res = await misService.getContext();
      if (res.data?.success) {
        setMisContext(res.data.context);
      }
    } catch (err) {
      console.error('Failed to load MIS context:', err);
    } finally {
      setCtxLoading(false);
    }
  }, [user, canAccessMis]);

  useEffect(() => {
    fetchMisContext();
  }, [fetchMisContext]);

  if (loading || (user && canAccessMis && ctxLoading)) {
    return (
      <div style={{ minHeight: '100vh', display: 'flex', alignItems: 'center', justifyContent: 'center', color: 'var(--text-secondary)' }}>
        Loading MIS workspace...
      </div>
    );
  }

  if (!user) {
    return <Navigate to="/login" replace />;
  }

  const isManagerAuthorized = Boolean(misContext?.canViewAuditHistory || globalAdminActive);
  const isSeniorAuthorized = Boolean(misContext?.canViewDepartmentJuniors || misContext?.canViewAllDepartments || globalAdminActive);

  const isPageAuthorized =
    (!requireManagerTier || isManagerAuthorized) &&
    (!requireSeniorTier || isSeniorAuthorized);

  if (!canAccessMis || !isPageAuthorized) {
    return (
      <div className="app-container">
        <ForcePasswordChangeModal />
        <MisSidebar
          misContext={misContext}
          isMobileOpen={mobileOpen}
          onCloseMobile={() => setMobileOpen(false)}
          isCollapsed={sidebarCollapsed}
          onToggleCollapse={toggleSidebarCollapse}
        />
        <div className={`main-content ${sidebarCollapsed ? 'sidebar-collapsed' : ''}`}>
          <Header
            onToggleMobile={() => setMobileOpen(!mobileOpen)}
            sidebarCollapsed={sidebarCollapsed}
            onToggleCollapse={toggleSidebarCollapse}
          />
          <div className="page-body">
            <div className="glass-panel" style={{ padding: '3.5rem 2rem', textAlign: 'center', maxWidth: '600px', margin: '3rem auto' }}>
              <h2 style={{ color: 'var(--danger)', marginBottom: '0.75rem' }}>403 — Access Denied</h2>
              <p style={{ color: 'var(--text-secondary)', marginBottom: '1.5rem', lineHeight: 1.6 }}>
                {!canAccessMis
                  ? 'Your account does not have active membership in the MIS module. Please contact your IT Administrator or Manager.'
                  : 'You do not have permission to view this MIS section.'}
              </p>
              <Link to={canAccessMis ? '/mis/daily' : '/portal'} className="btn btn-primary" style={{ display: 'inline-flex', gap: '0.5rem', textDecoration: 'none' }}>
                ← Return
              </Link>
            </div>
          </div>
        </div>
      </div>
    );
  }

  const enhancedChildren = React.isValidElement(children)
    ? React.cloneElement(children, { misContext, refreshMisContext: fetchMisContext })
    : children;

  return (
    <div className="app-container">
      <ForcePasswordChangeModal />
      <MisSidebar
        misContext={misContext}
        isMobileOpen={mobileOpen}
        onCloseMobile={() => setMobileOpen(false)}
        isCollapsed={sidebarCollapsed}
        onToggleCollapse={toggleSidebarCollapse}
      />
      <div className={`main-content ${sidebarCollapsed ? 'sidebar-collapsed' : ''}`}>
        <Header
          onToggleMobile={() => setMobileOpen(!mobileOpen)}
          sidebarCollapsed={sidebarCollapsed}
          onToggleCollapse={toggleSidebarCollapse}
        />
        <ErrorBoundary level="module" title="MIS Workspace Error" resetKey={location.pathname}>
          {enhancedChildren}
        </ErrorBoundary>
      </div>
    </div>
  );
}
