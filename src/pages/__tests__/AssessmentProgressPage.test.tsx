import { render, screen, fireEvent, waitFor, cleanup } from '@testing-library/react';
import '@testing-library/jest-dom/vitest';
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import AssessmentProgressPage from '../AssessmentProgressPage';
import { ToastProvider } from '@/context/ToastContext';
import { api } from '@/api';
import type { Assessment } from '@/api/schemas';

vi.mock('@/api', async () => {
  const actual = await vi.importActual<any>('@/api');
  return {
    ...actual,
    api: {
      ...actual.api,
      assessments: {
        ...actual.api.assessments,
        get: vi.fn(),
        cancel: vi.fn(),
      },
    },
  };
});

const mockRunningAssessment: Assessment = {
  id: 'a-test-01',
  reportId: 'RS-2026-0024',
  targetUrl: 'https://demo.example.com',
  profile: 'basic',
  status: 'running',
  startedAt: new Date(Date.now() - 84000).toISOString(),
  progress: 60,
  steps: [
    {
      key: 'enumeration',
      label: 'Target Enumeration & Scope Validation',
      state: 'completed',
      message: 'Verified DNS resolution and scope token.',
      durationSeconds: 12,
    },
    {
      key: 'port_scan',
      label: 'Permitted Domain & Service Discovery',
      state: 'completed',
      message: 'Retrieved authoritative NS and MX records.',
      durationSeconds: 18,
    },
    {
      key: 'vulnerability_probe',
      label: 'Security Checks & Header Inspection',
      state: 'in_progress',
      message: 'Probing HTTP response headers (HSTS, CSP, X-Frame).',
    },
    {
      key: 'threat_analysis',
      label: 'Vulnerability Analysis & Correlation',
      state: 'pending',
    },
    {
      key: 'report_generation',
      label: 'Risk Scoring & Report Compilation',
      state: 'pending',
    },
  ],
  highestSeverity: 'medium',
  findingsCount: 2,
  criticalCount: 0,
  highCount: 0,
  mediumCount: 1,
  lowCount: 1,
  informationalCount: 0,
  assetsDiscovered: 4,
  initiatedBy: 'Jaso Rivera',
};

function renderProgressPage(assessmentId = 'a-test-01') {
  const queryClient = new QueryClient({
    defaultOptions: {
      queries: { retry: false },
      mutations: { retry: false },
    },
  });

  return render(
    <QueryClientProvider client={queryClient}>
      <ToastProvider>
        <MemoryRouter initialEntries={[`/assessments/${assessmentId}`]}>
          <Routes>
            <Route path="/assessments/:id" element={<AssessmentProgressPage />} />
            <Route path="/vulnerabilities" element={<div>Vulnerabilities Page</div>} />
            <Route path="/reports/:id" element={<div>Reports Detail Page</div>} />
          </Routes>
        </MemoryRouter>
      </ToastProvider>
    </QueryClientProvider>,
  );
}

