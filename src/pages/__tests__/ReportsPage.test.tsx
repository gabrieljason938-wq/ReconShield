import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import '@testing-library/jest-dom/vitest';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { MemoryRouter } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import ReportsPage from '../ReportsPage';
import { api } from '@/api';

vi.mock('@/api', async () => {
  const actual = await vi.importActual<any>('@/api');
  return {
    ...actual,
    api: {
      ...actual.api,
      reports: {
        ...actual.api.reports,
        list: vi.fn(),
        exportCsv: vi.fn(),
      },
      assessments: {
        ...actual.api.assessments,
        list: vi.fn(),
      },
    },
  };
});

const mockReports = [
  {
    id: 'r-001',
    assessmentId: 'a-001',
    reportId: 'RS-2026-0024',
    generatedAt: '2026-05-24T14:45:00.000Z',
    generatedBy: 'Jason Rivera',
    summary: 'Full perimeter assessment of demo.example.com revealed 12 findings.',
    findingsCount: 12,
    criticalCount: 1,
    highCount: 2,
    mediumCount: 5,
    lowCount: 4,
    informationalCount: 0,
    targetUrl: 'https://demo.example.com',
    profile: 'deep',
    formats: ['pdf', 'csv'],
  },
  {
    id: 'r-002',
    assessmentId: 'a-002',
    reportId: 'RS-2026-0023',
    generatedAt: '2026-05-10T15:45:00.000Z',
    generatedBy: 'Jason Rivera',
    summary: 'Perimeter check of api.example.com revealed 6 findings.',
    findingsCount: 6,
    criticalCount: 0,
    highCount: 1,
    mediumCount: 3,
    lowCount: 2,
    informationalCount: 0,
    targetUrl: 'https://api.example.com',
    profile: 'api_only',
    formats: ['pdf', 'csv'],
  },
];

function renderWithClient() {
  const queryClient = new QueryClient({
    defaultOptions: {
      queries: { retry: false, gcTime: 0 },
    },
  });

  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter>
        <ReportsPage />
      </MemoryRouter>
    </QueryClientProvider>
  );
}

describe('ReportsPage Hub Component', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(api.reports.list).mockResolvedValue({
      data: mockReports as any,
      isMock: true,
    });
    vi.mocked(api.assessments.list).mockResolvedValue({
      data: [],
      total: 0,
      page: 1,
      pageSize: 20,
      hasNextPage: false,
      hasPrevPage: false,
      isMock: true,
    });
  });

  it('renders page header, KPI cards, and report list items', async () => {
    renderWithClient();

    expect(await screen.findByText('Security Reports')).toBeInTheDocument();
    expect(screen.getByText('Total Audit Reports')).toBeInTheDocument();
    expect(screen.getByText('Avg Posture Score')).toBeInTheDocument();

    // Verify report rows
    expect(screen.getByText('RS-2026-0024')).toBeInTheDocument();
    expect(screen.getByText('demo.example.com')).toBeInTheDocument();
    expect(screen.getByText('RS-2026-0023')).toBeInTheDocument();
    expect(screen.getByText('api.example.com')).toBeInTheDocument();
  });

  it('filters reports using the search input', async () => {
    renderWithClient();

    await screen.findByText('RS-2026-0024');

    const searchInput = screen.getByPlaceholderText(/search by target url/i);
    fireEvent.change(searchInput, { target: { value: 'api.example' } });

    expect(screen.getByText('api.example.com')).toBeInTheDocument();
    expect(screen.queryByText('demo.example.com')).not.toBeInTheDocument();
  });

  it('filters reports using the profile buttons', async () => {
    renderWithClient();

    await screen.findByText('RS-2026-0024');

    const apiOnlyBtn = screen.getByRole('button', { name: 'API Only' });
    fireEvent.click(apiOnlyBtn);

    expect(screen.getByText('api.example.com')).toBeInTheDocument();
    expect(screen.queryByText('demo.example.com')).not.toBeInTheDocument();
  });

  it('links to /reports/:id from View Report button', async () => {
    renderWithClient();

    const viewLinks = await screen.findAllByRole('link', { name: /view report/i });
    expect(viewLinks[0]).toHaveAttribute('href', '/reports/a-001');
  });
});
