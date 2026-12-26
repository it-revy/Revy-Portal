import React from 'react';
import { BrowserRouter as Router, Routes, Route, Navigate } from 'react-router-dom';
import { AuthProvider, useAuth } from './context/AuthContext';
import ErrorBoundary from './components/ErrorBoundary';

import LoginPage from './pages/LoginPage';
import ChangePasswordPage from './pages/ChangePasswordPage';
import CentralPortalPage, { getBreakfastDestination } from './pages/CentralPortalPage';
import { getBMSRoutes } from './modules/bms';
import UserManagementPage from './pages/UserManagementPage';

import UserManagementLayout from './layouts/UserManagementLayout';
import CrmLayout from './layouts/CrmLayout';
import CrmDashboardPage from './pages/CrmDashboardPage';
import CrmLeadsPage from './pages/CrmLeadsPage';
import CrmLeadCreatePage from './pages/CrmLeadCreatePage';
import CrmLeadDetailPage from './pages/CrmLeadDetailPage';
import CrmAccountsPage from './pages/CrmAccountsPage';
import CrmOpportunitiesPage from './pages/CrmOpportunitiesPage';
import CrmOpportunityDetailPage from './pages/CrmOpportunityDetailPage';
import CrmOpportunityEditPage from './pages/CrmOpportunityEditPage';
import CrmContactsPage from './pages/CrmContactsPage';
import CrmUserHubPage from './pages/CrmUserHubPage';

// CRM Product & Service Catalogue Pages
import ServicesPage from './pages/crm/catalogue/ServicesPage';
import ServiceDetailPage from './pages/crm/catalogue/ServiceDetailPage';
import ServiceFormPage from './pages/crm/catalogue/ServiceFormPage';
import PackagesPage from './pages/crm/catalogue/PackagesPage';
import PackageDetailPage from './pages/crm/catalogue/PackageDetailPage';
import PackageFormPage from './pages/crm/catalogue/PackageFormPage';
import CategoriesPage from './pages/crm/catalogue/CategoriesPage';
import MastersPage from './pages/crm/catalogue/MastersPage';

// CRM Quotation Management & Price Lists
import QuotationsListPage from './pages/crm/quotations/QuotationsListPage';
import QuotationDetailPage from './pages/crm/quotations/QuotationDetailPage';
import PriceListsPage from './pages/crm/catalogue/PriceListsPage';
import CompanyInvoiceConfigPage from './pages/crm/settings/CompanyInvoiceConfigPage';
import CrmAuditLogsPage from './pages/crm/CrmAuditLogsPage';

// MIS Module Pages
import MisLayout from './layouts/MisLayout';
import MisDailyEntryPage from './pages/mis/MisDailyEntryPage';
import MisMyHistoryPage from './pages/mis/MisMyHistoryPage';
import MisReviewPage from './pages/mis/MisReviewPage';
import MisConsolidatedReportPage from './pages/mis/MisConsolidatedReportPage';
import MisAuditHistoryPage from './pages/mis/MisAuditHistoryPage';
import MisTeamPage from './pages/mis/MisTeamPage';

