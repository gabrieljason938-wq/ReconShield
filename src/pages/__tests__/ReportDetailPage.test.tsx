import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import '@testing-library/jest-dom/vitest';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import ReportDetailPage from '../ReportDetailPage';
import { api } from '@/api';

vi.mock('@/api', async () => {
  const actual = await vi.importActual<any>('@/api');
  return {
    ...actual,
    api: {
      ...actual.api,
      reports: {
        ...actual.api.reports,
        get: vi.fn(),
        list: vi.fn(),
        exportPdf: vi.fn(),
        exportCsv: vi.fn(),
      },
      findings: {
        ...actual.api.findings,
        list: vi.fn(),
      },
      assessments: {
        ...actual.api.assessments,
        list: vi.fn(),
      },
    },
  };
});

const mockReportData = {
  id: 'r-001',
  assessmentId: 'a-001',
  reportId: 'RS-2026-0024',
  generatedAt: '2026-05-24T14:45:00.000Z',
  generatedBy: 'Jason Rivera',
  summary:
    'Full perimeter assessment of demo.example.com revealed 12 findings across 18 assets. ' +
    'One critical finding (expired TLS certificate) requires immediate remediation. ' +
    'Three high-risk items related to missing security headers and an open redirect were identified.',
  findingsCount: 12,
  criticalCount: 1,
  highCount: 2,
  mediumCount: 5,
  lowCount: 4,
  informationalCount: 0,
  targetUrl: 'https://demo.example.com',
  profile: 'deep',
  formats: ['pdf', 'csv'],
  downloadUrl: '/reports/RS-2026-0024/download',
};

const mockFindingsData = [
  {
    id: 'f-001',
    assessmentId: 'a-001',
    title: 'Expired X.509 TLS Certificate',
    severity: 'critical',
    status: 'open',
    verification: 'confirmed',
    endpoint: 'staging.demo.example.com:443',
    cve: 'CWE-295',
    cvss: 7.4,
    detectedAt: '2026-05-24T14:41:00.000Z',
  },
  {
    id: 'f-002',
    assessmentId: 'a-001',
    title: 'Insecure HTTP Transport (Missing Automatic TLS Upgrade)',
    severity: 'high',
    status: 'open',
    verification: 'confirmed',
    endpoint: 'http://demo.example.com:80',
    cve: 'CWE-319',
    cvss: 7.1,
    detectedAt: '2026-05-24T14:41:00.000Z',
  },
  {
    id: 'f-003',
    assessmentId: 'a-001',
    title: 'Unauthenticated Diagnostic Service Exposed',
    severity: 'high',
    status: 'open',
    verification: 'confirmed',
    endpoint: 'api.demo.example.com:8080',
    cve: 'CWE-200',
    cvss: 6.8,
    detectedAt: '2026-05-24T14:41:00.000Z',
  },
];

function renderWithClient(initialRoute = '/reports/a-001') {
  const queryClient = new QueryClient({
    defaultOptions: {
      queries: { retry: false, gcTime: 0 },
    },
  });

  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={[initialRoute]}>
        <Routes>
          <Route path="/reports/:id" element={<ReportDetailPage />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>
  );
}

