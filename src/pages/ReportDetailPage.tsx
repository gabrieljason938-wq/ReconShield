import React, { useState } from 'react';
import { useParams, useNavigate, Link } from 'react-router-dom';
import {
  ArrowLeft,
  FileText,
  Download,
  Share2,
  Table,
  Eye,
  AlertTriangle,
  CheckCircle2,
  Lock,
  ChevronDown,
  RefreshCw,
  ExternalLink,
  ShieldAlert,
  Loader2,
} from 'lucide-react';
import { useReport, useReports } from '@/api/hooks/useReports';
import { useFindings } from '@/api/hooks/useFindings';
import { useAssessments } from '@/api/hooks/useAssessments';
import { api } from '@/api';
import { ReportDocument } from '@/features/reports/ReportDocument';
import { generateCsv, downloadCsvFile } from '@/lib/csv';
import { DemoBadge } from '@/components/ui/Badge';
import type { Finding } from '@/types';

export default function ReportDetailPage() {
  const { id = 'a-001' } = useParams<{ id: string }>();
  const navigate = useNavigate();

  // State
  const [isExportingPdf, setIsExportingPdf] = useState(false);
  const [isExportingCsv, setIsExportingCsv] = useState(false);
  const [dropdownOpen, setDropdownOpen] = useState(false);
  const [viewMode, setViewMode] = useState<'document' | 'raw'>('document');

  // Queries
  const {
    data: reportEnvelope,
    isLoading: reportLoading,
    error: reportError,
    refetch: refetchReport,
  } = useReport(id);

  const { data: reportsListEnvelope } = useReports();
  const { data: assessmentsEnvelope } = useAssessments();

  const report = reportEnvelope?.data;
  const assessmentId = report?.assessmentId || id;

  const { data: findingsEnvelope } = useFindings({ assessmentId });
  const findings: Finding[] = findingsEnvelope?.data || [];

  // Determine if sharing is supported by API
  const isSharingSupported = Boolean(
    (report as any)?.sharingSupported ||
    (report as any)?.canShare ||
    (report as any)?.formats?.includes('share')
  );

  // Handle Download PDF: call backend endpoint exportPdf, fallback to window.print()
  const handleDownloadPdf = async () => {
    setIsExportingPdf(true);
    try {
      const blob = await api.reports.exportPdf(assessmentId);
      // Check if backend returned real PDF file (more than stub string)
      if (blob && blob.size > 100) {
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `${report?.reportId || 'Report'}.pdf`;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        URL.revokeObjectURL(url);
      } else {
        // Fallback to window.print for pristine A4 browser print to PDF
        if (typeof window !== 'undefined' && typeof window.print === 'function') {
          window.print();
        }
      }
    } catch (err) {
      console.warn('Backend exportPdf failed or unavailable, falling back to window.print():', err);
      if (typeof window !== 'undefined' && typeof window.print === 'function') {
        window.print();
      }
    } finally {
      setIsExportingPdf(false);
    }
  };

  // Handle Export CSV: call backend exportCsv or generate CSV with spreadsheet formula injection defense (= + - @ prefixed with ')
  const handleExportCsv = async () => {
    setIsExportingCsv(true);
    try {
      const blob = await api.reports.exportCsv(assessmentId);
      const text = await blob.text();
      downloadCsvFile(text, `${report?.reportId || 'RS-Report'}-findings.csv`);
    } catch {
      const csvContent = generateCsv(
        [
          { key: 'id', label: 'Finding ID' },
          { key: 'title', label: 'Vulnerability Title' },
          { key: 'severity', label: 'Severity' },
          { key: 'status', label: 'Triage Status' },
          { key: 'verification', label: 'Verification' },
          { key: 'endpoint', label: 'Target Endpoint' },
          { key: 'cve', label: 'CWE / CVE' },
          { key: 'cvss', label: 'CVSS Score' },
          { key: 'detectedAt', label: 'Detected At' },
        ],
        findings as any
      );

      const filename = `${report?.reportId || 'RS-Report'}-findings.csv`;
      downloadCsvFile(csvContent, filename);
    } finally {
      setIsExportingCsv(false);
    }
  };

  // Loading Skeleton
  if (reportLoading) {
    return (
      <div className="flex flex-col gap-6 animate-pulse max-w-6xl mx-auto">
        <div className="h-6 w-32 bg-[#DFEBE1] rounded" />
        <div className="h-16 w-full bg-[#DFEBE1] rounded-xl" />
        <div className="flex justify-center">
          <div className="w-full max-w-[880px] h-[900px] bg-white rounded-xl border border-[#DFEBE1] p-12 flex flex-col gap-8">
            <div className="h-20 bg-[#EAF7ED] rounded-xl" />
            <div className="h-32 bg-[#F0FDF2] rounded-xl" />
            <div className="grid grid-cols-4 gap-4">
              <div className="h-24 bg-[#EAF7ED] rounded-xl" />
              <div className="h-24 bg-[#EAF7ED] rounded-xl" />
              <div className="h-24 bg-[#EAF7ED] rounded-xl" />
              <div className="h-24 bg-[#EAF7ED] rounded-xl" />
            </div>
            <div className="h-64 bg-[#EAF7ED] rounded-xl" />
          </div>
        </div>
      </div>
    );
  }

  // Error State
  if (reportError || !report) {
    return (
      <div className="flex flex-col items-center justify-center p-12 text-center bg-white rounded-2xl border border-[#E5E7EB] shadow-sm max-w-xl mx-auto my-12">
        <div className="w-14 h-14 rounded-2xl bg-[#FFDAD6] text-[#93000A] flex items-center justify-center mb-4">
          <ShieldAlert size={28} />
        </div>
        <h2 className="text-xl font-bold text-[#131E18]">Report Not Found</h2>
        <p className="text-sm text-[#6F7A71] mt-2 mb-6">
          Unable to locate security report for identifier &ldquo;{id}&rdquo;. It may not have finished generating or the assessment ID is invalid.
        </p>
        <div className="flex items-center gap-3">
          <button
            onClick={() => refetchReport()}
            className="px-4 py-2 rounded-lg bg-[#26734D] text-white text-xs font-semibold hover:bg-[#1B5238] transition-colors flex items-center gap-2"
          >
            <RefreshCw size={14} />
            <span>Retry Loading</span>
          </button>
          <Link
            to="/reports"
            className="px-4 py-2 rounded-lg bg-white border border-[#E5E7EB] text-[#131E18] text-xs font-semibold hover:bg-[#F8FAF8] transition-colors"
          >
            Back to Reports
          </Link>
        </div>
      </div>
    );
  }

  const reportsList = reportsListEnvelope?.data || [];
  const currentReportId = report.reportId || id;
  const currentTarget = report.targetUrl;

  return (
    <div className="flex flex-col gap-6 w-full">
      {/* ========================================================= */}
      {/* Sub-Header & Live Breadcrumb Ribbon (No Print) */}
      {/* ========================================================= */}
      <section className="no-print flex flex-col gap-2 bg-white p-4 rounded-xl shadow-sm border border-[#E5E7EB]">
        <div className="flex flex-wrap items-center justify-between gap-2 pb-1 border-b border-[#F4F5F7]">
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <Link
              to="/reports"
              className="inline-flex items-center gap-1 text-[#6F7A71] hover:text-[#131E18] font-medium transition-colors"
            >
              <ArrowLeft size={13} />
              <span>Reports</span>
            </Link>
            <span className="text-[#BFC9C0]">/</span>
            <DemoBadge />
            <span className="text-[#BFC9C0]">/</span>
            <span className="font-mono text-[#131E18] font-semibold">{currentReportId}</span>
            <span className="text-[#BFC9C0]">/</span>
            <span className="text-[#3F4942] truncate max-w-xs">{currentTarget}</span>
            <span className="text-[#BFC9C0]">/</span>
            <span className="text-[#3F4942]">
              Lead: <strong className="text-[#131E18] font-medium">{report.generatedBy}</strong>
            </span>
          </div>

          <div className="flex items-center gap-2 text-[11px] text-[#6F7A71]">
            <Lock size={13} className="text-[#005A37]" />
            <span>
              Cryptographic Ledger ID: <strong className="font-mono text-[#131E18]">#0x9C84...E2E4</strong>
            </span>
          </div>
        </div>

        {/* Main Report Control Toolbar */}
        <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
          {/* Selector & Status Pill */}
          <div className="flex flex-wrap items-center gap-2.5">
            <div className="relative">
              <button
                type="button"
                id="reportDropdownTrigger"
                onClick={() => setDropdownOpen(!dropdownOpen)}
                className="flex items-center justify-between gap-2 h-10 px-3.5 bg-[#EAF7ED] hover:bg-[#DFEBE1] text-[#131E18] rounded-lg text-xs font-semibold transition-colors min-w-[280px] sm:min-w-[340px] border border-[#DFEBE1]"
                aria-haspopup="true"
                aria-expanded={dropdownOpen}
              >
                <span className="flex items-center gap-2 truncate">
                  <FileText size={16} className="text-[#005A37] shrink-0" />
                  <span className="truncate">
                    {currentReportId} — {currentTarget.replace(/^https?:\/\//, '')}
                  </span>
                </span>
                <ChevronDown
                  size={16}
                  className={`text-[#6F7A71] transition-transform duration-200 ${
                    dropdownOpen ? 'rotate-180' : ''
                  }`}
                />
              </button>

              {/* Dropdown Menu */}
              {dropdownOpen && (
                <div
                  className="absolute left-0 mt-1.5 w-full bg-white rounded-xl shadow-lg border border-[#E5E7EB] py-1.5 z-50 animate-in fade-in zoom-in-95 duration-100"
                  role="menu"
                >
                  <div className="px-3 py-1 text-[10px] uppercase font-bold text-[#6F7A71] tracking-wider">
                    Available Reports
                  </div>
                  {reportsList.map((r) => (
                    <button
                      key={r.id}
                      type="button"
                      onClick={() => {
                        setDropdownOpen(false);
                        navigate(`/reports/${r.assessmentId || r.reportId}`);
                      }}
                      className={`w-full px-3 py-2 text-left text-xs flex items-center justify-between hover:bg-[#F0FDF2] transition-colors ${
                        (r.reportId === currentReportId || r.assessmentId === id)
                          ? 'bg-[#EAF7ED] text-[#005A37] font-bold'
                          : 'text-[#131E18]'
                      }`}
                      role="menuitem"
                    >
                      <div className="flex flex-col truncate">
                        <span className="font-mono">{r.reportId}</span>
                        <span className="text-[11px] text-[#6F7A71] truncate">{r.targetUrl}</span>
                      </div>
                      <span className="text-[11px] text-[#005A37] font-semibold ml-2 shrink-0">
                        {r.findingsCount} findings
                      </span>
                    </button>
                  ))}
                </div>
              )}
            </div>

            <span className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-[#EAF7ED] text-[#005A37] text-xs font-semibold border border-[#DFEBE1]">
              <CheckCircle2 size={14} className="text-[#005A37]" />
              Final Audit Report • Cryptographically Signed
            </span>
          </div>

          {/* Action Button Cluster */}
          <div className="flex flex-wrap items-center gap-2">
            {/* View Report Toggle */}
            <button
              type="button"
              onClick={() => setViewMode(viewMode === 'document' ? 'raw' : 'document')}
              className="inline-flex items-center gap-1.5 h-10 px-3.5 rounded-lg bg-white hover:bg-[#F8FAF8] border border-[#E5E7EB] text-[#131E18] text-xs font-semibold transition-colors shadow-sm"
              aria-label="Toggle report preview"
            >
              <Eye size={15} className="text-[#005A37]" />
              <span>{viewMode === 'document' ? 'View Document' : 'View Telemetry'}</span>
            </button>

            {/* Download PDF (A4) */}
            <button
              type="button"
              onClick={handleDownloadPdf}
              disabled={isExportingPdf}
              title="Download Executive Security Report (PDF)"
              className="inline-flex items-center gap-1.5 h-10 px-4 rounded-lg bg-[#005A37] hover:bg-[#26734D] active:scale-95 text-white text-xs font-semibold shadow-sm transition-all"
            >
              {isExportingPdf ? (
                <Loader2 size={15} className="animate-spin text-white" />
              ) : (
                <Download size={15} className="text-white" />
              )}
              <span>Download PDF (A4)</span>
            </button>

            {/* Export CSV (Protected against Formula Injection) */}
            <button
              type="button"
              onClick={handleExportCsv}
              disabled={isExportingCsv}
              className="inline-flex items-center gap-1.5 h-10 px-3.5 rounded-lg bg-white hover:bg-[#F8FAF8] border border-[#E5E7EB] text-[#131E18] text-xs font-semibold transition-colors shadow-sm"
            >
              {isExportingCsv ? (
                <Loader2 size={15} className="animate-spin text-[#6F7A71]" />
              ) : (
                <Table size={15} className="text-[#6F7A71]" />
              )}
              <span>Export CSV</span>
            </button>

            {/* Share Report (Disabled with Tooltip "Secure sharing not enabled") */}
            <div className="relative group">
              <button
                type="button"
                disabled={!isSharingSupported}
                aria-disabled={!isSharingSupported}
                aria-describedby="share-tooltip"
                className={`inline-flex items-center gap-1.5 h-10 px-3.5 rounded-lg text-xs font-semibold transition-colors ${
                  isSharingSupported
                    ? 'bg-white hover:bg-[#F8FAF8] border border-[#E5E7EB] text-[#131E18] cursor-pointer'
                    : 'bg-[#DFEBE1]/60 text-[#6F7A71] border border-[#DFEBE1] cursor-not-allowed opacity-75'
                }`}
              >
                <Lock size={15} />
                <span>Share Report</span>
              </button>

              {/* Tooltip: Secure sharing not enabled */}
              {!isSharingSupported && (
                <div
                  id="share-tooltip"
                  role="tooltip"
                  className="absolute bottom-full mb-1.5 left-1/2 -translate-x-1/2 hidden group-hover:flex items-center px-2.5 py-1 rounded bg-[#28332C] text-[#E7F4EA] text-[11px] whitespace-nowrap shadow-md z-50 pointer-events-none"
                >
                  Secure sharing not enabled
                </div>
              )}
            </div>
          </div>
        </div>
      </section>

      {/* ========================================================= */}
      {/* Workspace: Mini Navigation (Desktop) + Centered A4 Canvas */}
      {/* ========================================================= */}
      <div className="grid grid-cols-1 xl:grid-cols-[240px_1fr] items-start gap-6">
        {/* Mini Sticky Sidebar Navigation (Desktop only, No Print) */}
        <aside className="no-print hidden xl:flex flex-col gap-4 sticky top-20 bg-white p-4 rounded-xl shadow-sm border border-[#E5E7EB]">
          <div className="flex items-center justify-between pb-2 border-b border-[#F4F5F7]">
            <span className="text-[11px] uppercase tracking-wider text-[#6F7A71] font-bold">
              Report Sections
            </span>
            <span className="text-xs text-[#005A37] font-semibold">9 Topics</span>
          </div>

          <nav className="flex flex-col gap-1 text-xs" id="reportSectionsNav">
            <a
              href="#section-scope"
              className="flex items-center justify-between px-2.5 py-2 rounded-lg bg-[#EAF7ED] text-[#005A37] font-semibold transition-colors"
            >
              <span className="flex items-center gap-2 truncate">
                <span className="w-1.5 h-3.5 bg-[#005A37] rounded-full" />
                1. Scope &amp; Meta
              </span>
            </a>
            <a
              href="#section-summary"
              className="flex items-center justify-between px-2.5 py-2 rounded-lg text-[#3F4942] hover:bg-[#F0FDF2] hover:text-[#131E18] transition-colors"
            >
              <span className="truncate">2. Executive Summary</span>
              <span className="text-[10px] text-[#6F7A71]">p.1</span>
            </a>
            <a
              href="#section-posture"
              className="flex items-center justify-between px-2.5 py-2 rounded-lg text-[#3F4942] hover:bg-[#F0FDF2] hover:text-[#131E18] transition-colors"
            >
              <span className="truncate">3. Overall Posture Score</span>
              <span className="text-[10px] text-[#6F7A71]">p.1</span>
            </a>
            <a
              href="#section-severity-breakdown"
              className="flex items-center justify-between px-2.5 py-2 rounded-lg text-[#3F4942] hover:bg-[#F0FDF2] hover:text-[#131E18] transition-colors"
            >
              <span className="truncate">4. Findings by Severity</span>
              <span className="text-[10px] text-[#6F7A71]">p.2</span>
            </a>
            <a
              href="#section-top-issues"
              className="flex items-center justify-between px-2.5 py-2 rounded-lg text-[#3F4942] hover:bg-[#F0FDF2] hover:text-[#131E18] transition-colors"
            >
              <span className="truncate">5. Top 3 Vulnerabilities</span>
              <span className="text-[10px] text-[#6F7A71]">p.2</span>
            </a>
            <a
              href="#section-remediation"
              className="flex items-center justify-between px-2.5 py-2 rounded-lg text-[#3F4942] hover:bg-[#F0FDF2] hover:text-[#131E18] transition-colors"
            >
              <span className="truncate">6. Remediation Plan</span>
              <span className="text-[10px] text-[#6F7A71]">p.3</span>
            </a>
            <a
              href="#section-distribution"
              className="flex items-center justify-between px-2.5 py-2 rounded-lg text-[#3F4942] hover:bg-[#F0FDF2] hover:text-[#131E18] transition-colors"
            >
              <span className="truncate">7. Open vs. Resolved</span>
              <span className="text-[10px] text-[#6F7A71]">p.3</span>
            </a>
            <a
              href="#section-appendix"
              className="flex items-center justify-between px-2.5 py-2 rounded-lg text-[#3F4942] hover:bg-[#F0FDF2] hover:text-[#131E18] transition-colors"
            >
              <span className="truncate">8. Technical Appendix</span>
              <span className="text-[10px] text-[#6F7A71]">p.4</span>
            </a>
            <a
              href="#section-cryptoseal"
              className="flex items-center justify-between px-2.5 py-2 rounded-lg text-[#3F4942] hover:bg-[#F0FDF2] hover:text-[#131E18] transition-colors"
            >
              <span className="truncate">9. Cryptographic Sign-Off</span>
              <span className="text-[10px] text-[#6F7A71]">p.4</span>
            </a>
          </nav>

          {/* Document Metadata Strip */}
          <div className="mt-2 p-3 rounded-lg bg-[#EAF7ED] flex flex-col gap-1.5 text-xs">
            <div className="flex items-center justify-between text-[#6F7A71]">
              <span>Pagination</span>
              <span className="text-[#131E18] font-semibold">1 of 4 pages</span>
            </div>
            <div className="flex items-center justify-between text-[#6F7A71]">
              <span>Dimension</span>
              <span className="text-[#131E18] font-mono">ISO 216 (A4)</span>
            </div>
            <div className="flex items-center justify-between text-[#6F7A71]">
              <span>Engine</span>
              <span className="text-[#131E18] font-mono">ReconCore v2.4</span>
            </div>
            <div className="flex items-center justify-between text-[#6F7A71]">
              <span>Handling</span>
              <span className="inline-flex px-1.5 py-0.5 rounded bg-[#DFEBE1] text-[#131E18] font-mono font-bold text-[10px]">
                TLP:AMBER
              </span>
            </div>
          </div>
        </aside>

        {/* Centered Realistic A4 Canvas Workspace */}
        <div className="w-full flex justify-center bg-[#DFEBE1]/40 p-2 sm:p-8 rounded-2xl print-clean">
          <ReportDocument
            report={report}
            findings={findings}
            isMobileLayout={false}
          />
        </div>
      </div>
    </div>
  );
}
