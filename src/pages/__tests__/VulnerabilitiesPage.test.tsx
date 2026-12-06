import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import '@testing-library/jest-dom/vitest';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import VulnerabilitiesPage from '../VulnerabilitiesPage';
import { ToastProvider } from '@/context/ToastContext';
import { api } from '@/api';
import type { Finding } from '@/api/schemas';

vi.mock('@/api', async () => {
  const actual = await vi.importActual<any>('@/api');
  return {
    ...actual,
    api: {
      ...actual.api,
      findings: {
        ...actual.api.findings,
        list: vi.fn(),
      },
      assets: {
        ...actual.api.assets,
        list: vi.fn(),
      },
    },
  };
});

const mockFindingList: Finding[] = [
  {
    id: 'f-test-01',
    assessmentId: 'a-001',
    title: 'Expired TLS Certificate — demo.example.com',
    severity: 'critical',
    status: 'open',
    verification: 'confirmed',
    endpoint: 'demo.example.com:443',
    evidence: 'depth=0 CN = demo.example.com\nverify error:num=10:certificate has expired',
    impact: 'Browser warning blocks user access and breaks transaction flows.',
    detectionMethod: 'TLS handshake probe',
    cve: 'CWE-298',
    cvss: 7.5,
    remediation: ['Renew certificate via Let\'s Encrypt.'],
    detectedAt: '2026-10-10T08:32:00.000Z',
    updatedAt: '2026-10-10T08:32:00.000Z',
    tags: ['tls', 'encryption'],
  },
  {
    id: 'f-test-02',
    assessmentId: 'a-001',
    title: 'Missing Content Security Policy (CSP) Header',
    severity: 'high',
    status: 'open',
    verification: 'confirmed',
    endpoint: 'demo.example.com',
    evidence: 'No CSP header present',
    impact: 'Exposed to XSS attacks.',
    detectionMethod: 'HTTP header analysis',
    cvss: 6.1,
    remediation: ['Add Content-Security-Policy header.'],
    detectedAt: '2026-10-10T08:45:00.000Z',
    updatedAt: '2026-10-10T08:45:00.000Z',
    tags: ['headers', 'xss'],
  },
];

function createTestQueryClient() {
  return new QueryClient({
    defaultOptions: {
      queries: {
        retry: false,
        staleTime: Infinity,
      },
    },
  });
}

function renderComponent(initialRoute = '/vulnerabilities') {
  const queryClient = createTestQueryClient();
  return render(
    <QueryClientProvider client={queryClient}>
      <ToastProvider>
        <MemoryRouter initialEntries={[initialRoute]}>
          <Routes>
            <Route path="/vulnerabilities" element={<VulnerabilitiesPage />} />
          </Routes>
        </MemoryRouter>
      </ToastProvider>
    </QueryClientProvider>,
  );
}

describe('VulnerabilitiesPage Component', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    (api.findings.list as any).mockResolvedValue({
      data: mockFindingList,
      isMock: true,
      pagination: {
        page: 1,
        pageSize: 10,
        totalItems: 2,
        totalPages: 1,
      },
    });
    (api.assets.list as any).mockResolvedValue({
      data: [
        {
          id: 'as-001',
          hostname: 'demo.example.com',
          type: 'domain',
          findingsCount: 2,
          status: 'active',
          scope: 'in_scope',
        },
      ],
      isMock: true,
      pagination: { page: 1, pageSize: 50, totalItems: 1, totalPages: 1 },
    });
  });

  it('renders title, metric cards, and finding table rows', async () => {
    renderComponent();

    // Check header
    expect(screen.getByRole('heading', { name: /Vulnerability Findings/i })).toBeInTheDocument();

    // Metric row items
    expect(await screen.findByText('Critical Severity')).toBeInTheDocument();
    expect(screen.getByText('High Severity')).toBeInTheDocument();
    expect(screen.getByText('Scope Inventory')).toBeInTheDocument();

    // Wait for findings to render (desktop table + mobile card)
    const items = await screen.findAllByText(/Expired TLS Certificate — demo.example.com/i, {}, { timeout: 4000 });
    expect(items.length).toBeGreaterThan(0);
    expect(screen.getAllByText(/Missing Content Security Policy \(CSP\) Header/i).length).toBeGreaterThan(0);
    expect(screen.getAllByText('demo.example.com:443').length).toBeGreaterThan(0);
  });

  it('filters by severity when clicking a metric card', async () => {
    renderComponent();

    await screen.findByText('Critical Severity', {}, { timeout: 4000 });
    const criticalCard = screen.getByRole('button', { name: /Critical Severity/i });
    fireEvent.click(criticalCard);

    await waitFor(() => {
      expect(api.findings.list).toHaveBeenCalledWith(
        expect.objectContaining({
          severity: 'critical',
        }),
      );
    }, { timeout: 4000 });
  });

  it('updates query parameters on server-side search input', async () => {
    renderComponent();

    const items = await screen.findAllByText(/Expired TLS Certificate/i, {}, { timeout: 4000 });
    expect(items.length).toBeGreaterThan(0);
    const searchInput = screen.getByPlaceholderText(/Search findings, CVEs, endpoints/i);
    fireEvent.change(searchInput, { target: { value: 'expired' } });

    await waitFor(
      () => {
        expect(api.findings.list).toHaveBeenCalledWith(
          expect.objectContaining({
            search: 'expired',
          }),
        );
      },
      { timeout: 4000 },
    );
  });

  it('renders empty state when no findings match query', async () => {
    (api.findings.list as any).mockResolvedValue({
      data: [],
      isMock: true,
      pagination: {
        page: 1,
        pageSize: 10,
        totalItems: 0,
        totalPages: 0,
      },
    });

    renderComponent('/vulnerabilities?search=nonexistent');

    expect(await screen.findByText(/No vulnerability findings found/i)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Clear filters/i })).toBeInTheDocument();
  });

  it('renders error state when API request fails', async () => {
    (api.findings.list as any).mockRejectedValue(new Error('Network error'));

    renderComponent();

    expect(await screen.findByText(/Failed to load vulnerability findings/i)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Retry Findings/i })).toBeInTheDocument();
  });
});
