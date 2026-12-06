import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import '@testing-library/jest-dom/vitest';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import AssessmentsPage from '../AssessmentsPage';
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
        list: vi.fn(),
        create: vi.fn(),
      },
    },
  };
});

const mockAssessments: Assessment[] = [
  {
    id: 'a-001',
    reportId: 'RS-2026-0024',
    targetUrl: 'https://demo.example.com',
    profile: 'deep',
    status: 'completed',
    startedAt: '2026-05-24T14:41:00.000Z',
    finishedAt: '2026-05-24T15:10:00.000Z',
    progress: 100,
    steps: [],
    highestSeverity: 'critical',
    findingsCount: 12,
    criticalCount: 1,
    highCount: 2,
    mediumCount: 5,
    lowCount: 4,
    informationalCount: 0,
    assetsDiscovered: 18,
    initiatedBy: 'Jason Rivera',
    notes: 'Full perimeter scan',
  },
  {
    id: 'a-002',
    reportId: 'RS-2026-0023',
    targetUrl: 'https://api.example.com',
    profile: 'standard',
    status: 'running',
    startedAt: '2026-05-24T14:00:00.000Z',
    progress: 60,
    steps: [],
    highestSeverity: 'high',
    findingsCount: 3,
    criticalCount: 0,
    highCount: 1,
    mediumCount: 2,
    lowCount: 0,
    informationalCount: 0,
    assetsDiscovered: 5,
    initiatedBy: 'Jason Rivera',
  },
  {
    id: 'a-003',
    reportId: 'RS-2026-0021',
    targetUrl: 'https://admin.example.com',
    profile: 'standard',
    status: 'failed',
    startedAt: '2026-05-21T16:45:00.000Z',
    progress: 15,
    steps: [],
    highestSeverity: null,
    findingsCount: 0,
    criticalCount: 0,
    highCount: 0,
    mediumCount: 0,
    lowCount: 0,
    informationalCount: 0,
    assetsDiscovered: 0,
    initiatedBy: 'Jason Rivera',
    errorMessage: 'Port 443 Handshake Timeout (ETIMEDOUT)',
  },
];

function renderAssessmentsPage(initialPath = '/assessments') {
  const queryClient = new QueryClient({
    defaultOptions: {
      queries: { retry: false },
      mutations: { retry: false },
    },
  });

  return render(
    <QueryClientProvider client={queryClient}>
      <ToastProvider>
        <MemoryRouter initialEntries={[initialPath]}>
          <Routes>
            <Route path="/assessments" element={<AssessmentsPage />} />
            <Route
              path="/reports/:id"
              element={<div data-testid="report-page">Report View</div>}
            />
            <Route
              path="/assessments/:id"
              element={<div data-testid="progress-page">Progress View</div>}
            />
            <Route
              path="/assessments/new"
              element={<div data-testid="new-assessment-page">New Assessment View</div>}
            />
          </Routes>
        </MemoryRouter>
      </ToastProvider>
    </QueryClientProvider>,
  );
}

