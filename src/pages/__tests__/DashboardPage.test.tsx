import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import '@testing-library/jest-dom/vitest';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import Dashboard from '../Dashboard';
import { ToastProvider } from '@/context/ToastContext';
import { api } from '@/api';

vi.mock('@/api', async () => {
  const actual = await vi.importActual<any>('@/api');
  return {
    ...actual,
    api: {
      ...actual.api,
      dashboard: {
        getSummary: vi.fn(),
        getSeverityDistribution: vi.fn(),
        getRecentAssessments: vi.fn(),
        getRemediationProgress: vi.fn(),
        getStats: vi.fn(),
      },
    },
  };
});

const mockSummary = {
  totalAssessments: 24,
  assetsDiscovered: 42,
  vulnerabilitiesFound: 18,
  highRiskFindings: 3,
  postureScore: 82,
  postureScoreReason: null,
};

const mockDistribution = {
  critical: 1,
  high: 2,
  medium: 5,
  low: 6,
  informational: 4,
};

const mockRecent = [
  {
    id: 'a-001',
    target: 'https://demo.example.com',
    date: '2026-05-24T14:41:00.000Z',
    findingsCount: 12,
    highestSeverity: 'critical',
    status: 'completed',
  },
  {
    id: 'a-002',
    target: 'https://api.example.com',
    date: '2026-05-24T14:00:00.000Z',
    findingsCount: 3,
    highestSeverity: 'high',
    status: 'running',
  },
];

const mockRemediation = {
  open: 11,
  resolved: 6,
  acceptedRisk: 1,
  total: 18,
};

function renderDashboard() {
  const queryClient = new QueryClient({
    defaultOptions: {
      queries: { retry: false },
      mutations: { retry: false },
    },
  });

  return render(
    <QueryClientProvider client={queryClient}>
      <ToastProvider>
        <MemoryRouter initialEntries={['/']}>
          <Routes>
            <Route path="/" element={<Dashboard />} />
            <Route path="/assessments/new" element={<div data-testid="new-assessment">New Assessment Page</div>} />
            <Route path="/assessments/:id" element={<div data-testid="assessment-progress">Progress Page</div>} />
          </Routes>
        </MemoryRouter>
      </ToastProvider>
    </QueryClientProvider>,
  );
}

describe('Dashboard Component with 4 discrete endpoints', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    (api.dashboard.getSummary as any).mockResolvedValue({ data: mockSummary, isMock: false });
    (api.dashboard.getSeverityDistribution as any).mockResolvedValue({ data: mockDistribution, isMock: false });
    (api.dashboard.getRecentAssessments as any).mockResolvedValue({ data: mockRecent, isMock: false });
    (api.dashboard.getRemediationProgress as any).mockResolvedValue({ data: mockRemediation, isMock: false });
  });

  it('renders all metrics from the four endpoints', async () => {
    renderDashboard();

    expect(screen.getByRole('heading', { name: /Security Overview/i })).toBeInTheDocument();

    await waitFor(() => {
      // Summary KPIs
      expect(screen.getByText('24')).toBeInTheDocument(); // total assessments
      expect(screen.getByText('42')).toBeInTheDocument(); // assets discovered
      expect(screen.getAllByText('18').length).toBeGreaterThanOrEqual(1); // vulnerabilities found
      expect(screen.getAllByText('3').length).toBeGreaterThanOrEqual(1); // high risk findings

      // Posture gauge
      expect(screen.getByText('82')).toBeInTheDocument();
      expect(screen.getByText(/Resilient/i)).toBeInTheDocument();

      // Distribution
      expect(screen.getAllByText('Critical').length).toBeGreaterThanOrEqual(1);

      // Recent Assessments
      expect(screen.getAllByText('https://demo.example.com').length).toBeGreaterThanOrEqual(1);
      expect(screen.getAllByText('https://api.example.com').length).toBeGreaterThanOrEqual(1);
    });

    expect(api.dashboard.getSummary).toHaveBeenCalledTimes(1);
    expect(api.dashboard.getSeverityDistribution).toHaveBeenCalledTimes(1);
    expect(api.dashboard.getRecentAssessments).toHaveBeenCalledWith(5);
    expect(api.dashboard.getRemediationProgress).toHaveBeenCalledTimes(1);
  });

  it('renders empty state with "Create Your First Assessment" when totalAssessments is 0', async () => {
    (api.dashboard.getSummary as any).mockResolvedValue({
      data: {
        totalAssessments: 0,
        assetsDiscovered: 0,
        vulnerabilitiesFound: 0,
        highRiskFindings: 0,
        postureScore: null,
        postureScoreReason: 'No assessments completed yet',
      },
      isMock: false,
    });
    (api.dashboard.getRecentAssessments as any).mockResolvedValue({ data: [], isMock: false });

    renderDashboard();

    await waitFor(() => {
      expect(screen.getByText(/No assessments found/i)).toBeInTheDocument();
      expect(screen.getByRole('button', { name: /Create Your First Assessment/i })).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /Create Your First Assessment/i }));

    await waitFor(() => {
      expect(screen.getByTestId('new-assessment')).toBeInTheDocument();
    });
  });

  it('renders error state with "Try Again" when endpoints fail', async () => {
    (api.dashboard.getSummary as any).mockRejectedValue(new Error('Connection failure'));

    renderDashboard();

    await waitFor(() => {
      expect(screen.getByText(/Failed to load dashboard metrics/i)).toBeInTheDocument();
      expect(screen.getByRole('button', { name: /Try Again/i })).toBeInTheDocument();
    });

    (api.dashboard.getSummary as any).mockResolvedValue({ data: mockSummary, isMock: false });
    fireEvent.click(screen.getByRole('button', { name: /Try Again/i }));

    await waitFor(() => {
      expect(screen.getByText('24')).toBeInTheDocument();
    });
  });

  it('renders 403 forbidden state when user lacks permissions', async () => {
    const forbiddenError = new Error('Access denied');
    (forbiddenError as any).statusCode = 403;
    (api.dashboard.getSummary as any).mockRejectedValue(forbiddenError);

    renderDashboard();

    await waitFor(() => {
      expect(screen.getByText(/Access Restricted/i)).toBeInTheDocument();
      expect(screen.getByText(/You do not have permission to view security dashboard metrics/i)).toBeInTheDocument();
    });
  });
});
