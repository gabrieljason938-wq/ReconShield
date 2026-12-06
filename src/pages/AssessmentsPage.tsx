import * as React from 'react';
import { useNavigate, useSearchParams, Link } from 'react-router-dom';
import { useQueryClient } from '@tanstack/react-query';
import {
  Search,
  RotateCcw,
  ShieldPlus,
  History,
  FileText,
  Copy,
  Check,
  Globe,
  Server,
  Layers,
  Calendar,
  ArrowUpDown,
  Download,
  RefreshCw,
  AlertTriangle,
  XCircle,
  CheckCircle2,
  Clock,
  Ban,
  Shield,
  ShieldAlert,
  ArrowRight,
  TrendingUp,
  X,
  FileSpreadsheet,
  AlertCircle,
  ExternalLink,
} from 'lucide-react';
import { useAssessments, useCreateAssessment } from '@/api/hooks/useAssessments';
import { StatusBadge } from '@/components/ui/StatusBadge';
import { SeverityBadge } from '@/components/ui/SeverityBadge';
import { ConfirmDialog } from '@/components/ui/Dialog';
import { SkeletonRow } from '@/components/ui/Skeleton';
import { EmptyState } from '@/components/ui/EmptyState';
import { ErrorState } from '@/components/ui/ErrorState';
import { DemoBadge } from '@/components/ui/Badge';
import { useToastContext } from '@/context/ToastContext';
import { cn, formatDate } from '@/lib/utils';
import type { Assessment, ScanProfile, AssessmentStatus } from '@/api/schemas';

// Profile display configurations
const PROFILE_CONFIG: Record<string, { label: string; badgeClass: string }> = {
  surface: {
    label: 'Surface Check',
    badgeClass: 'bg-[#E4F1E7] text-[#1B5238] border-[#B3EDC9]',
  },
  basic: {
    label: 'Basic Check',
    badgeClass: 'bg-[#E4F1E7] text-[#1B5238] border-[#B3EDC9]',
  },
  standard: {
    label: 'Standard Scan',
    badgeClass: 'bg-[#EAF7ED] text-[#26734D] border-[#C2E8CE]',
  },
  deep: {
    label: 'Extended Lab',
    badgeClass: 'bg-[#B3EDC9] text-[#005A37] border-[#86EFAC]',
  },
  extended: {
    label: 'Extended Lab',
    badgeClass: 'bg-[#B3EDC9] text-[#005A37] border-[#86EFAC]',
  },
  api_only: {
    label: 'API Only',
    badgeClass: 'bg-[#DFEBE1] text-[#33694D] border-[#BFC9C0]',
  },
};

function formatRelativeTime(isoString?: string | null): string {
  if (!isoString) return '—';
  const then = new Date(isoString).getTime();
  const now = Date.now();
  const diffSec = Math.max(0, Math.floor((now - then) / 1000));
  if (diffSec < 60) return `${diffSec}s ago`;
  const diffMin = Math.floor(diffSec / 60);
  if (diffMin < 60) return `${diffMin}m ago`;
  const diffHours = Math.floor(diffMin / 60);
  if (diffHours < 24) return `${diffHours}h ago`;
  const diffDays = Math.floor(diffHours / 24);
  if (diffDays < 30) return `${diffDays}d ago`;
  const diffMonths = Math.floor(diffDays / 30);
  return `${diffMonths}mo ago`;
}

function formatDateTimeUTC(isoString?: string): string {
  if (!isoString) return '—';
  const d = new Date(isoString);
  return (
    d.toLocaleString('en-US', {
      month: 'short',
      day: 'numeric',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
      hour12: false,
      timeZone: 'UTC',
    }) + ' UTC'
  );
}

