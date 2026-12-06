import * as React from 'react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, waitFor, fireEvent } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter, Routes, Route } from 'react-router-dom';
import AssetsPage from '../AssetsPage';
import { api } from '@/api';
import type { Asset, Finding } from '@/api/schemas';

vi.mock('@/api', async (importOriginal) => {
  const actual = await importOriginal<typeof import('@/api')>();
  return {
    ...actual,
    api: {
      ...actual.api,
      assets: {
        ...actual.api.assets,
        list: vi.fn(),
        get: vi.fn(),
      },
      findings: {
        ...actual.api.findings,
        list: vi.fn(),
      },
    },
  };
});

const mockAssets: Asset[] = [
  {
    id: 'as-001',
    hostname: 'demo.example.com',
    ip: '93.184.216.34',
    type: 'domain',
    service: 'nginx',
    version: '1.18.0',
    findingsCount: 6,
    lastAssessedAt: '2026-10-10T10:22:00.000Z',
    status: 'active',
    scope: 'in_scope',
    ports: [80, 443],
    technologies: ['nginx/1.18.0'],
    riskScore: 72,
    asn: 'AS63949 Akamai Connected Cloud',
    reverseDns: 'li1045-156.members.linode.com',
    firstDiscoveredAt: '2026-05-12T08:00:00.000Z',
    scopeToken: 'SCP-88219-AUTH (SOW Verified)',
  },
  {
    id: 'as-006',
    hostname: '93.184.216.34',
    ip: '93.184.216.34',
    type: 'ip',
    findingsCount: 0,
    lastAssessedAt: '2026-10-10T10:22:00.000Z',
    status: 'active',
    scope: 'in_scope',
    ports: [22, 80, 443],
    riskScore: 40,
    // version is intentionally undefined to test "Unknown" display
  },
  {
    id: 'as-012',
    hostname: 'metrics.demo.example.com',
    ip: '93.184.216.44',
    type: 'subdomain',
    service: 'Prometheus',
    version: '2.45.0',
    findingsCount: 2,
    lastAssessedAt: '2026-10-10T10:22:00.000Z',
    status: 'active',
    scope: 'requires_authorization',
    ports: [9090],
    riskScore: 55,
    scopeToken: 'Needs Authorization',
  },
];

const mockFindings: Finding[] = [
  {
    id: 'f-001',
    assessmentId: 'a-001',
    assetId: 'as-001',
    title: 'Expired TLS Certificate — demo.example.com',
    severity: 'critical',
    status: 'open',
    verification: 'confirmed',
    endpoint: 'demo.example.com:443',
    evidence: 'Expired On: 2026-09-01',
    impact: 'Man-in-the-middle interception possible.',
    detectionMethod: 'TLS handshake analysis',
    cve: 'CVE-2021-3449',
    cvss: 7.5,
    remediation: ['Renew TLS certificate immediately.'],
    detectedAt: '2026-10-10T08:32:00.000Z',
    updatedAt: '2026-10-10T08:32:00.000Z',
  },
];