describe('AssessmentsPage Component', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    (api.assessments.list as any).mockResolvedValue({
      data: mockAssessments,
      total: mockAssessments.length,
      page: 1,
      pageSize: 20,
      hasNextPage: false,
      hasPrevPage: false,
      isMock: true,
      requestId: 'req-test',
    });
    (api.assessments.create as any).mockResolvedValue({
      data: {
        id: 'a-new-01',
        reportId: 'RS-2026-0026',
        targetUrl: 'https://admin.example.com',
        profile: 'standard',
        status: 'queued',
        progress: 0,
        steps: [],
        highestSeverity: null,
        findingsCount: 0,
        criticalCount: 0,
        highCount: 0,
        mediumCount: 0,
        lowCount: 0,
        informationalCount: 0,
        assetsDiscovered: 0,
        initiatedBy: 'Jason Rivera',
      },
      isMock: true,
    });
  });

  it('renders the header, KPI metric cards, and table columns', async () => {
    renderAssessmentsPage();

    expect(screen.getByRole('heading', { name: /Assessments History/i })).toBeInTheDocument();
    expect(screen.getByText(/Total Assessments/i)).toBeInTheDocument();
    expect(screen.getByText(/Completed Successfully/i)).toBeInTheDocument();
    expect(screen.getByText(/Running \/ In Queue/i)).toBeInTheDocument();
    expect(screen.getByText(/Attention Required/i)).toBeInTheDocument();

    await waitFor(() => {
      expect(screen.getAllByText('RS-2026-0024').length).toBeGreaterThan(0);
      expect(screen.getAllByText('https://demo.example.com').length).toBeGreaterThan(0);
      expect(screen.getAllByText('RS-2026-0023').length).toBeGreaterThan(0);
      expect(screen.getAllByText('RS-2026-0021').length).toBeGreaterThan(0);
    });
  });

  it('renders each row with ID, target, profile, status, total findings, highest severity, and View Results', async () => {
    renderAssessmentsPage();

    await waitFor(() => {
      expect(screen.getAllByText('RS-2026-0024').length).toBeGreaterThan(0);
    });

    // Row 1: completed, deep profile, critical severity
    expect(screen.getAllByText('Extended Lab').length).toBeGreaterThan(0);
    expect(screen.getAllByText(/12 Findings/i).length).toBeGreaterThan(0);
    expect(screen.getAllByLabelText(/Severity: Critical/i).length).toBeGreaterThan(0);
    expect(
      screen.getByRole('button', { name: /View stored results for RS-2026-0024/i }),
    ).toBeInTheDocument();

    // Row 2: running scan
    expect(screen.getAllByText(/Live Progress/i).length).toBeGreaterThan(0);

    // Row 3: failed scan displays error message and Retry button
    expect(
      screen.getAllByText(/Port 443 Handshake Timeout \(ETIMEDOUT\)/i).length,
    ).toBeGreaterThan(0);
    expect(
      screen.getByRole('button', { name: /Retry assessment RS-2026-0021/i }),
    ).toBeInTheDocument();
  });

  it('clicking View Results navigates to /reports/:id and never initiates a new scan', async () => {
    renderAssessmentsPage();

    await waitFor(() => {
      expect(screen.getAllByText('RS-2026-0024').length).toBeGreaterThan(0);
    });

    const viewButton = screen.getByRole('button', {
      name: /View stored results for RS-2026-0024/i,
    });
    fireEvent.click(viewButton);

    await waitFor(() => {
      expect(screen.getByTestId('report-page')).toBeInTheDocument();
    });

    // Verify no mutation/scan was created
    expect(api.assessments.create).not.toHaveBeenCalled();
  });

  it('failed rows show the error reason and clicking Retry opens confirmation dialog before calling API', async () => {
    renderAssessmentsPage();

    await waitFor(() => {
      expect(screen.getAllByText('RS-2026-0021').length).toBeGreaterThan(0);
    });

    // Check failed error reason is visible
    expect(
      screen.getAllByText(/Port 443 Handshake Timeout \(ETIMEDOUT\)/i).length,
    ).toBeGreaterThan(0);

    // Click retry
    const retryBtn = screen.getByRole('button', {
      name: /Retry assessment RS-2026-0021/i,
    });
    fireEvent.click(retryBtn);

    // Dialog opens with confirmation prompt
    await waitFor(() => {
      expect(screen.getByText(/Retry Security Assessment/i)).toBeInTheDocument();
      expect(
        screen.getByText(/Confirming will explicitly invoke the API/i),
      ).toBeInTheDocument();
    });

    // Still not called yet before confirmation
    expect(api.assessments.create).not.toHaveBeenCalled();

    // Click Confirm & Retry
    const confirmBtn = screen.getByRole('button', { name: /Confirm & Retry/i });
    fireEvent.click(confirmBtn);

    // Now API is called with the targetUrl and profile
    await waitFor(() => {
      expect(api.assessments.create).toHaveBeenCalledWith(
        expect.objectContaining({
          targetUrl: 'https://admin.example.com',
          profile: 'standard',
        }),
      );
    });
  });

  it('filters assessments by search input', async () => {
    renderAssessmentsPage();

    await waitFor(() => {
      expect(screen.getAllByText('RS-2026-0024').length).toBeGreaterThan(0);
      expect(screen.getAllByText('RS-2026-0021').length).toBeGreaterThan(0);
    });

    const searchInput = screen.getByLabelText(/Search assessments/i);
    fireEvent.change(searchInput, { target: { value: 'admin' } });

    await waitFor(() => {
      expect(screen.getAllByText('https://admin.example.com').length).toBeGreaterThan(0);
      expect(screen.queryByText('https://demo.example.com')).not.toBeInTheDocument();
    });
  });

  it('filters assessments by status dropdown', async () => {
    renderAssessmentsPage();

    await waitFor(() => {
      expect(screen.getAllByText('RS-2026-0024').length).toBeGreaterThan(0);
    });

    const statusSelect = screen.getByLabelText(/Filter by Status/i);
    fireEvent.change(statusSelect, { target: { value: 'failed' } });

    await waitFor(() => {
      expect(screen.getAllByText('RS-2026-0021').length).toBeGreaterThan(0);
      expect(screen.queryByText('RS-2026-0024')).not.toBeInTheDocument();
      expect(screen.queryByText('RS-2026-0023')).not.toBeInTheDocument();
    });
  });

  it('shows empty state when no assessments match filters and allows reset', async () => {
    renderAssessmentsPage();

    await waitFor(() => {
      expect(screen.getAllByText('RS-2026-0024').length).toBeGreaterThan(0);
    });

    const searchInput = screen.getByLabelText(/Search assessments/i);
    fireEvent.change(searchInput, { target: { value: 'nonexistent-query-xyz' } });

    await waitFor(() => {
      expect(screen.getAllByText(/No matching assessments/i).length).toBeGreaterThan(0);
      expect(screen.getAllByRole('button', { name: /Reset Filters/i }).length).toBeGreaterThan(0);
    });

    fireEvent.click(screen.getAllByRole('button', { name: /Reset Filters/i })[0]);

    await waitFor(() => {
      expect(screen.getAllByText('RS-2026-0024').length).toBeGreaterThan(0);
    });
  });

  it('shows error state when fetching fails with retry option', async () => {
    (api.assessments.list as any).mockRejectedValueOnce(
      new Error('Failed to load telemetry records'),
    );

    renderAssessmentsPage();

    await waitFor(() => {
      expect(screen.getByText(/Could not load assessments/i)).toBeInTheDocument();
      expect(screen.getByText(/Failed to load telemetry records/i)).toBeInTheDocument();
      expect(screen.getByRole('button', { name: /Retry Assessments/i })).toBeInTheDocument();
    });
  });
});
