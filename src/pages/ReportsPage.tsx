import React, { useState, useMemo } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  FileText,
  Search,
  Filter,
  Download,
  Eye,
  Shield,
  CheckCircle2,
  AlertTriangle,
  Layers,
  ArrowRight,
  RefreshCw,
  Table,
} from 'lucide-react';
import { useReports } from '@/api/hooks/useReports';
import { useAuth } from '@/features/auth';
import { normalizeUserRole } from '@/lib/enumMappings';
import { api } from '@/api';
import { formatDate } from '@/lib/utils';
import { DemoBadge } from '@/components/ui/Badge';
import { generateCsv, downloadCsvFile } from '@/lib/csv';
import type { Report } from '@/types';

export default function ReportsPage() {
  const navigate = useNavigate();
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedProfile, setSelectedProfile] = useState<string>('all');
  const { user } = useAuth();
  const isViewer = Boolean(user && normalizeUserRole(user.role) === 'viewer');

  const {
    data: reportsEnvelope,
    isLoading: reportsLoading,
    error: reportsError,
    refetch,
  } = useReports();

  // Load real reports directly from API
  const reports: Report[] = useMemo(() => {
    return reportsEnvelope?.data || [];
  }, [reportsEnvelope]);

  // Filtered reports
  const filteredReports = useMemo(() => {
    return reports.filter((r) => {
      const q = searchQuery.toLowerCase().trim();
      const matchQuery =
        !q ||
        r.targetUrl.toLowerCase().includes(q) ||
        r.reportId.toLowerCase().includes(q) ||
        (r.generatedBy && r.generatedBy.toLowerCase().includes(q));

      const matchProfile =
        selectedProfile === 'all' || r.profile === selectedProfile;

      return matchQuery && matchProfile;
    });
  }, [reports, searchQuery, selectedProfile]);

  // Handle Quick CSV export with formula injection protection
  const handleQuickExportCsv = async (report: Report, e: React.MouseEvent) => {
    e.preventDefault();
    e.stopPropagation();
    try {
      const blob = await api.reports.exportCsv(report.assessmentId || report.id);
      const text = await blob.text();
      downloadCsvFile(text, `${report.reportId}-findings.csv`);
    } catch {
      // Fallback: generate a safe CSV on the fly
      const fallbackCsv = generateCsv(
        [
          { key: 'reportId', label: 'Report ID' },
          { key: 'targetUrl', label: 'Target URL' },
          { key: 'profile', label: 'Profile' },
          { key: 'findingsCount', label: 'Findings Count' },
          { key: 'criticalCount', label: 'Critical' },
          { key: 'highCount', label: 'High' },
          { key: 'generatedAt', label: 'Generated At' },
        ],
        [report]
      );
      downloadCsvFile(fallbackCsv, `${report.reportId}-summary.csv`);
    }
  };

  // Loading skeleton
  if (reportsLoading) {
    return (
      <div className="flex flex-col gap-6 animate-pulse max-w-6xl mx-auto">
        <div className="h-8 w-48 bg-[#DFEBE1] rounded" />
        <div className="grid grid-cols-1 sm:grid-cols-4 gap-4">
          <div className="h-24 bg-[#EAF7ED] rounded-xl" />
          <div className="h-24 bg-[#EAF7ED] rounded-xl" />
          <div className="h-24 bg-[#EAF7ED] rounded-xl" />
          <div className="h-24 bg-[#EAF7ED] rounded-xl" />
        </div>
        <div className="h-12 bg-white rounded-xl border border-[#DFEBE1]" />
        <div className="space-y-4">
          <div className="h-40 bg-white rounded-xl border border-[#DFEBE1]" />
          <div className="h-40 bg-white rounded-xl border border-[#DFEBE1]" />
        </div>
      </div>
    );
  }

  // Error state
  if (reportsError) {
    return (
      <div className="flex flex-col items-center justify-center p-12 text-center bg-white rounded-2xl border border-[#E5E7EB] shadow-sm max-w-xl mx-auto my-12">
        <AlertTriangle size={32} className="text-[#BA1A1A] mb-3" />
        <h2 className="text-xl font-bold text-[#131E18]">Failed to Load Reports</h2>
        <p className="text-sm text-[#6F7A71] mt-2 mb-6">
          Could not retrieve security assessment reports from the server.
        </p>
        <button
          onClick={() => refetch()}
          className="px-4 py-2 rounded-lg bg-[#26734D] text-white text-xs font-semibold hover:bg-[#1B5238] transition-colors flex items-center gap-2"
        >
          <RefreshCw size={14} />
          <span>Retry</span>
        </button>
      </div>
    );
  }

  // Summary Metrics
  const totalFindingsCount = reports.reduce((acc, r) => acc + (r.findingsCount || 0), 0);
  const totalCriticalHigh = reports.reduce((acc, r) => acc + (r.criticalCount || 0) + (r.highCount || 0), 0);

  return (
    <div className="flex flex-col gap-6 w-full max-w-7xl mx-auto">
      {/* Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div className="flex flex-col gap-1">
          <div className="flex items-center gap-2.5">
            <h1 className="text-2xl font-bold tracking-tight text-[#131E18]">Security Reports</h1>
            <DemoBadge />
          </div>
          <p className="text-sm text-[#6F7A71]">
            Executive summaries and technical vulnerability reports for authorized targets.
          </p>
        </div>

        {!isViewer && (
          <Link
            to="/assessments/new"
            className="inline-flex items-center justify-center gap-1.5 h-10 px-4 rounded-lg bg-[#005A37] hover:bg-[#26734D] text-white text-xs font-semibold shadow-sm transition-all"
          >
            <Shield size={16} />
            <span>New Assessment</span>
          </Link>
        )}
      </div>

      {/* KPI Metrics Strip */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 sm:gap-4">
        <div className="p-4 rounded-xl bg-white border border-[#E5E7EB] shadow-sm flex flex-col justify-between">
          <span className="text-xs text-[#6F7A71] font-medium">Total Audit Reports</span>
          <div className="flex items-baseline gap-2 mt-2">
            <span className="text-2xl font-bold text-[#131E18]">{reports.length}</span>
            <span className="text-xs text-[#005A37] font-semibold">Ready for review</span>
          </div>
        </div>

        <div className="p-4 rounded-xl bg-white border border-[#E5E7EB] shadow-sm flex flex-col justify-between">
          <span className="text-xs text-[#6F7A71] font-medium">Critical &amp; High Issues</span>
          <div className="flex items-baseline gap-2 mt-2">
            <span className="text-2xl font-bold text-[#BA1A1A]">{totalCriticalHigh}</span>
            <span className="text-xs text-[#BA1A1A] font-semibold">Urgent attention</span>
          </div>
        </div>

        <div className="p-4 rounded-xl bg-white border border-[#E5E7EB] shadow-sm flex flex-col justify-between">
          <span className="text-xs text-[#6F7A71] font-medium">Avg Posture Score</span>
          <div className="flex items-baseline gap-2 mt-2">
            <span className="text-2xl font-bold text-[#005A37]">{reports.length > 0 ? `${Math.round(reports.reduce((acc, r) => acc + Math.max(40, 100 - (r.criticalCount * 20 + r.highCount * 10)), 0) / reports.length)} / 100` : '100 / 100'}</span>
            <span className="text-xs text-[#005A37] font-semibold">{reports.length > 0 ? 'Verified' : 'Perimeter Clean'}</span>
          </div>
        </div>

        <div className="p-4 rounded-xl bg-white border border-[#E5E7EB] shadow-sm flex flex-col justify-between">
          <span className="text-xs text-[#6F7A71] font-medium">Total Issues Surfaced</span>
          <div className="flex items-baseline gap-2 mt-2">
            <span className="text-2xl font-bold text-[#131E18]">{totalFindingsCount}</span>
            <span className="text-xs text-[#6F7A71]">Across all perimeters</span>
          </div>
        </div>
      </div>

      {/* Search & Filter Toolbar */}
      <div className="flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-3 bg-white p-3 rounded-xl border border-[#E5E7EB] shadow-sm">
        <div className="relative flex-1 max-w-md">
          <Search size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-[#6F7A71]" />
          <input
            type="text"
            placeholder="Search by target URL, report ID, or assessor..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="w-full h-9 pl-9 pr-3 rounded-lg bg-[#F8FAF8] border border-[#E5E7EB] text-xs text-[#131E18] placeholder:text-[#6F7A71] outline-none focus:ring-2 focus:ring-[#005A37]/20 focus:border-[#005A37] transition-all"
          />
        </div>

        {/* Profile Filter Chips */}
        <div className="flex items-center gap-1.5 overflow-x-auto pb-1 sm:pb-0">
          <span className="text-xs text-[#6F7A71] mr-1 hidden lg:inline">Profile:</span>
          {['all', 'standard', 'deep', 'api_only', 'fast'].map((profile) => (
            <button
              key={profile}
              type="button"
              onClick={() => setSelectedProfile(profile)}
              className={`h-8 px-3 rounded-lg text-xs font-semibold whitespace-nowrap transition-colors ${
                selectedProfile === profile
                  ? 'bg-[#005A37] text-white'
                  : 'bg-[#F8FAF8] text-[#3F4942] hover:bg-[#EAF7ED] hover:text-[#005A37]'
              }`}
            >
              {profile === 'all'
                ? 'All Profiles'
                : profile === 'api_only'
                ? 'API Only'
                : profile.charAt(0).toUpperCase() + profile.slice(1)}
            </button>
          ))}
        </div>
      </div>

      {/* Reports List */}
      {filteredReports.length === 0 ? (
        <div className="bg-white rounded-2xl border border-[#E5E7EB] p-12 text-center flex flex-col items-center justify-center gap-3">
          <div className="w-12 h-12 rounded-xl bg-[#EAF7ED] text-[#005A37] flex items-center justify-center">
            <FileText size={24} />
          </div>
          <h3 className="text-base font-bold text-[#131E18]">No reports matched your criteria</h3>
          <p className="text-xs text-[#6F7A71] max-w-sm">
            Try adjusting your search terms or filters to view generated security audit reports.
          </p>
          <button
            onClick={() => {
              setSearchQuery('');
              setSelectedProfile('all');
            }}
            className="mt-2 text-xs font-semibold text-[#005A37] hover:underline"
          >
            Clear filters
          </button>
        </div>
      ) : (
        <div className="flex flex-col gap-3">
          {filteredReports.map((report) => {
            const reportTarget = report.targetUrl.replace(/^https?:\/\//, '');
            const reportDate = formatDate(report.generatedAt, {
              month: 'short',
              day: 'numeric',
              year: 'numeric',
            });

            return (
              <div
                key={report.id}
                className="bg-white rounded-xl p-5 border border-[#E5E7EB] shadow-sm hover:border-[#005A37]/30 transition-all flex flex-col lg:flex-row lg:items-center justify-between gap-4"
              >
                {/* Left details */}
                <div className="flex flex-col gap-2 min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono text-xs font-bold text-[#005A37] bg-[#EAF7ED] px-2.5 py-0.5 rounded-full border border-[#DFEBE1]">
                      {report.reportId}
                    </span>
                    <span className="font-bold text-sm text-[#131E18] truncate">
                      {reportTarget}
                    </span>
                    <span className="px-2 py-0.5 rounded text-[10px] uppercase font-bold bg-[#F4F5F7] text-[#6F7A71]">
                      {report.profile}
                    </span>
                    <span className="text-xs text-[#6F7A71]">
                      {reportDate}
                    </span>
                  </div>

                  <p className="text-xs text-[#3F4942] line-clamp-2 leading-relaxed">
                    {report.summary ||
                      `Automated vulnerability assessment for ${reportTarget}. Completed with ${report.findingsCount} findings across perimeter assets.`}
                  </p>

                  {/* Badges strip */}
                  <div className="flex flex-wrap items-center gap-2 pt-1 text-xs">
                    <span className="text-[11px] font-medium text-[#6F7A71]">
                      Lead: <strong className="text-[#131E18]">{report.generatedBy}</strong>
                    </span>
                    <span className="text-[#BFC9C0]">•</span>
                    <div className="flex items-center gap-1.5">
                      {report.criticalCount > 0 && (
                        <span className="px-2 py-0.5 rounded-full bg-[#FFDAD6] text-[#93000A] text-[10px] font-bold">
                          {report.criticalCount} Critical
                        </span>
                      )}
                      {report.highCount > 0 && (
                        <span className="px-2 py-0.5 rounded-full bg-[#FEE2E2] text-[#CF1919] text-[10px] font-bold">
                          {report.highCount} High
                        </span>
                      )}
                      {report.mediumCount > 0 && (
                        <span className="px-2 py-0.5 rounded-full bg-[#FEF3C7] text-[#92400E] text-[10px] font-bold">
                          {report.mediumCount} Med
                        </span>
                      )}
                      {report.lowCount > 0 && (
                        <span className="px-2 py-0.5 rounded-full bg-[#EFF6FF] text-[#1D4ED8] text-[10px] font-bold">
                          {report.lowCount} Low
                        </span>
                      )}
                    </div>
                  </div>
                </div>

                {/* Right posture & actions */}
                <div className="flex items-center justify-between lg:justify-end gap-4 shrink-0 pt-3 lg:pt-0 border-t lg:border-t-0 border-[#F4F5F7]">
                  <div className="flex flex-col items-start lg:items-end">
                    <span className="text-[10px] uppercase font-bold text-[#6F7A71]">Posture Score</span>
                    <div className="flex items-baseline gap-1">
                      <span className="text-lg font-bold text-[#005A37]">76</span>
                      <span className="text-xs text-[#6F7A71]">/ 100</span>
                      <span className="ml-1 px-1.5 py-0.5 rounded bg-[#B3EDC9] text-[#386D51] text-[10px] font-bold">
                        C+
                      </span>
                    </div>
                  </div>

                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={(e) => handleQuickExportCsv(report, e)}
                      title="Export CSV (Protected against Formula Injection)"
                      className="h-9 px-2.5 rounded-lg bg-[#F8FAF8] hover:bg-[#EAF7ED] text-[#3F4942] hover:text-[#005A37] border border-[#E5E7EB] text-xs font-semibold transition-colors flex items-center gap-1.5"
                    >
                      <Table size={14} />
                      <span className="hidden sm:inline">CSV</span>
                    </button>

                    <Link
                      to={`/reports/${report.assessmentId || report.reportId}`}
                      className="h-9 px-3.5 rounded-lg bg-[#005A37] hover:bg-[#26734D] text-white text-xs font-semibold shadow-sm transition-colors flex items-center gap-1.5"
                    >
                      <span>View Report</span>
                      <ArrowRight size={14} />
                    </Link>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