function renderWithClient(initialUrl = '/assets') {
  const queryClient = new QueryClient({
    defaultOptions: {
      queries: {
        retry: false,
      },
    },
  });

  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={[initialUrl]}>
        <Routes>
          <Route path="/assets" element={<AssetsPage />} />
          <Route path="/vulnerabilities/:id" element={<div>Finding Detail Destination</div>} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe('AssetsPage Component', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    (api.assets.list as any).mockResolvedValue({
      data: mockAssets,
      pagination: {
        page: 1,
        pageSize: 8,
        totalCount: mockAssets.length,
        totalPages: 1,
        hasNextPage: false,
        hasPrevPage: false,
      },
      isMock: true,
    });
    (api.findings.list as any).mockResolvedValue({
      data: mockFindings,
      pagination: {
        page: 1,
        pageSize: 20,
        totalCount: mockFindings.length,
        totalPages: 1,
        hasNextPage: false,
        hasPrevPage: false,
      },
      isMock: true,
    });
  });

  it('renders summary metric cards, search, filters, and asset items', async () => {
    renderWithClient();

    // Verify Title & Metric Cards
    expect(await screen.findByRole('heading', { name: /asset inventory/i })).toBeInTheDocument();
    expect(screen.getAllByText(/total assets/i).length).toBeGreaterThan(0);
    expect(screen.getAllByText(/domains/i).length).toBeGreaterThan(0);

    // Verify Search and Filters
    expect(
      screen.getByPlaceholderText(/search by hostname, ip, or service/i),
    ).toBeInTheDocument();
    expect(screen.getByRole('combobox', { name: /filter by asset type/i })).toBeInTheDocument();
    expect(screen.getByRole('combobox', { name: /filter by scope/i })).toBeInTheDocument();

    // Verify table items rendered
    const hostElements = await screen.findAllByText('demo.example.com');
    expect(hostElements.length).toBeGreaterThan(0);
  });

  it('renders the scope indicator column with "In scope" and "Requires authorization" with lock icon and tooltip', async () => {
    renderWithClient();

    // "In scope" badge
    const inScopeBadges = await screen.findAllByText(/in scope/i);
    expect(inScopeBadges.length).toBeGreaterThan(0);

    // "Requires authorization" / "Requires Auth" badge with accessible label and lock icon
    const requiresAuthBadges = await screen.findAllByText(/requires auth/i);
    expect(requiresAuthBadges.length).toBeGreaterThan(0);

    // Tooltip check on hover or focus
    const authElement = screen.getByLabelText(
      /requires authorization: out of current assessment mandate — requires signed sow/i,
    );
    expect(authElement).toBeInTheDocument();
  });

  it('shows "Unknown" for versions that are not reliably identified', async () => {
    renderWithClient();

    // as-006 has undefined version
    const unknownBadges = await screen.findAllByText(/unknown/i);
    expect(unknownBadges.length).toBeGreaterThan(0);
  });

  it('renders mobile expandable cards with accessible disclosure buttons (aria-expanded)', async () => {
    renderWithClient();

    // Disclosure buttons have aria-expanded and aria-controls
    const expandButtons = await screen.findAllByRole('button', {
      name: /expand details for/i,
    });
    expect(expandButtons.length).toBeGreaterThan(0);
    expect(expandButtons[0]).toHaveAttribute('aria-expanded', 'false');
    expect(expandButtons[0]).toHaveAttribute('aria-controls');

    // Click disclosure button to expand
    fireEvent.click(expandButtons[0]);

    // Should now be expanded
    expect(expandButtons[0]).toHaveAttribute('aria-expanded', 'true');
    expect(screen.getAllByText(/ip & ports/i).length).toBeGreaterThan(0);
  });

  it('renders asset detail side panel with services, associated findings linking to /vulnerabilities/:id, and last assessment', async () => {
    renderWithClient('/assets?selected=as-001');

    // Network Topology & Metadata Section
    expect(await screen.findByText(/network topology & metadata/i)).toBeInTheDocument();
    expect(screen.getByText(/li1045-156.members.linode.com/i)).toBeInTheDocument();

    // Detected Services & Ports Section
    expect(screen.getByText(/detected services & ports/i)).toBeInTheDocument();

    // Associated Findings Section linking to /vulnerabilities/:id
    expect(await screen.findByText(/associated findings/i)).toBeInTheDocument();
    const linkToFinding = screen.getByRole('link', { name: /view finding details/i });
    expect(linkToFinding).toHaveAttribute('href', '/vulnerabilities/f-001');

    // Assessment History Section
    expect(screen.getByText(/assessment history/i)).toBeInTheDocument();
  });

  it('renders empty state when no assets match filters', async () => {
    (api.assets.list as any).mockResolvedValueOnce({
      data: [],
      pagination: {
        page: 1,
        pageSize: 8,
        totalCount: 0,
        totalPages: 1,
        hasNextPage: false,
        hasPrevPage: false,
      },
      isMock: true,
    });

    renderWithClient();

    expect(await screen.findByText(/no assets match your filter criteria/i)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /reset all filters/i })).toBeInTheDocument();
  });

  it('renders error state when API request fails', async () => {
    (api.assets.list as any).mockRejectedValueOnce(new Error('Network error'));

    renderWithClient();

    expect(await screen.findByText(/could not load asset inventory/i)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /try again/i })).toBeInTheDocument();
  });
});
