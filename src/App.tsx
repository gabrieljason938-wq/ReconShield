import { useEffect } from 'react';
import { BrowserRouter, Routes, Route, Navigate, useLocation } from 'react-router-dom';
import { QueryClient, QueryClientProvider, QueryCache, MutationCache } from '@tanstack/react-query';
import { AuthProvider } from '@/features/auth/AuthContext';
import { ProtectedRoute } from '@/features/auth/ProtectedRoute';
import { AppLayout } from '@/components/layout/AppLayout';
import { ToastProvider } from '@/context/ToastContext';
import { isApiError } from '@/api/errors';

import { ErrorBoundary } from '@/components/ui/ErrorBoundary';

// Page components
import Dashboard from '@/pages/Dashboard';
import AssessmentsPage from '@/pages/AssessmentsPage';
import NewAssessmentPage from '@/pages/NewAssessmentPage';
import AssessmentProgressPage from '@/pages/AssessmentProgressPage';
import AssetsPage from '@/pages/AssetsPage';
import VulnerabilitiesPage from '@/pages/VulnerabilitiesPage';
import VulnerabilityDetailPage from '@/pages/VulnerabilityDetailPage';
import ReportsPage from '@/pages/ReportsPage';
import ReportDetailPage from '@/pages/ReportDetailPage';
import NotificationsPage from '@/pages/NotificationsPage';
import SettingsPage from '@/pages/SettingsPage';
import HelpPage from '@/pages/HelpPage';
import LoginPage from '@/pages/LoginPage';
import ForbiddenPage from '@/pages/ForbiddenPage';
import TokensDevPage from '@/pages/TokensDevPage';
import ComponentsDevPage from '@/pages/ComponentsDevPage';

const queryClient = new QueryClient({
  queryCache: new QueryCache({
    onError: (error) => {
      if (isApiError(error) && typeof window !== 'undefined') {
        if (error.statusCode === 401) {
          window.dispatchEvent(
            new CustomEvent('auth:unauthorized', {
              detail: { message: 'Session expired. Please sign in again.' },
            }),
          );
        } else if (error.statusCode === 403) {
          window.dispatchEvent(
            new CustomEvent('auth:forbidden', {
              detail: { message: error.message || 'You do not have permission to perform this action.' },
            }),
          );
        }
      }
    },
  }),
  mutationCache: new MutationCache({
    onError: (error) => {
      if (isApiError(error) && typeof window !== 'undefined') {
        if (error.statusCode === 401) {
          window.dispatchEvent(
            new CustomEvent('auth:unauthorized', {
              detail: { message: 'Session expired. Please sign in again.' },
            }),
          );
        } else if (error.statusCode === 403) {
          window.dispatchEvent(
            new CustomEvent('auth:forbidden', {
              detail: { message: error.message || 'You do not have permission to perform this action.' },
            }),
          );
        }
      }
    },
  }),
  defaultOptions: {
    queries: {
      refetchOnWindowFocus: false,
      staleTime: 60 * 1000,
      retry: (failureCount, error) => {
        // Do not retry 401, 403, 404, or 422
        if (isApiError(error) && error.statusCode && [401, 403, 404, 422].includes(error.statusCode)) {
          return false;
        }
        return failureCount < 2;
      },
    },
  },
});

function PageTitleUpdater() {
  const location = useLocation();

  useEffect(() => {
    const path = location.pathname;
    let title = 'ReconShield';

    if (path === '/' || path === '/overview') {
      title = 'ReconShield | Security Dashboard';
    } else if (path === '/assessments/new') {
      title = 'ReconShield | New Assessment';
    } else if (path.startsWith('/assessments/')) {
      title = 'ReconShield | Assessment Progress';
    } else if (path === '/assessments') {
      title = 'ReconShield | Assessments';
    } else if (path === '/assets') {
      title = 'ReconShield | Assets';
    } else if (path.startsWith('/vulnerabilities/')) {
      title = 'ReconShield | Vulnerability Details';
    } else if (path === '/vulnerabilities') {
      title = 'ReconShield | Vulnerabilities';
    } else if (path.startsWith('/reports/')) {
      title = 'ReconShield | Report Details';
    } else if (path === '/reports') {
      title = 'ReconShield | Reports';
    } else if (path === '/notifications') {
      title = 'ReconShield | Notifications';
    } else if (path === '/settings') {
      title = 'ReconShield | Settings';
    } else if (path === '/help') {
      title = 'ReconShield | Help & Guidance';
    } else if (path === '/login') {
      title = 'ReconShield | Sign In';
    } else if (path === '/403') {
      title = 'ReconShield | Access Forbidden';
    } else if (path.startsWith('/dev/')) {
      title = 'ReconShield | Dev Tools';
    }

    document.title = title;
  }, [location]);

  return null;
}

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <ToastProvider>
        <AuthProvider>
          <BrowserRouter>
            <PageTitleUpdater />
            <ErrorBoundary>
              <Routes>
                {/* Public authentication route */}
                <Route path="/login" element={<LoginPage />} />
                <Route path="/403" element={<ForbiddenPage />} />

                {/* Design system token board (developer inspection) */}
                <Route path="/dev/tokens" element={<TokensDevPage />} />
                <Route path="/dev/components" element={<ComponentsDevPage />} />

                {/* Authenticated Application Shell */}
                <Route
                  element={
                    <ProtectedRoute>
                      <AppLayout />
                    </ProtectedRoute>
                  }
                >
                  <Route path="/" element={<Dashboard />} />
                  <Route path="/overview" element={<Navigate to="/" replace />} />

                  {/* Assessments Routes */}
                  <Route path="/assessments" element={<AssessmentsPage />} />
                  <Route path="/assessments/new" element={<NewAssessmentPage />} />
                  <Route path="/assessments/:id" element={<AssessmentProgressPage />} />

                  {/* Assets Routes */}
                  <Route path="/assets" element={<AssetsPage />} />

                  {/* Vulnerabilities Routes */}
                  <Route path="/vulnerabilities" element={<VulnerabilitiesPage />} />
                  <Route path="/vulnerabilities/:id" element={<VulnerabilityDetailPage />} />

                  {/* Reports Routes */}
                  <Route path="/reports" element={<ReportsPage />} />
                  <Route path="/reports/:id" element={<ReportDetailPage />} />

                  {/* Secondary Navigation Routes */}
                  <Route path="/notifications" element={<NotificationsPage />} />
                  <Route path="/settings" element={<SettingsPage />} />
                  <Route path="/help" element={<HelpPage />} />
                </Route>

                {/* Fallback */}
                <Route path="*" element={<Navigate to="/" replace />} />
              </Routes>
            </ErrorBoundary>
          </BrowserRouter>
        </AuthProvider>
      </ToastProvider>
    </QueryClientProvider>
  );
}
