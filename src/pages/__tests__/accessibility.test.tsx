import { render, screen, waitFor } from '@testing-library/react';
import '@testing-library/jest-dom/vitest';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import axe from 'axe-core';

import { ToastProvider } from '@/context/ToastContext';
import { AuthProvider } from '@/features/auth/AuthContext';
import { AppLayout } from '@/components/layout/AppLayout';

import LoginPage from '../LoginPage';
import Dashboard from '../Dashboard';
import AssessmentsPage from '../AssessmentsPage';
import NewAssessmentPage from '../NewAssessmentPage';
import AssessmentProgressPage from '../AssessmentProgressPage';
import AssetsPage from '../AssetsPage';
import VulnerabilitiesPage from '../VulnerabilitiesPage';
import VulnerabilityDetailPage from '../VulnerabilityDetailPage';
import ReportsPage from '../ReportsPage';
import ReportDetailPage from '../ReportDetailPage';
import NotificationsPage from '../NotificationsPage';
import SettingsPage from '../SettingsPage';
import HelpPage from '../HelpPage';

function renderRoute(route: string, Component: React.ComponentType, routePath = route) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false, gcTime: 0 } },
  });

  return render(
    <QueryClientProvider client={queryClient}>
      <ToastProvider>
        <AuthProvider>
          <MemoryRouter initialEntries={[route]}>
            <Routes>
              <Route path={routePath} element={<Component />} />
            </Routes>
          </MemoryRouter>
        </AuthProvider>
      </ToastProvider>
    </QueryClientProvider>
  );
}

const axeOptions: axe.RunOptions = {
  rules: {
    // In HappyDOM, CSS color inheritance & real rendering are not fully implemented
    'color-contrast': { enabled: false },
    // Region checks can fail when rendering isolated page components outside the full AppLayout landmark
    'region': { enabled: false },
  },
};

describe('Comprehensive Route Accessibility (Axe-core)', () => {
  it('/login passes axe accessibility audit', async () => {
    const { container } = renderRoute('/login', LoginPage);
    const results = await axe.run(container, axeOptions);
    expect(results.violations).toEqual([]);
  });

  it('/ (Dashboard) passes axe accessibility audit', async () => {
    const { container } = renderRoute('/', Dashboard);
    await waitFor(() => expect(screen.getByText(/Security (Overview|Posture)/i)).toBeInTheDocument());
    const results = await axe.run(container, axeOptions);
    expect(results.violations).toEqual([]);
  });

  it('/assessments passes axe accessibility audit', async () => {
    const { container } = renderRoute('/assessments', AssessmentsPage);
    await waitFor(() => expect(screen.getByText(/Assessments History/i)).toBeInTheDocument());
    const results = await axe.run(container, axeOptions);
    expect(results.violations).toEqual([]);
  });

  it('/assessments/new passes axe accessibility audit', async () => {
    const { container } = renderRoute('/assessments/new', NewAssessmentPage);
    await waitFor(() => expect(screen.getByText(/New Security Assessment/i)).toBeInTheDocument());
    const results = await axe.run(container, axeOptions);
    expect(results.violations).toEqual([]);
  });

  it('/assessments/:id passes axe accessibility audit', async () => {
    const { container } = renderRoute('/assessments/a-001', AssessmentProgressPage, '/assessments/:id');
    await waitFor(() => expect(screen.getByText(/Assessment Progress/i)).toBeInTheDocument());
    const results = await axe.run(container, axeOptions);
    expect(results.violations).toEqual([]);
  });

  it('/assets passes axe accessibility audit', async () => {
    const { container } = renderRoute('/assets', AssetsPage);
    await waitFor(() => expect(screen.getByText(/Asset Inventory/i)).toBeInTheDocument());
    const results = await axe.run(container, axeOptions);
    expect(results.violations).toEqual([]);
  });

  it('/vulnerabilities passes axe accessibility audit', async () => {
    const { container } = renderRoute('/vulnerabilities', VulnerabilitiesPage);
    await waitFor(() => expect(screen.getByText(/Vulnerability Findings/i)).toBeInTheDocument());
    const results = await axe.run(container, axeOptions);
    expect(results.violations).toEqual([]);
  });

  it('/vulnerabilities/:id passes axe accessibility audit', async () => {
    const { container } = renderRoute('/vulnerabilities/f-001', VulnerabilityDetailPage, '/vulnerabilities/:id');
    await waitFor(() => expect(screen.getAllByText(/Expired TLS Certificate/i)[0]).toBeInTheDocument());
    const results = await axe.run(container, axeOptions);
    expect(results.violations).toEqual([]);
  });

  it('/reports passes axe accessibility audit', async () => {
    const { container } = renderRoute('/reports', ReportsPage);
    await waitFor(() => expect(screen.getByText(/Security Reports/i)).toBeInTheDocument());
    const results = await axe.run(container, axeOptions);
    expect(results.violations).toEqual([]);
  });

  it('/reports/:id passes axe accessibility audit', async () => {
    const { container } = renderRoute('/reports/a-001', ReportDetailPage, '/reports/:id');
    await waitFor(() => expect(screen.getByText(/Executive Assessment/i)).toBeInTheDocument());
    const results = await axe.run(container, axeOptions);
    expect(results.violations).toEqual([]);
  });

  it('/notifications passes axe accessibility audit', async () => {
    const { container } = renderRoute('/notifications', NotificationsPage);
    await waitFor(() => expect(screen.getByText(/Notifications/i)).toBeInTheDocument());
    const results = await axe.run(container, axeOptions);
    expect(results.violations).toEqual([]);
  });

  it('/settings passes axe accessibility audit', async () => {
    const { container } = renderRoute('/settings', SettingsPage);
    await waitFor(() => expect(screen.getByText(/Settings/i)).toBeInTheDocument());
    const results = await axe.run(container, axeOptions);
    expect(results.violations).toEqual([]);
  });

  it('/help passes axe accessibility audit', async () => {
    const { container } = renderRoute('/help', HelpPage);
    await waitFor(() => expect(screen.getByText(/Help & Documentation/i)).toBeInTheDocument());
    const results = await axe.run(container, axeOptions);
    expect(results.violations).toEqual([]);
  });
});