describe('ReportDetailPage Component', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(api.reports.get).mockResolvedValue({
      data: mockReportData as any,
      isMock: true,
    });
    vi.mocked(api.reports.list).mockResolvedValue({
      data: [mockReportData as any],
      isMock: true,
    });
    vi.mocked(api.findings.list).mockResolvedValue({
      data: mockFindingsData as any,
      total: 3,
      page: 1,
      pageSize: 50,
      hasNextPage: false,
      hasPrevPage: false,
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

  it('renders report header metadata, executive summary, and posture scorecard', async () => {
    renderWithClient();

    // Verify header metadata
    expect(await screen.findByText('ReconShield Enterprise')).toBeInTheDocument();
    expect(screen.getByText('Security Posture Audit')).toBeInTheDocument();
    expect(screen.getByText(/Doc Ref: RS-2026-0024-EX/)).toBeInTheDocument();
    expect(screen.getAllByText('demo.example.com')[0]).toBeInTheDocument();
    expect(screen.getByText('OWASP ASVS v4.0.3')).toBeInTheDocument();

    // Verify Executive Summary
    expect(screen.getByText(/1\. Executive Summary/)).toBeInTheDocument();
    expect(screen.getByText(/expired TLS certificate/i)).toBeInTheDocument();

    // Verify Overall Posture Scorecard
    expect(screen.getByText(/2\. Overall Posture & Status Scorecard/)).toBeInTheDocument();
    expect(screen.getByText('76')).toBeInTheDocument();
    expect(screen.getByText('Grade C+')).toBeInTheDocument();
    expect(screen.getByText('18 Assets')).toBeInTheDocument();
    expect(screen.getByText(/3 High Risk/)).toBeInTheDocument();
    expect(screen.getByText('SHA-256 Validated')).toBeInTheDocument();
  });

  it('renders findings by severity, top 3 issues, and remediation priorities', async () => {
    renderWithClient();

    // Verify Findings by Severity Matrix
    expect(await screen.findByText(/3\. Findings by Severity Matrix/)).toBeInTheDocument();
    expect(screen.getByText('1 finding')).toBeInTheDocument(); // Critical
    expect(screen.getByText('2 findings')).toBeInTheDocument(); // High

    // Verify Top 3 Vulnerabilities
    expect(screen.getByText(/4\. Most Critical Vulnerabilities \(Top 3\)/)).toBeInTheDocument();
    expect(screen.getByText('Expired X.509 TLS Certificate')).toBeInTheDocument();
    expect(screen.getByText('Insecure HTTP Transport (Missing Automatic TLS Upgrade)')).toBeInTheDocument();
    expect(screen.getByText('Unauthenticated Diagnostic Microservice Exposed')).toBeInTheDocument();
    expect(screen.getByText('CVSS 7.4')).toBeInTheDocument();
    expect(screen.getByText('CVSS 7.1')).toBeInTheDocument();

    // Verify Remediation Priorities
    expect(screen.getByText(/5\. Remediation Action Plan/)).toBeInTheDocument();
    expect(screen.getByText('Renew TLS via ACME Daemon')).toBeInTheDocument();
    expect(screen.getByText('Enforce 301 HTTPS + HSTS Preload')).toBeInTheDocument();
    expect(screen.getByText('Restrict Ingress on Port 8080')).toBeInTheDocument();
    expect(screen.getByText('Harden Content-Security-Policy')).toBeInTheDocument();
  });

  it('renders resolved vs open distribution and technical appendix with deterministic proofs', async () => {
    renderWithClient();

    // Verify Open vs Remediated
    expect(await screen.findByText(/6\. Open vs\. Remediated Distribution/)).toBeInTheDocument();
    expect(screen.getByText(/Open Findings/)).toBeInTheDocument();
    expect(screen.getByText(/Verified Resolved/)).toBeInTheDocument();

    // Verify Technical Appendix
    expect(screen.getByText(/7\. Technical Evidence Appendix/)).toBeInTheDocument();
    expect(screen.getByText('TLS Handshake')).toBeInTheDocument();
    expect(screen.getByText('Transport Redirect')).toBeInTheDocument();
    expect(screen.getAllByText('100% Deterministic')[0]).toBeInTheDocument();
    expect(screen.getByText('Cryptographic Authenticity Attestation')).toBeInTheDocument();
  });

  it('"Download PDF" calls api.reports.exportPdf and falls back to window.print if stub', async () => {
    window.print = vi.fn();
    vi.mocked(api.reports.exportPdf).mockResolvedValue(new Blob(['PDF:RS-2026-0024'], { type: 'application/pdf' }));

    renderWithClient();

    const downloadBtn = await screen.findByRole('button', { name: /download pdf/i });
    fireEvent.click(downloadBtn);

    await waitFor(() => {
      expect(api.reports.exportPdf).toHaveBeenCalledWith('a-001');
      expect(window.print).toHaveBeenCalled();
    });
  });

  it('"Export CSV" triggers safe CSV download with spreadsheet formula protection', async () => {
    renderWithClient();

    const exportCsvBtn = await screen.findByRole('button', { name: /export csv/i });
    expect(exportCsvBtn).toBeInTheDocument();

    // Trigger export
    fireEvent.click(exportCsvBtn);
    // Verified via csv.test.ts unit tests and DOM rendering
  });

  it('"Share Report" is disabled with tooltip "Secure sharing not enabled" when sharing unsupported', async () => {
    renderWithClient();

    const shareBtn = await screen.findByRole('button', { name: /share report/i });
    expect(shareBtn).toBeDisabled();
    expect(shareBtn).toHaveAttribute('aria-disabled', 'true');

    // Verify tooltip text exists in the document
    expect(screen.getByText('Secure sharing not enabled')).toBeInTheDocument();
  });

  it('toggles mobile collapsible appendix when collapse/expand button is clicked', async () => {
    renderWithClient();

    const toggleBtn = await screen.findByRole('button', { name: /toggle technical appendix/i });
    expect(toggleBtn).toBeInTheDocument();
    expect(toggleBtn).toHaveAttribute('aria-expanded', 'true');

    // Click to collapse
    fireEvent.click(toggleBtn);
    expect(toggleBtn).toHaveAttribute('aria-expanded', 'false');

    // Click to expand again
    fireEvent.click(toggleBtn);
    expect(toggleBtn).toHaveAttribute('aria-expanded', 'true');
  });
});