export function AppRoutes() {
  const { user, hasPermission, hasRole, hasModuleAccess, loading } = useAuth();

  if (loading) {
    return (
      <div style={{ minHeight: '100vh', display: 'flex', alignItems: 'center', justifyContent: 'center', color: 'var(--text-secondary)' }}>
        Loading session...
      </div>
    );
  }

  // Mandatory Password Change Barrier:
  // If user has forcePasswordChange flag set, isolate access strictly to /change-password
  if (user && user.forcePasswordChange) {
    return (
      <Routes>
        <Route path="/change-password" element={<ChangePasswordPage />} />
        <Route path="*" element={<Navigate to="/change-password" replace />} />
      </Routes>
    );
  }

  const canAccessBreakfast = () => {
    if (!user) return false;
    return hasModuleAccess('BMS') || hasRole('IT_ADMIN') || hasPermission('*');
  };

  return (
    <Routes>
      {/* Root redirects to Central Portal if logged in, otherwise Login */}
      <Route path="/" element={<Navigate to={user ? "/portal" : "/login"} replace />} />

      {/* Login redirects to Central Portal if already authenticated */}
      <Route path="/login" element={user ? <Navigate to="/portal" replace /> : <LoginPage />} />

      {/* Forced Password Change Route (accessible directly if requested) */}
      <Route
        path="/change-password"
        element={user ? <ChangePasswordPage /> : <Navigate to="/login" replace />}
      />

      {/* 1. CENTRAL PORTAL (Module Selection) */}
      <Route
        path="/portal"
        element={
          user ? (
            <CentralPortalPage />
          ) : (
            <Navigate to="/login" replace />
          )
        }
      />

      {/* ========================================================================= */}
      {/* 2. USER MANAGEMENT MODULE (Dedicated UserManagementLayout & Sidebar)       */}
      {/* ========================================================================= */}
      <Route
        path="/user-management"
        element={
          <UserManagementLayout>
            <UserManagementPage />
          </UserManagementLayout>
        }
      />
      <Route
        path="/user-management/users"
        element={
          <UserManagementLayout>
            <UserManagementPage />
          </UserManagementLayout>
        }
      />
      {/* Backward-compatible /users path */}
      <Route
        path="/users"
        element={
          <UserManagementLayout>
            <UserManagementPage />
          </UserManagementLayout>
        }
      />

      {/* ========================================================================= */}
      {/* 3. BREAKFAST MANAGEMENT SYSTEM (BMS) (Modular routes from modules/bms)     */}
      {/* ========================================================================= */}
      {/* Gateway route for BMS -> forwards to user's role-based breakfast destination */}
      <Route
        path="/breakfast"
        element={
          user ? (
            canAccessBreakfast() ? (
              <Navigate to={getBreakfastDestination(hasPermission, hasRole)} replace />
            ) : (
              <Navigate to="/portal" replace />
            )
          ) : (
            <Navigate to="/login" replace />
          )
        }
      />
      <Route
        path="/bms"
        element={<Navigate to="/breakfast" replace />}
      />

      {/* Modular BMS routes and backward-compatible redirects */}
      {getBMSRoutes()}

      {/* ========================================================================= */}
      {/* 4. CUSTOMER RELATIONSHIP MANAGEMENT (CRM) MODULE                          */}
      {/* ========================================================================= */}
      <Route path="/crm" element={<Navigate to="/crm/dashboard" replace />} />
      <Route
        path="/crm/dashboard"
        element={
          <CrmLayout>
            <CrmDashboardPage />
          </CrmLayout>
        }
      />
      <Route
        path="/crm/leads"
        element={
          <CrmLayout>
            <CrmLeadsPage />
          </CrmLayout>
        }
      />
      <Route
        path="/crm/leads/new"
        element={
          <CrmLayout>
            <CrmLeadCreatePage />
          </CrmLayout>
        }
      />
      <Route
        path="/crm/leads/:id/edit"
        element={
          <CrmLayout>
            <CrmLeadCreatePage />
          </CrmLayout>
        }
      />
      <Route
        path="/crm/leads/:id"
        element={
          <CrmLayout>
            <CrmLeadDetailPage />
          </CrmLayout>
        }
      />
      <Route
        path="/crm/accounts"
        element={
          <CrmLayout>
            <CrmAccountsPage />
          </CrmLayout>
        }
      />
      <Route
        path="/crm/opportunities"
        element={
          <CrmLayout>
            <CrmOpportunitiesPage />
          </CrmLayout>
        }
      />
      <Route
        path="/crm/opportunities/:id"
        element={
          <CrmLayout>
            <CrmOpportunityDetailPage />
          </CrmLayout>
        }
      />
      <Route
        path="/crm/opportunities/:id/edit"
        element={
          <CrmLayout>
            <CrmOpportunityEditPage />
          </CrmLayout>
        }
      />
      <Route
        path="/crm/contacts"
        element={
          <CrmLayout>
            <CrmContactsPage />
          </CrmLayout>
        }
      />

      {/* CRM Quotation Management & Audit Routes */}
      <Route
        path="/crm/quotations"
        element={
          <CrmLayout>
            <QuotationsListPage />
          </CrmLayout>
        }
      />
      <Route
        path="/crm/quotations/new"
        element={
          <CrmLayout>
            <QuotationDetailPage />
          </CrmLayout>
        }
      />
      <Route
        path="/crm/quotations/:id"
        element={
          <CrmLayout>
            <QuotationDetailPage />
          </CrmLayout>
        }
      />
      <Route
        path="/crm/audit-logs"
        element={
          <CrmLayout>
            <CrmAuditLogsPage />
          </CrmLayout>
        }
      />
      <Route
        path="/crm/settings/company-invoice"
        element={
          <CrmLayout requiredPermission="crm.user.manage" requiredRole="CRM_ADMIN">
            <CompanyInvoiceConfigPage />
          </CrmLayout>
        }
      />
      <Route
        path="/crm/user-hub"
        element={
          <CrmLayout requiredPermission="crm.user.manage" requiredRole="CRM_ADMIN">
            <CrmUserHubPage />
          </CrmLayout>
        }
      />
      <Route
        path="/crm/users"
        element={<Navigate to="/crm/user-hub" replace />}
      />

      {/* CRM Catalogue Management Routes */}
      <Route
        path="/crm/catalogue/services"
        element={
          <CrmLayout>
            <ServicesPage />
          </CrmLayout>
        }
      />
      <Route
        path="/crm/catalogue/services/new"
        element={
          <CrmLayout requiredPermission="crm.catalogue.manage" requiredRole="CRM_ADMIN">
            <ServiceFormPage />
          </CrmLayout>
        }
      />
      <Route
        path="/crm/catalogue/services/:id/edit"
        element={
          <CrmLayout requiredPermission="crm.catalogue.manage" requiredRole="CRM_ADMIN">
            <ServiceFormPage />
          </CrmLayout>
        }
      />
      <Route
        path="/crm/catalogue/services/:id"
        element={
          <CrmLayout>
            <ServiceDetailPage />
          </CrmLayout>
        }
      />
      <Route
        path="/crm/catalogue/packages"
        element={
          <CrmLayout>
            <PackagesPage />
          </CrmLayout>
        }
      />
      <Route
        path="/crm/catalogue/packages/new"
        element={
          <CrmLayout requiredPermission="crm.catalogue.manage" requiredRole="CRM_ADMIN">
            <PackageFormPage />
          </CrmLayout>
        }
      />
      <Route
        path="/crm/catalogue/packages/:id/new-version"
        element={
          <CrmLayout requiredPermission="crm.catalogue.manage" requiredRole="CRM_ADMIN">
            <PackageFormPage />
          </CrmLayout>
        }
      />
      <Route
        path="/crm/catalogue/packages/:id"
        element={
          <CrmLayout>
            <PackageDetailPage />
          </CrmLayout>
        }
      />
      <Route
        path="/crm/catalogue/price-lists"
        element={
          <CrmLayout>
            <PriceListsPage />
          </CrmLayout>
        }
      />
      <Route
        path="/crm/catalogue/categories"
        element={
          <CrmLayout requiredPermission="crm.catalogue.manage" requiredRole="CRM_ADMIN">
            <CategoriesPage />
          </CrmLayout>
        }
      />
      <Route
        path="/crm/catalogue/masters"
        element={
          <CrmLayout requiredPermission="crm.catalogue.manage" requiredRole="CRM_ADMIN">
            <MastersPage />
          </CrmLayout>
        }
      />

      {/* ========================================================================= */}
      {/* 5. MIS (Management Information System) MODULE                             */}
      {/* ========================================================================= */}
      <Route path="/mis" element={<Navigate to="/mis/daily" replace />} />
      <Route
        path="/mis/daily"
        element={
          <MisLayout>
            <MisDailyEntryPage />
          </MisLayout>
        }
      />
      <Route
        path="/mis/my-history"
        element={
          <MisLayout>
            <MisMyHistoryPage />
          </MisLayout>
        }
      />
      <Route
        path="/mis/department"
        element={
          <MisLayout>
            <MisReviewPage />
          </MisLayout>
        }
      />
      <Route
        path="/mis/manager"
        element={
          <MisLayout requireManagerTier>
            <MisReviewPage />
          </MisLayout>
        }
      />
      <Route
        path="/mis/report"
        element={
          <MisLayout requireSeniorTier>
            <MisConsolidatedReportPage />
          </MisLayout>
        }
      />
      <Route
        path="/mis/audit-history"
        element={
          <MisLayout requireManagerTier>
            <MisAuditHistoryPage />
          </MisLayout>
        }
      />
      <Route
        path="/mis/team"
        element={
          <MisLayout requireManagerTier>
            <MisTeamPage />
          </MisLayout>
        }
      />

      {/* ========================================================================= */}
      {/* 6. FUTURE MODULE PLACEHOLDERS (Disabled / Coming Soon)                     */}
      {/* ========================================================================= */}
      <Route path="/lms/*" element={<Navigate to="/portal" replace />} />
      <Route path="/ims/*" element={<Navigate to="/portal" replace />} />
      <Route path="/leave-management/*" element={<Navigate to="/portal" replace />} />
      <Route path="/dwr/*" element={<Navigate to="/portal" replace />} />

      {/* Catch-all */}
      <Route path="*" element={<Navigate to={user ? "/portal" : "/login"} replace />} />
    </Routes>
  );
}

export default function App() {
  return (
    <ErrorBoundary level="global" title="REVY Portal System Error">
      <AuthProvider>
        <Router>
          <AppRoutes />
        </Router>
      </AuthProvider>
    </ErrorBoundary>
  );
}