describe('AssessmentProgressPage Component', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  afterEach(() => {
    cleanup();
  });

  it('renders target URL, report ID, status badge, and live elapsed timer', async () => {
    (api.assessments.get as any).mockResolvedValueOnce({
      data: mockRunningAssessment,
      isMock: true,
    });

    renderProgressPage();

    await waitFor(() => {
      expect(screen.getByText('https://demo.example.com')).toBeInTheDocument();
      expect(screen.getAllByText('RS-2026-0024')[0]).toBeInTheDocument();
      expect(screen.getByText(/elapsed time/i)).toBeInTheDocument();
      expect(screen.getByText('60%')).toBeInTheDocument();
    });
  });

  it('renders the five-step Stepper strictly from the API steps[] data', async () => {
    (api.assessments.get as any).mockResolvedValueOnce({
      data: mockRunningAssessment,
      isMock: true,
    });

    renderProgressPage();

    await waitFor(() => {
      expect(screen.getByText('Target Enumeration & Scope Validation')).toBeInTheDocument();
      expect(screen.getByText('Permitted Domain & Service Discovery')).toBeInTheDocument();
      expect(screen.getByText('Security Checks & Header Inspection')).toBeInTheDocument();
      expect(screen.getByText('Vulnerability Analysis & Correlation')).toBeInTheDocument();
      expect(screen.getByText('Risk Scoring & Report Compilation')).toBeInTheDocument();
    });

    // Check completed, in-progress badges
    expect(screen.getAllByText(/completed/i).length).toBeGreaterThanOrEqual(2);
    expect(screen.getAllByText(/in progress/i).length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText(/pending/i).length).toBeGreaterThanOrEqual(2);
  });

  it('shows View Partial Results button only when API reports findings', async () => {
    (api.assessments.get as any).mockResolvedValueOnce({
      data: mockRunningAssessment,
      isMock: true,
    });

    renderProgressPage();

    await waitFor(() => {
      expect(screen.getAllByText(/view partial results/i)[0]).toBeInTheDocument();
      expect(screen.getByText(/2 findings/i)).toBeInTheDocument();
    });
  });

  it('handles cancellation and calls api.assessments.cancel', async () => {
    (api.assessments.get as any).mockResolvedValueOnce({
      data: mockRunningAssessment,
      isMock: true,
    });
    (api.assessments.cancel as any).mockResolvedValueOnce({
      data: { ...mockRunningAssessment, status: 'cancelled' },
      isMock: true,
    });

    renderProgressPage();

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /cancel assessment/i })).toBeInTheDocument();
    });

    // Click Cancel Assessment
    fireEvent.click(screen.getByRole('button', { name: /cancel assessment/i }));

    // ConfirmDialog opens
    await waitFor(() => {
      expect(screen.getByText(/cancel security assessment\?/i)).toBeInTheDocument();
    });

    // Click confirm in dialog
    const confirmBtn = screen.getByRole('button', { name: /yes, cancel assessment/i });
    fireEvent.click(confirmBtn);

    await waitFor(() => {
      expect(api.assessments.cancel).toHaveBeenCalledWith('a-test-01');
    });
  });

  it('renders failed step with backend error message and Retry action', async () => {
    const failedAssessment: Assessment = {
      ...mockRunningAssessment,
      id: 'a-test-failed',
      reportId: 'RS-2026-FAIL',
      status: 'failed',
      errorMessage: 'WAF rate-limit triggered after 412 requests',
      steps: [
        {
          key: 'enumeration',
          label: 'Target Enumeration & Scope Validation',
          state: 'completed',
          durationSeconds: 12,
        },
        {
          key: 'port_scan',
          label: 'Permitted Domain & Service Discovery',
          state: 'failed',
          message: 'Rate-limit exceeded — probe rejected by WAF',
        },
        {
          key: 'vulnerability_probe',
          label: 'Security Checks & Header Inspection',
          state: 'skipped',
          message: 'Bypassed due to earlier step failure.',
        },
        {
          key: 'threat_analysis',
          label: 'Vulnerability Analysis & Correlation',
          state: 'skipped',
          message: 'Bypassed due to earlier step failure.',
        },
        {
          key: 'report_generation',
          label: 'Risk Scoring & Report Compilation',
          state: 'skipped',
          message: 'Bypassed due to earlier step failure.',
        },
      ],
    };

    (api.assessments.get as any).mockImplementation((id: string) =>
      Promise.resolve({
        data: id === 'a-test-failed' ? failedAssessment : mockRunningAssessment,
        isMock: true,
      }),
    );

    renderProgressPage('a-test-failed');

    await waitFor(() => {
      expect(screen.getAllByText('RS-2026-FAIL').length).toBeGreaterThanOrEqual(1);
    });

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /retry stage/i })).toBeInTheDocument();
      expect(
        screen.getAllByText(/bypassed due to earlier step failure/i).length,
      ).toBeGreaterThanOrEqual(1);
    });
  });

  it('provides an aria-live region for accessibility announcements', async () => {
    (api.assessments.get as any).mockResolvedValueOnce({
      data: mockRunningAssessment,
      isMock: true,
    });

    const { container } = renderProgressPage();

    await waitFor(() => {
      const liveRegion = container.querySelector('[aria-live="polite"]');
      expect(liveRegion).toBeInTheDocument();
    });
  });
});