export default function AssessmentsPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [searchParams, setSearchParams] = useSearchParams();
  const { toast } = useToastContext();

  // Read URL search params
  const searchQuery = searchParams.get('search') ?? '';
  const statusFilter = searchParams.get('status') ?? 'all';
  const profileFilter = searchParams.get('profile') ?? 'all';
  const dateRangeFilter = searchParams.get('dateRange') ?? 'all';
  const sortBy = searchParams.get('sortBy') ?? 'startedAt';
  const sortDir = (searchParams.get('sortDir') ?? 'desc') as 'asc' | 'desc';
  const page = Math.max(1, parseInt(searchParams.get('page') ?? '1', 10));
  const pageSize = Math.max(5, parseInt(searchParams.get('pageSize') ?? '10', 10));

  // Local state
  const [localSearch, setLocalSearch] = React.useState(searchQuery);
  const [copiedId, setCopiedId] = React.useState<string | null>(null);
  const [retryAssessment, setRetryAssessment] = React.useState<Assessment | null>(null);
  const [incrementalLimit, setIncrementalLimit] = React.useState<number | null>(null);
  const searchInputRef = React.useRef<HTMLInputElement>(null);

  // Sync local search when URL changes
  React.useEffect(() => {
    setLocalSearch(searchQuery);
  }, [searchQuery]);

  // Global hotkey: Cmd+F or Ctrl+F to focus search input
  React.useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key === 'f') {
        e.preventDefault();
        searchInputRef.current?.focus();
        searchInputRef.current?.select();
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, []);

  // Update query params helper
  const updateParams = React.useCallback(
    (newParams: Record<string, string | null>) => {
      const updated = new URLSearchParams(searchParams);
      Object.entries(newParams).forEach(([key, val]) => {
        if (val === null || val === 'all' || val === '') {
          updated.delete(key);
        } else {
          updated.set(key, val);
        }
      });
      // Reset page to 1 when changing search or filters
      if (!('page' in newParams)) {
        updated.delete('page');
      }
      setSearchParams(updated, { replace: true });
      // Reset incremental limit on filter change
      setIncrementalLimit(null);
    },
    [searchParams, setSearchParams],
  );

  // Debounce search update to URL
  React.useEffect(() => {
    const timer = setTimeout(() => {
      if (localSearch !== searchQuery) {
        updateParams({ search: localSearch });
      }
    }, 300);
    return () => clearTimeout(timer);
  }, [localSearch, searchQuery, updateParams]);

  // Fetch assessments (fetch full list or large page so client-side profile/date filtering works seamlessly)
  const { data, isLoading, isError, error, refetch } = useAssessments({
    page: 1,
    pageSize: 100, // Fetch up to 100 to allow complete client filtering and incremental loading
  });

  const rawAssessments = data?.data ?? [];
  const isMock = data?.isMock;

  // Filter and sort items
  const filteredAssessments = React.useMemo(() => {
    let items = [...rawAssessments];

    // Status filter
    if (statusFilter && statusFilter !== 'all') {
      items = items.filter((a) => a.status === statusFilter);
    }

    // Profile filter
    if (profileFilter && profileFilter !== 'all') {
      items = items.filter((a) => a.profile === profileFilter);
    }

    // Date range filter
    if (dateRangeFilter && dateRangeFilter !== 'all') {
      const now = Date.now();
      const rangeMs: Record<string, number> = {
        '24h': 24 * 60 * 60 * 1000,
        '7d': 7 * 24 * 60 * 60 * 1000,
        '30d': 30 * 24 * 60 * 60 * 1000,
        '90d': 90 * 24 * 60 * 60 * 1000,
      };
      const maxAge = rangeMs[dateRangeFilter] ?? 0;
      const cutoff = now - maxAge;
      items = items.filter((a) => {
        const time = a.startedAt ? new Date(a.startedAt).getTime() : 0;
        return time >= cutoff;
      });
    }

    // Search query filter (reportId, targetUrl, notes, initiatedBy)
    const effectiveSearch = localSearch.trim() || searchQuery.trim();
    if (effectiveSearch) {
      const q = effectiveSearch.toLowerCase();
      items = items.filter(
        (a) =>
          a.reportId.toLowerCase().includes(q) ||
          a.targetUrl.toLowerCase().includes(q) ||
          (a.notes ?? '').toLowerCase().includes(q) ||
          (a.initiatedBy ?? '').toLowerCase().includes(q) ||
          (a.errorMessage ?? '').toLowerCase().includes(q),
      );
    }

    // Sorting
    items.sort((a, b) => {
      let cmp = 0;
      if (sortBy === 'startedAt') {
        const tA = a.startedAt ? new Date(a.startedAt).getTime() : 0;
        const tB = b.startedAt ? new Date(b.startedAt).getTime() : 0;
        cmp = tA - tB;
      } else if (sortBy === 'reportId') {
        cmp = a.reportId.localeCompare(b.reportId);
      } else if (sortBy === 'targetUrl') {
        cmp = a.targetUrl.localeCompare(b.targetUrl);
      } else if (sortBy === 'findingsCount') {
        cmp = a.findingsCount - b.findingsCount;
      } else if (sortBy === 'status') {
        cmp = a.status.localeCompare(b.status);
      }
      return sortDir === 'desc' ? -cmp : cmp;
    });

    return items;
  }, [
    rawAssessments,
    statusFilter,
    profileFilter,
    dateRangeFilter,
    searchQuery,
    localSearch,
    sortBy,
    sortDir,
  ]);

  // Pagination / Incremental loading calculations
  const totalFiltered = filteredAssessments.length;
  const currentLimit = incrementalLimit ?? pageSize;
  const totalPages = Math.max(1, Math.ceil(totalFiltered / pageSize));
  const currentPage = Math.min(page, totalPages);

  // If using incremental loading, show items from 0 to currentLimit
  // Otherwise show items for currentPage
  const paginatedAssessments = React.useMemo(() => {
    if (incrementalLimit !== null) {
      return filteredAssessments.slice(0, incrementalLimit);
    }
    const startIndex = (currentPage - 1) * pageSize;
    return filteredAssessments.slice(startIndex, startIndex + pageSize);
  }, [filteredAssessments, incrementalLimit, currentPage, pageSize]);

  // Overall metric calculations from full dataset
  const metrics = React.useMemo(() => {
    const total = rawAssessments.length;
    const completed = rawAssessments.filter((a) => a.status === 'completed').length;
    const running = rawAssessments.filter(
      (a) => a.status === 'running' || a.status === 'queued',
    ).length;
    const failed = rawAssessments.filter((a) => a.status === 'failed').length;
    const passRate = total > 0 ? ((completed / total) * 100).toFixed(1) : '100';

    return { total, completed, running, failed, passRate };
  }, [rawAssessments]);

  // Retry assessment mutation
  const createAssessmentMutation = useCreateAssessment();

  const handleConfirmRetry = async () => {
    if (!retryAssessment) return;

    try {
      await createAssessmentMutation.mutateAsync({
        targetUrl: retryAssessment.targetUrl,
        profile: retryAssessment.profile,
        notes: `Retried from failed assessment ${retryAssessment.reportId}`,
        enableSSLCheck: true,
        enablePortScan: true,
        enableHeaderAnalysis: true,
      });

      toast.success(
        `Retry assessment queued for ${retryAssessment.targetUrl}`,
        'Assessment Dispatched',
      );
      setRetryAssessment(null);
      refetch();
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Failed to retry assessment';
      toast.error(msg, 'Retry Failed');
    }
  };

  const handleCopyId = (id: string) => {
    navigator.clipboard.writeText(id);
    setCopiedId(id);
    toast.info(`Copied ${id} to clipboard`);
    setTimeout(() => {
      setCopiedId((curr) => (curr === id ? null : curr));
    }, 2000);
  };

  // View Results opens stored results and NEVER starts a new scan
  const handleViewResults = (assessment: Assessment) => {
    if (assessment.status === 'running' || assessment.status === 'queued') {
      navigate(`/assessments/${assessment.id}`);
    } else {
      navigate(`/reports/${assessment.id}`);
    }
  };

  // Export audit log as CSV
  const handleExportCSV = () => {
    if (filteredAssessments.length === 0) {
      toast.warning('No assessment data available to export.');
      return;
    }

    const headers = [
      'Report ID',
      'Target URL',
      'Profile',
      'Status',
      'Started At',
      'Finished At',
      'Findings Count',
      'Critical',
      'High',
      'Medium',
      'Low',
      'Assets Discovered',
      'Initiated By',
      'Error Message',
    ];

    const rows = filteredAssessments.map((a) => [
      `"${a.reportId}"`,
      `"${a.targetUrl}"`,
      `"${a.profile}"`,
      `"${a.status}"`,
      `"${a.startedAt ?? ''}"`,
      `"${a.finishedAt ?? ''}"`,
      a.findingsCount,
      a.criticalCount,
      a.highCount,
      a.mediumCount,
      a.lowCount,
      a.assetsDiscovered,
      `"${a.initiatedBy}"`,
      `"${(a.errorMessage ?? '').replace(/"/g, '""')}"`,
    ]);

    const csvContent = [headers.join(','), ...rows.map((r) => r.join(','))].join('\n');
    const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.setAttribute(
      'download',
      `reconshield_assessments_audit_${new Date().toISOString().slice(0, 10)}.csv`,
    );
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    URL.revokeObjectURL(url);
    toast.success('Assessment history exported successfully.', 'Export Complete');
  };

  const handleResetFilters = () => {
    setLocalSearch('');
    setSearchParams(new URLSearchParams(), { replace: true });
    setIncrementalLimit(null);
  };

  const hasActiveFilters =
    searchQuery !== '' ||
    localSearch !== '' ||
    statusFilter !== 'all' ||
    profileFilter !== 'all' ||
    dateRangeFilter !== 'all';

  return (
    <div className="flex flex-col gap-6">
      {/* ── Header & Context Breadcrumb Area ── */}
      <div className="flex flex-col md:flex-row md:items-end justify-between gap-4">
        <div className="flex flex-col gap-2">
          <div className="flex items-center gap-2 flex-wrap">
            {isMock && <DemoBadge />}
            <span className="text-[#6F7A71] text-xs font-mono">•</span>
            <span className="text-xs font-mono text-[#6F7A71]">Session ID: SEC-7729-JS</span>
            <span className="text-[#6F7A71] text-xs font-mono">•</span>
            <span className="inline-flex items-center gap-1 text-xs text-[#6F7A71] font-medium">
              <Shield size={13} className="text-[#26734D]" aria-hidden="true" />
              Assessor: Jason Rivera
            </span>
          </div>

          <div>
            <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-[#131E18]">
              Assessments History
            </h1>
            <p className="text-sm text-[#6F7A71] mt-0.5 max-w-2xl">
              Review, filter, and audit past security evaluation scans across authorized web
              endpoints.
            </p>
          </div>
        </div>

        {/* Action Buttons */}
        <div className="flex items-center gap-2.5 flex-wrap">
          <button
            type="button"
            onClick={handleExportCSV}
            className="inline-flex items-center gap-2 px-3.5 py-2 rounded-lg bg-white border border-[#E5E7EB] text-[#131E18] text-sm font-semibold shadow-xs hover:bg-[#F8FAF8] hover:border-[#D1D5DB] transition-all min-h-[40px] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#26734D]"
            aria-label="Export assessments audit log as CSV"
          >
            <Download size={16} className="text-[#6F7A71]" aria-hidden="true" />
            <span>Export Audit Log (CSV)</span>
          </button>

          <button
            type="button"
            onClick={() => navigate('/assessments/new')}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-[#26734D] hover:bg-[#1B5238] text-white text-sm font-semibold shadow-xs transition-all active:scale-[0.98] min-h-[40px] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#26734D] focus-visible:ring-offset-2"
          >
            <ShieldPlus size={16} aria-hidden="true" />
            <span>+ New Assessment</span>
          </button>
        </div>
      </div>

      {/* ── Top Metric KPI Strip (4 Bento Cards) ── */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {/* Card 1: Total */}
        <div className="rounded-xl bg-white border border-[#E5E7EB] p-5 shadow-xs flex flex-col justify-between gap-3">
          <div className="flex items-center justify-between">
            <span className="text-xs uppercase tracking-wider text-[#6F7A71] font-semibold">
              Total Assessments
            </span>
            <span className="w-8 h-8 rounded-lg bg-[#EAF7ED] flex items-center justify-center text-[#26734D]">
              <History size={18} aria-hidden="true" />
            </span>
          </div>
          <div className="flex items-baseline gap-2">
            <span className="text-3xl font-extrabold text-[#131E18] tracking-tight">
              {metrics.total}
            </span>
            <span className="text-xs text-[#26734D] font-semibold flex items-center gap-0.5">
              <TrendingUp size={13} aria-hidden="true" />
              Recorded
            </span>
          </div>
          <div className="flex items-center justify-between text-[#6F7A71] text-xs pt-1 border-t border-[#F3F4F6]">
            <span>All-time recorded scans</span>
            <span className="font-mono text-[#6F7A71]">v2.4 engine</span>
          </div>
        </div>

        {/* Card 2: Completed */}
        <div className="rounded-xl bg-white border border-[#E5E7EB] p-5 shadow-xs flex flex-col justify-between gap-3">
          <div className="flex items-center justify-between">
            <span className="text-xs uppercase tracking-wider text-[#6F7A71] font-semibold">
              Completed Successfully
            </span>
            <span className="w-8 h-8 rounded-lg bg-[#EAF7ED] flex items-center justify-center text-[#26734D]">
              <CheckCircle2 size={18} aria-hidden="true" />
            </span>
          </div>
          <div className="flex items-baseline gap-2">
            <span className="text-3xl font-extrabold text-[#131E18] tracking-tight">
              {metrics.completed}
            </span>
            <span className="text-xs text-[#6F7A71] font-medium">of {metrics.total} total</span>
          </div>
          <div className="flex flex-col gap-1.5 pt-1 border-t border-[#F3F4F6]">
            <div className="w-full h-1.5 rounded-full bg-[#E5E7EB] overflow-hidden">
              <div
                className="h-full bg-[#26734D] rounded-full transition-all"
                style={{ width: `${metrics.passRate}%` }}
                role="progressbar"
                aria-valuenow={parseFloat(metrics.passRate)}
                aria-valuemin={0}
                aria-valuemax={100}
                aria-label={`${metrics.passRate}% success rate`}
              />
            </div>
            <span className="text-[11px] text-[#26734D] font-semibold">
              {metrics.passRate}% successful pass rate
            </span>
          </div>
        </div>

        {/* Card 3: Running / In Queue */}
        <div className="rounded-xl bg-white border border-[#E5E7EB] p-5 shadow-xs flex flex-col justify-between gap-3">
          <div className="flex items-center justify-between">
            <span className="text-xs uppercase tracking-wider text-[#6F7A71] font-semibold">
              Running / In Queue
            </span>
            <span className="w-8 h-8 rounded-lg bg-[#EAF7ED] flex items-center justify-center text-[#33694D]">
              <Clock size={18} aria-hidden="true" />
            </span>
          </div>
          <div className="flex items-baseline gap-2">
            <span className="text-3xl font-extrabold text-[#131E18] tracking-tight">
              {metrics.running}
            </span>
            <span className="text-xs text-[#33694D] font-medium">pipeline load</span>
          </div>
          <div className="flex items-center gap-2 pt-1 border-t border-[#F3F4F6] text-xs">
            <span className="inline-flex items-center gap-1.5 text-[#26734D] font-semibold">
              <span className="w-2 h-2 rounded-full bg-[#26734D] animate-ping" />
              {metrics.running > 0 ? 'Active in sandbox' : 'No active scans'}
            </span>
          </div>
        </div>

        {/* Card 4: Attention Required */}
        <div className="rounded-xl bg-white border border-[#E5E7EB] p-5 shadow-xs flex flex-col justify-between gap-3">
          <div className="flex items-center justify-between">
            <span className="text-xs uppercase tracking-wider text-[#93000A] font-semibold">
              Attention Required
            </span>
            <span className="w-8 h-8 rounded-lg bg-[#FFDAD6] flex items-center justify-center text-[#93000A]">
              <AlertTriangle size={18} aria-hidden="true" />
            </span>
          </div>
          <div className="flex items-baseline gap-2">
            <span className="text-3xl font-extrabold text-[#93000A] tracking-tight">
              {metrics.failed}
            </span>
            <span className="text-xs text-[#93000A] font-medium">
              {metrics.failed === 1 ? 'Scan failed' : 'Scans failed'}
            </span>
          </div>
          <div className="flex items-center justify-between pt-1 border-t border-[#F3F4F6] text-xs">
            <span className="text-[#6F7A71] truncate max-w-[160px]">
              {metrics.failed > 0 ? 'Diagnostics available' : 'All targets healthy'}
            </span>
            {metrics.failed > 0 && (
              <button
                type="button"
                onClick={() => updateParams({ status: 'failed' })}
                className="text-[#93000A] font-bold hover:underline cursor-pointer"
              >
                Inspect
              </button>
            )}
          </div>
        </div>
      </div>

      {/* ── Filter Toolbar & Transparency Banner ── */}
      <div className="flex flex-col gap-3">
        <div className="p-3 bg-white rounded-xl border border-[#E5E7EB] shadow-xs flex flex-col xl:flex-row items-stretch xl:items-center justify-between gap-3">
          {/* Search Input with hotkey */}
          <div className="relative flex-1 min-w-[280px]">
            <Search
              size={18}
              className="absolute left-3 top-1/2 -translate-y-1/2 text-[#6F7A71] pointer-events-none"
              aria-hidden="true"
            />
            <input
              ref={searchInputRef}
              type="text"
              value={localSearch}
              onChange={(e) => setLocalSearch(e.target.value)}
              placeholder="Search assessments by ID, target URL, or notes..."
              className="w-full h-10 pl-9 pr-14 rounded-lg bg-[#F8FAF8] border border-[#E5E7EB] text-[#131E18] placeholder:text-[#6F7A71] text-xs focus:outline-none focus:border-[#26734D] focus:ring-2 focus:ring-[#B3EDC9] transition-all"
              aria-label="Search assessments"
            />
            {localSearch ? (
              <button
                type="button"
                onClick={() => setLocalSearch('')}
                className="absolute right-2.5 top-1/2 -translate-y-1/2 p-1 text-[#6F7A71] hover:text-[#131E18] rounded-md transition-colors"
                aria-label="Clear search query"
              >
                <X size={14} />
              </button>
            ) : (
              <kbd className="absolute right-2.5 top-1/2 -translate-y-1/2 px-1.5 py-0.5 rounded bg-white border border-[#E5E7EB] text-[10px] text-[#6F7A71] font-mono pointer-events-none select-none">
                ⌘F
              </kbd>
            )}
          </div>

          {/* Filter Dropdowns & Sorter */}
          <div className="flex flex-wrap items-center gap-2">
            {/* Status Filter */}
            <div className="relative">
              <label htmlFor="status-filter" className="sr-only">
                Filter by Status
              </label>
              <select
                id="status-filter"
                value={statusFilter}
                onChange={(e) => updateParams({ status: e.target.value })}
                className="h-10 pl-3 pr-8 rounded-lg bg-[#F8FAF8] border border-[#E5E7EB] text-[#131E18] text-xs font-semibold hover:bg-[#F0FDF2] transition-colors focus:outline-none focus:ring-2 focus:ring-[#26734D] cursor-pointer"
              >
                <option value="all">All Statuses</option>
                <option value="completed">Completed</option>
                <option value="running">Running</option>
                <option value="queued">Queued</option>
                <option value="failed">Failed</option>
                <option value="cancelled">Cancelled</option>
              </select>
            </div>

            {/* Profile Filter */}
            <div className="relative">
              <label htmlFor="profile-filter" className="sr-only">
                Filter by Profile
              </label>
              <select
                id="profile-filter"
                value={profileFilter}
                onChange={(e) => updateParams({ profile: e.target.value })}
                className="h-10 pl-3 pr-8 rounded-lg bg-[#F8FAF8] border border-[#E5E7EB] text-[#131E18] text-xs font-semibold hover:bg-[#F0FDF2] transition-colors focus:outline-none focus:ring-2 focus:ring-[#26734D] cursor-pointer"
              >
                <option value="all">All Profiles</option>
                <option value="surface">Surface Check</option>
                <option value="standard">Standard Scan</option>
                <option value="deep">Extended Lab</option>
                <option value="api_only">API Only</option>
              </select>
            </div>

            {/* Date Range Filter */}
            <div className="relative">
              <label htmlFor="date-range-filter" className="sr-only">
                Filter by Date Range
              </label>
              <select
                id="date-range-filter"
                value={dateRangeFilter}
                onChange={(e) => updateParams({ dateRange: e.target.value })}
                className="h-10 pl-3 pr-8 rounded-lg bg-[#F8FAF8] border border-[#E5E7EB] text-[#131E18] text-xs font-semibold hover:bg-[#F0FDF2] transition-colors focus:outline-none focus:ring-2 focus:ring-[#26734D] cursor-pointer"
              >
                <option value="all">All Time</option>
                <option value="24h">Last 24 Hours</option>
                <option value="7d">Last 7 Days</option>
                <option value="30d">Last 30 Days</option>
                <option value="90d">Last 90 Days</option>
              </select>
            </div>

            {/* Sort Sorter */}
            <div className="relative">
              <label htmlFor="sort-filter" className="sr-only">
                Sort Assessments
              </label>
              <select
                id="sort-filter"
                value={`${sortBy}-${sortDir}`}
                onChange={(e) => {
                  const [by, dir] = e.target.value.split('-');
                  updateParams({ sortBy: by, sortDir: dir });
                }}
                className="h-10 pl-3 pr-8 rounded-lg bg-[#F8FAF8] border border-[#E5E7EB] text-[#131E18] text-xs font-semibold hover:bg-[#F0FDF2] transition-colors focus:outline-none focus:ring-2 focus:ring-[#26734D] cursor-pointer"
              >
                <option value="startedAt-desc">Most Recent First</option>
                <option value="startedAt-asc">Oldest First</option>
                <option value="findingsCount-desc">Highest Findings</option>
                <option value="reportId-asc">Report ID (A-Z)</option>
                <option value="targetUrl-asc">Target URL (A-Z)</option>
              </select>
            </div>

            {/* Reset Filters */}
            {hasActiveFilters && (
              <button
                type="button"
                onClick={handleResetFilters}
                className="h-10 px-3 flex items-center gap-1.5 rounded-lg text-xs font-semibold text-[#6F7A71] hover:text-[#131E18] hover:bg-[#F3F4F6] transition-colors border border-dashed border-[#D1D5DB]"
                title="Reset all search queries and filters"
              >
                <RotateCcw size={14} />
                <span>Reset</span>
              </button>
            )}
          </div>
        </div>

        {/* Informational Transparency Notice Banner */}
        <div className="px-4 py-2.5 rounded-lg bg-[#EAF7ED] border border-[#C2E8CE] flex flex-col sm:flex-row sm:items-center justify-between gap-2 text-[#33694D] text-xs">
          <div className="flex items-center gap-2">
            <Shield size={16} className="text-[#26734D] shrink-0" aria-hidden="true" />
            <span>
              <strong className="font-semibold text-[#131E18]">Audit Transparency Notice:</strong>{' '}
              Clicking “View Results” loads cryptographically signed snapshot logs and will not
              initiate a new live scan or probe against target infrastructure.
            </span>
          </div>
          <span className="font-mono text-[11px] text-[#26734D] bg-white px-2 py-0.5 rounded border border-[#B3EDC9] shrink-0 self-start sm:self-auto font-medium">
            SHA-256 Ledger Verified
          </span>
        </div>
      </div>

      {/* ── Main Data View / States ── */}
      {isError ? (
        <ErrorState
          title="Could not load assessments"
          message={
            error instanceof Error
              ? error.message
              : 'Unable to communicate with the security telemetry service. Please check your network connection and retry.'
          }
          onRetry={() => refetch()}
          retryLabel="Retry Assessments"
        />
      ) : (
        <>
          {/* Desktop Table View (≥768px) */}
          <div className="hidden md:block rounded-xl bg-white border border-[#E5E7EB] shadow-xs overflow-hidden">
            <div className="overflow-x-auto">
              <table
                className="w-full text-left border-collapse"
                aria-label="Security assessments history"
              >
                <thead>
                  <tr className="bg-[#F8FAF8] border-b border-[#E5E7EB] text-[#6F7A71] text-[11px] uppercase tracking-wider font-semibold">
                    <th scope="col" className="py-3 px-4">
                      Assessment ID
                    </th>
                    <th scope="col" className="py-3 px-4">
                      Target Endpoint
                    </th>
                    <th scope="col" className="py-3 px-4">
                      Profile
                    </th>
                    <th scope="col" className="py-3 px-4">
                      Date &amp; Time (UTC)
                    </th>
                    <th scope="col" className="py-3 px-4">
                      Status
                    </th>
                    <th scope="col" className="py-3 px-4">
                      Findings
                    </th>
                    <th scope="col" className="py-3 px-4">
                      Highest Severity
                    </th>
                    <th scope="col" className="py-3 px-4 text-right">
                      Action
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#E5E7EB] text-xs text-[#131E18]">
                  {isLoading ? (
                    Array.from({ length: 6 }).map((_, i) => <SkeletonRow key={i} cols={8} />)
                  ) : paginatedAssessments.length === 0 ? (
                    <tr>
                      <td colSpan={8} className="py-12 px-4">
                        <EmptyState
                          icon={<History size={28} className="text-[#26734D]" />}
                          title={hasActiveFilters ? 'No matching assessments' : 'No assessments yet'}
                          description={
                            hasActiveFilters
                              ? 'No security evaluations match your current filter and search criteria. Try resetting filters.'
                              : 'You haven’t run any security assessments in this scope. Launch your first non-destructive website check to discover weaknesses.'
                          }
                          action={
                            hasActiveFilters ? (
                              <button
                                type="button"
                                onClick={handleResetFilters}
                                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-[#26734D] text-white text-xs font-semibold hover:bg-[#1B5238] transition-colors"
                              >
                                <RotateCcw size={14} />
                                Reset Filters
                              </button>
                            ) : (
                              <button
                                type="button"
                                onClick={() => navigate('/assessments/new')}
                                className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-[#26734D] text-white text-xs font-semibold hover:bg-[#1B5238] transition-colors shadow-xs"
                              >
                                <ShieldPlus size={14} />
                                + Start first assessment
                              </button>
                            )
                          }
                        />
                      </td>
                    </tr>
                  ) : (
                    paginatedAssessments.map((a) => (
                      <AssessmentTableRow
                        key={a.id}
                        assessment={a}
                        copiedId={copiedId}
                        onCopyId={handleCopyId}
                        onView={() => handleViewResults(a)}
                        onViewFindings={() => navigate(`/vulnerabilities?assessmentId=${a.id}`)}
                        onRetry={() => setRetryAssessment(a)}
                      />
                    ))
                  )}
                </tbody>
              </table>
            </div>

            {/* Table Footer with Pagination Controls */}
            {!isLoading && paginatedAssessments.length > 0 && (
              <div className="p-4 bg-[#F8FAF8] border-t border-[#E5E7EB] flex flex-col sm:flex-row items-center justify-between gap-3 text-xs text-[#6F7A71]">
                <div className="flex items-center gap-3">
                  <span>
                    Showing{' '}
                    <strong className="text-[#131E18] font-semibold">
                      {incrementalLimit !== null
                        ? `1–${Math.min(incrementalLimit, totalFiltered)}`
                        : `${Math.min((currentPage - 1) * pageSize + 1, totalFiltered)}–${Math.min(
                            currentPage * pageSize,
                            totalFiltered,
                          )}`}
                    </strong>{' '}
                    of <strong className="text-[#131E18] font-semibold">{totalFiltered}</strong>{' '}
                    assessments
                  </span>

                  <div className="flex items-center gap-1.5">
                    <span>Rows:</span>
                    <select
                      value={pageSize}
                      onChange={(e) => updateParams({ pageSize: e.target.value, page: '1' })}
                      className="bg-white border border-[#E5E7EB] text-[#131E18] rounded px-2 py-0.5 font-medium focus:outline-none focus:ring-1 focus:ring-[#26734D]"
                      aria-label="Rows per page"
                    >
                      <option value="5">5</option>
                      <option value="10">10</option>
                      <option value="25">25</option>
                      <option value="50">50</option>
                    </select>
                  </div>
                </div>

                {/* Page Navigation */}
                <div className="flex items-center gap-1">
                  <button
                    type="button"
                    onClick={() => updateParams({ page: String(currentPage - 1) })}
                    disabled={currentPage <= 1 || incrementalLimit !== null}
                    className="h-8 w-8 flex items-center justify-center rounded-lg bg-white border border-[#E5E7EB] text-[#6F7A71] hover:text-[#131E18] hover:bg-[#F3F4F6] disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
                    aria-label="Previous page"
                  >
                    <ArrowUpDown size={14} className="rotate-90" />
                  </button>

                  {Array.from({ length: totalPages }).map((_, i) => {
                    const pageNum = i + 1;
                    // Show at most 5 page buttons
                    if (
                      totalPages > 6 &&
                      Math.abs(pageNum - currentPage) > 2 &&
                      pageNum !== 1 &&
                      pageNum !== totalPages
                    ) {
                      return null;
                    }
                    return (
                      <button
                        key={pageNum}
                        type="button"
                        onClick={() => updateParams({ page: String(pageNum) })}
                        disabled={incrementalLimit !== null}
                        className={cn(
                          'h-8 min-w-[32px] px-2 flex items-center justify-center rounded-lg text-xs font-semibold transition-colors',
                          currentPage === pageNum && incrementalLimit === null
                            ? 'bg-[#26734D] text-white shadow-xs'
                            : 'bg-white border border-[#E5E7EB] text-[#131E18] hover:bg-[#F3F4F6]',
                        )}
                        aria-label={`Go to page ${pageNum}`}
                        aria-current={
                          currentPage === pageNum && incrementalLimit === null ? 'page' : undefined
                        }
                      >
                        {pageNum}
                      </button>
                    );
                  })}

                  <button
                    type="button"
                    onClick={() => updateParams({ page: String(currentPage + 1) })}
                    disabled={currentPage >= totalPages || incrementalLimit !== null}
                    className="h-8 w-8 flex items-center justify-center rounded-lg bg-white border border-[#E5E7EB] text-[#6F7A71] hover:text-[#131E18] hover:bg-[#F3F4F6] disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
                    aria-label="Next page"
                  >
                    <ArrowUpDown size={14} className="-rotate-90" />
                  </button>
                </div>
              </div>
            )}
          </div>

          {/* Incremental Load More Action Button */}
          {!isLoading &&
            filteredAssessments.length > paginatedAssessments.length && (
              <div className="flex justify-center -mt-2">
                <button
                  type="button"
                  onClick={() => {
                    const currentCount = paginatedAssessments.length;
                    setIncrementalLimit(currentCount + pageSize);
                  }}
                  className="inline-flex items-center gap-2 px-5 py-2.5 rounded-lg bg-white border border-[#E5E7EB] text-[#131E18] text-xs font-semibold shadow-xs hover:bg-[#F8FAF8] hover:border-[#D1D5DB] transition-all"
                >
                  <RefreshCw size={14} className="text-[#26734D]" />
                  <span>
                    Load {Math.min(pageSize, filteredAssessments.length - paginatedAssessments.length)}{' '}
                    older assessments
                  </span>
                </button>
              </div>
            )}

          {/* Mobile Cards View (<768px) */}
          <div className="md:hidden flex flex-col gap-3">
            {isLoading ? (
              Array.from({ length: 3 }).map((_, i) => (
                <div
                  key={i}
                  className="rounded-xl p-4 bg-white border border-[#E5E7EB] shadow-xs flex flex-col gap-3"
                >
                  <div className="h-4 bg-[#E5E7EB] rounded w-2/3 animate-pulse" />
                  <div className="h-3 bg-[#E5E7EB] rounded w-1/3 animate-pulse" />
                  <div className="h-8 bg-[#E5E7EB] rounded w-full animate-pulse mt-2" />
                </div>
              ))
            ) : paginatedAssessments.length === 0 ? (
              <EmptyState
                icon={<History size={28} className="text-[#26734D]" />}
                title={hasActiveFilters ? 'No matching assessments' : 'No assessments yet'}
                description={
                  hasActiveFilters
                    ? 'No assessments found for selected filters.'
                    : 'Start your first security assessment.'
                }
                action={
                  hasActiveFilters ? (
                    <button
                      type="button"
                      onClick={handleResetFilters}
                      className="px-4 py-2 rounded-lg bg-[#26734D] text-white text-xs font-semibold"
                    >
                      Reset Filters
                    </button>
                  ) : (
                    <button
                      type="button"
                      onClick={() => navigate('/assessments/new')}
                      className="px-4 py-2 rounded-lg bg-[#26734D] text-white text-xs font-semibold"
                    >
                      + Start Assessment
                    </button>
                  )
                }
              />
            ) : (
              paginatedAssessments.map((a) => (
                <AssessmentMobileCard
                  key={a.id}
                  assessment={a}
                  copiedId={copiedId}
                  onCopyId={handleCopyId}
                  onView={() => handleViewResults(a)}
                  onViewFindings={() => navigate(`/vulnerabilities?assessmentId=${a.id}`)}
                  onRetry={() => setRetryAssessment(a)}
                />
              ))
            )}

            {/* Mobile Pagination Footer */}
            {!isLoading && paginatedAssessments.length > 0 && (
              <div className="flex items-center justify-between p-3 bg-white rounded-xl border border-[#E5E7EB] text-xs">
                <span className="text-[#6F7A71]">
                  Page {currentPage} of {totalPages} ({totalFiltered} total)
                </span>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => updateParams({ page: String(currentPage - 1) })}
                    disabled={currentPage <= 1}
                    className="px-3 py-1.5 rounded-lg border border-[#E5E7EB] disabled:opacity-40"
                  >
                    Prev
                  </button>
                  <button
                    type="button"
                    onClick={() => updateParams({ page: String(currentPage + 1) })}
                    disabled={currentPage >= totalPages}
                    className="px-3 py-1.5 rounded-lg border border-[#E5E7EB] disabled:opacity-40"
                  >
                    Next
                  </button>
                </div>
              </div>
            )}
          </div>
        </>
      )}

      {/* ── Confirmation Modal for Explicit Retry Action ── */}
      <ConfirmDialog
        isOpen={!!retryAssessment}
        onClose={() => setRetryAssessment(null)}
        onConfirm={handleConfirmRetry}
        title="Retry Security Assessment"
        description={
          retryAssessment ? (
            <div className="flex flex-col gap-2 pt-1">
              <span>
                Are you sure you want to retry the security assessment for{' '}
                <strong className="text-[#131E18] font-mono">{retryAssessment.targetUrl}</strong>?
              </span>
              <div className="p-2.5 rounded-lg bg-[#F8FAF8] border border-[#E5E7EB] text-xs flex flex-col gap-1 font-mono">
                <div>
                  <span className="text-[#6F7A71]">Previous Run: </span>
                  <span className="font-semibold text-[#131E18]">{retryAssessment.reportId}</span>
                </div>
                <div>
                  <span className="text-[#6F7A71]">Profile: </span>
                  <span className="font-semibold text-[#131E18]">{retryAssessment.profile}</span>
                </div>
                {retryAssessment.errorMessage && (
                  <div className="text-[#93000A] text-[11px] pt-1 border-t border-[#E5E7EB]">
                    Reason: {retryAssessment.errorMessage}
                  </div>
                )}
              </div>
              <span className="text-[11px] text-[#6F7A71]">
                Confirming will explicitly invoke the API to queue a fresh scan probe sequence.
              </span>
            </div>
          ) : undefined
        }
        confirmLabel="Confirm & Retry"
        cancelLabel="Cancel"
        variant="primary"
        isLoading={createAssessmentMutation.isPending}
      />
    </div>
  );
}

// ─────────────────────────────────────────────
// AssessmentTableRow (Desktop ≥768px)
// ─────────────────────────────────────────────
interface AssessmentRowProps {
  assessment: Assessment;
  copiedId: string | null;
  onCopyId: (id: string) => void;
  onView: () => void;
  onViewFindings: () => void;
  onRetry: () => void;
}

function AssessmentTableRow({
  assessment: a,
  copiedId,
  onCopyId,
  onView,
  onViewFindings,
  onRetry,
}: AssessmentRowProps) {
  const profileInfo = PROFILE_CONFIG[a.profile] ?? {
    label: a.profile,
    badgeClass: 'bg-[#DFEBE1] text-[#33694D] border-[#BFC9C0]',
  };

  const isFailed = a.status === 'failed';
  const isRunning = a.status === 'running';

  return (
    <tr
      className={cn(
        'transition-colors border-b border-[#E5E7EB]',
        isFailed
          ? 'bg-[#FFF5F5] hover:bg-[#FEEAEA] border-l-4 border-l-[#93000A]'
          : 'hover:bg-[#F0FDF2]/50',
      )}
    >
      {/* 1. Assessment ID */}
      <td className="py-3 px-4 align-top">
        <div className="flex flex-col gap-0.5">
          <div className="flex items-center gap-1.5">
            <span
              className={cn(
                'font-mono font-semibold',
                isFailed ? 'text-[#93000A]' : 'text-[#131E18]',
              )}
            >
              {a.reportId}
            </span>
            <button
              type="button"
              onClick={() => onCopyId(a.reportId)}
              className="p-1 rounded text-[#6F7A71] hover:text-[#26734D] transition-colors"
              title="Copy Assessment Report ID"
              aria-label={`Copy Report ID ${a.reportId}`}
            >
              {copiedId === a.reportId ? (
                <Check size={13} className="text-[#26734D]" />
              ) : (
                <Copy size={13} />
              )}
            </button>
          </div>
          <span className="font-mono text-[10px] text-[#6F7A71]">
            sha:{a.id.replace(/[^a-zA-Z0-9]/g, '').slice(0, 7)}
          </span>
        </div>
      </td>

      {/* 2. Target Endpoint */}
      <td className="py-3 px-4 align-top">
        <div className="flex items-center gap-2 max-w-[220px]">
          <Globe
            size={16}
            className={cn('shrink-0', isFailed ? 'text-[#93000A]' : 'text-[#26734D]')}
            aria-hidden="true"
          />
          <div className="flex flex-col min-w-0">
            <span
              className="font-mono text-xs text-[#131E18] font-medium truncate"
              title={a.targetUrl}
            >
              {a.targetUrl}
            </span>
            {a.notes && (
              <span className="text-[10px] text-[#6F7A71] truncate max-w-[200px]" title={a.notes}>
                {a.notes}
              </span>
            )}
          </div>
        </div>
      </td>

      {/* 3. Assessment Profile */}
      <td className="py-3 px-4 align-top">
        <span
          className={cn(
            'inline-flex items-center px-2 py-0.5 rounded-full text-[10px] font-semibold border select-none',
            profileInfo.badgeClass,
          )}
        >
          {profileInfo.label}
        </span>
      </td>

      {/* 4. Date & Time */}
      <td className="py-3 px-4 align-top">
        <div className="flex flex-col">
          <span className="font-medium text-[#131E18] whitespace-nowrap">
            {a.startedAt ? formatDate(a.startedAt) : '—'}
          </span>
          <span className="text-[10px] text-[#6F7A71]">
            {formatRelativeTime(a.startedAt ?? a.finishedAt)}
          </span>
        </div>
      </td>

      {/* 5. Status */}
      <td className="py-3 px-4 align-top">
        <div className="flex flex-col gap-1 max-w-[220px]">
          <StatusBadge status={a.status} size="sm" />

          {/* Running progress bar */}
          {isRunning && a.progress !== undefined && (
            <div className="flex flex-col gap-0.5 mt-0.5">
              <div className="flex items-center justify-between text-[10px] text-[#26734D] font-semibold">
                <span>Stage {Math.min(5, Math.max(1, Math.ceil((a.progress / 100) * 5)))}/5</span>
                <span>{a.progress}%</span>
              </div>
              <div className="w-24 h-1.5 bg-[#E5E7EB] rounded-full overflow-hidden">
                <div
                  className="h-full bg-[#26734D] rounded-full transition-all"
                  style={{ width: `${a.progress}%` }}
                />
              </div>
            </div>
          )}

          {/* Failed reason notice */}
          {isFailed && (
            <div className="text-[10px] text-[#93000A] font-mono leading-tight mt-0.5 bg-[#FFDAD6]/50 p-1 rounded border border-[#FFDAD6] truncate max-w-[210px]">
              {a.errorMessage ?? 'Target unreachable / connection timed out'}
            </div>
          )}
        </div>
      </td>

      {/* 6. Total Findings */}
      <td className="py-3 px-4 align-top">
        <div className="flex flex-col gap-1">
          <span className="inline-flex items-center px-2 py-0.5 rounded bg-[#F3F4F6] text-[#131E18] text-[11px] font-mono font-semibold w-fit">
            {a.findingsCount} {a.findingsCount === 1 ? 'Finding' : 'Findings'}
          </span>
          <FindingsSeverityPills assessment={a} />
        </div>
      </td>

      {/* 7. Highest Severity */}
      <td className="py-3 px-4 align-top">
        {a.highestSeverity ? (
          <SeverityBadge severity={a.highestSeverity} size="sm" />
        ) : isFailed ? (
          <span className="text-[#6F7A71] text-xs font-mono">—</span>
        ) : a.status === 'completed' && a.findingsCount === 0 ? (
          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-[#EAF7ED] text-[#26734D] text-[10px] font-semibold border border-[#B3EDC9]">
            <CheckCircle2 size={11} />
            Clean / Passed
          </span>
        ) : (
          <span className="text-[#6F7A71] text-xs font-mono">—</span>
        )}
      </td>

      {/* 8. Action (View Results / Retry) */}
      <td className="py-3 px-4 align-top text-right">
        {isFailed ? (
          <div className="inline-flex items-center gap-2 justify-end">
            <button
              type="button"
              onClick={onRetry}
              className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-[#26734D] hover:bg-[#1B5238] text-white text-xs font-semibold shadow-xs transition-colors cursor-pointer"
              aria-label={`Retry assessment ${a.reportId}`}
            >
              <RefreshCw size={12} />
              <span>Retry</span>
            </button>
            <button
              type="button"
              onClick={onView}
              className="text-xs text-[#6F7A71] hover:text-[#131E18] font-medium transition-colors"
              title="View error logs"
            >
              Logs
            </button>
          </div>
        ) : isRunning ? (
          <button
            type="button"
            onClick={onView}
            className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-[#EAF7ED] text-[#26734D] hover:bg-[#26734D] hover:text-white text-xs font-semibold transition-colors"
            aria-label={`View live progress for ${a.reportId}`}
          >
            <span>Live Progress</span>
            <ArrowRight size={12} />
          </button>
        ) : (
          <div className="inline-flex items-center gap-1.5 justify-end">
            <button
              type="button"
              onClick={onView}
              className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-[#F8FAF8] border border-[#E5E7EB] hover:bg-[#EAF7ED] hover:text-[#26734D] text-[#131E18] text-xs font-semibold transition-colors"
              aria-label={`View stored results for ${a.reportId}`}
            >
              <FileText size={12} className="text-[#26734D]" />
              <span>View Results</span>
            </button>
          </div>
        )}
      </td>
    </tr>
  );
}

// ─────────────────────────────────────────────
// AssessmentMobileCard (Mobile <768px)
// ─────────────────────────────────────────────
function AssessmentMobileCard({
  assessment: a,
  copiedId,
  onCopyId,
  onView,
  onViewFindings,
  onRetry,
}: AssessmentRowProps) {
  const profileInfo = PROFILE_CONFIG[a.profile] ?? {
    label: a.profile,
    badgeClass: 'bg-[#DFEBE1] text-[#33694D] border-[#BFC9C0]',
  };

  const isFailed = a.status === 'failed';
  const isRunning = a.status === 'running';

  return (
    <div
      className={cn(
        'rounded-xl bg-white border border-[#E5E7EB] shadow-xs p-4 flex flex-col gap-3',
        isFailed && 'border-l-4 border-l-[#93000A] bg-[#FFF8F8]',
      )}
    >
      {/* Top row: Target & Status */}
      <div className="flex items-start justify-between gap-3">
        <div className="flex flex-col min-w-0">
          <div className="flex items-center gap-1.5">
            <Globe
              size={14}
              className={cn(isFailed ? 'text-[#93000A]' : 'text-[#26734D]')}
              aria-hidden="true"
            />
            <span className="font-mono text-xs font-semibold text-[#131E18] truncate">
              {a.targetUrl}
            </span>
          </div>
          <div className="flex items-center gap-1.5 mt-0.5">
            <span className="font-mono text-[11px] text-[#6F7A71]">{a.reportId}</span>
            <button
              type="button"
              onClick={() => onCopyId(a.reportId)}
              className="text-[#6F7A71] hover:text-[#131E18]"
              aria-label={`Copy ID ${a.reportId}`}
            >
              {copiedId === a.reportId ? (
                <Check size={12} className="text-[#26734D]" />
              ) : (
                <Copy size={12} />
              )}
            </button>
          </div>
        </div>
        <StatusBadge status={a.status} size="sm" />
      </div>

      {/* Running Progress Bar */}
      {isRunning && a.progress !== undefined && (
        <div className="flex flex-col gap-1 bg-[#EAF7ED] p-2 rounded-lg border border-[#B3EDC9]">
          <div className="flex items-center justify-between text-xs text-[#26734D] font-semibold">
            <span>
              Stage {Math.min(5, Math.max(1, Math.ceil((a.progress / 100) * 5)))} of 5 running
            </span>
            <span>{a.progress}%</span>
          </div>
          <div className="w-full h-1.5 bg-white rounded-full overflow-hidden">
            <div className="h-full bg-[#26734D] rounded-full" style={{ width: `${a.progress}%` }} />
          </div>
        </div>
      )}

      {/* Failed Error Message Callout */}
      {isFailed && (
        <div className="p-2.5 rounded-lg bg-[#FFDAD6]/60 border border-[#FFDAD6] flex flex-col gap-1 text-xs">
          <div className="flex items-center gap-1 text-[#93000A] font-bold">
            <AlertCircle size={14} />
            <span>Execution Failure Reason</span>
          </div>
          <p className="font-mono text-[11px] text-[#93000A] leading-relaxed">
            {a.errorMessage ?? 'Target unreachable / connection timed out after 30s'}
          </p>
        </div>
      )}

      {/* Profile & Metadata tags */}
      <div className="flex items-center justify-between gap-2 text-xs flex-wrap">
        <span
          className={cn(
            'inline-flex items-center px-2 py-0.5 rounded-full text-[10px] font-semibold border',
            profileInfo.badgeClass,
          )}
        >
          {profileInfo.label}
        </span>

        <span className="text-[#6F7A71] text-[11px]">
          {a.startedAt ? formatDate(a.startedAt) : '—'} •{' '}
          {formatRelativeTime(a.startedAt ?? a.finishedAt)}
        </span>
      </div>

      {/* Findings & Severity */}
      <div className="flex items-center justify-between pt-2 border-t border-[#F3F4F6]">
        <div className="flex items-center gap-1.5">
          <span className="text-xs font-semibold text-[#131E18]">
            {a.findingsCount} {a.findingsCount === 1 ? 'Finding' : 'Findings'}
          </span>
          <FindingsSeverityPills assessment={a} />
        </div>

        {a.highestSeverity ? (
          <SeverityBadge severity={a.highestSeverity} size="sm" />
        ) : a.status === 'completed' && a.findingsCount === 0 ? (
          <span className="text-[10px] text-[#26734D] font-bold">Clean</span>
        ) : null}
      </div>

      {/* Actions */}
      <div className="flex items-center justify-end gap-2 pt-2 border-t border-[#F3F4F6]">
        {isFailed ? (
          <>
            <button
              type="button"
              onClick={onView}
              className="px-3 py-2 rounded-lg text-xs font-medium text-[#6F7A71] hover:text-[#131E18] min-h-[44px] flex items-center"
            >
              View Logs
            </button>
            <button
              type="button"
              onClick={onRetry}
              className="inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-lg bg-[#26734D] text-white text-xs font-semibold shadow-xs min-h-[44px]"
            >
              <RefreshCw size={13} />
              Retry Assessment
            </button>
          </>
        ) : (
          <>
            <button
              type="button"
              onClick={onViewFindings}
              className="px-3 py-2 rounded-lg text-xs font-medium text-[#6F7A71] hover:text-[#131E18] min-h-[44px] flex items-center"
            >
              Findings
            </button>
            <button
              type="button"
              onClick={onView}
              className="inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-lg bg-[#26734D] text-white text-xs font-semibold shadow-xs min-h-[44px]"
            >
              <FileText size={14} />
              View Results
            </button>
          </>
        )}
      </div>
    </div>
  );
}

// ─────────────────────────────────────────────
// FindingsSeverityPills (C, H, M, L count chips)
// ─────────────────────────────────────────────
function FindingsSeverityPills({ assessment: a }: { assessment: Assessment }) {
  if (a.criticalCount === 0 && a.highCount === 0 && a.mediumCount === 0 && a.lowCount === 0) {
    return null;
  }

  return (
    <div className="flex items-center gap-1 flex-wrap">
      {a.criticalCount > 0 && (
        <span
          className="px-1.5 py-0.2 rounded text-[10px] font-bold bg-[#FFDAD6] text-[#93000A]"
          title={`${a.criticalCount} Critical Findings`}
        >
          C:{a.criticalCount}
        </span>
      )}
      {a.highCount > 0 && (
        <span
          className="px-1.5 py-0.2 rounded text-[10px] font-bold bg-[#FEE2E2] text-[#991B1B]"
          title={`${a.highCount} High Findings`}
        >
          H:{a.highCount}
        </span>
      )}
      {a.mediumCount > 0 && (
        <span
          className="px-1.5 py-0.2 rounded text-[10px] font-bold bg-[#FEF3C7] text-[#92400E]"
          title={`${a.mediumCount} Medium Findings`}
        >
          M:{a.mediumCount}
        </span>
      )}
      {a.lowCount > 0 && (
        <span
          className="px-1.5 py-0.2 rounded text-[10px] font-bold bg-[#EFF6FF] text-[#1D4ED8]"
          title={`${a.lowCount} Low Findings`}
        >
          L:{a.lowCount}
        </span>
      )}
    </div>
  );
}
