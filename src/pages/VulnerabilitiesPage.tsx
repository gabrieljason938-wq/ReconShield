import * as React from 'react';
import { useSearchParams, useNavigate, Link } from 'react-router-dom';
import {
  Search,
  SlidersHorizontal,
  RotateCcw,
  AlertTriangle,
  Flame,
  ShieldAlert,
  Info,
  HelpCircle,
  Server,
  ExternalLink,
  ChevronRight,
  Download,
  Plus,
  RefreshCw,
  FileSpreadsheet,
  FileCode,
  FileText,
  X,
  Globe,
} from 'lucide-react';
import { useFindings } from '@/api/hooks/useFindings';
import { useAssets } from '@/api/hooks/useAssets';
import { DataTable, type ColumnDef } from '@/components/ui/DataTable';
import { SeverityBadge } from '@/components/ui/SeverityBadge';
import { VerificationBadge } from '@/components/ui/VerificationBadge';
import { Pagination } from '@/components/ui/Pagination';
import { EmptyState } from '@/components/ui/EmptyState';
import { ErrorState } from '@/components/ui/ErrorState';
import { Skeleton } from '@/components/ui/Skeleton';
import { Button } from '@/components/ui/Button';
import { useToastContext } from '@/context/ToastContext';
import { cn, formatDate } from '@/lib/utils';
import { generateCsv, downloadCsvFile } from '@/lib/csv';
import { useAuth } from '@/features/auth';
import { normalizeUserRole } from '@/lib/enumMappings';
import type { Finding, Severity, FindingStatus, Verification } from '@/api/schemas';

const PAGE_SIZE = 10;

export default function VulnerabilitiesPage() {
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const { toast } = useToastContext();
  const { user } = useAuth();
  const isViewer = normalizeUserRole(user?.role) === 'viewer';

  // Read URL query parameters
  const searchQuery = searchParams.get('search') ?? '';
  const severityFilter = (searchParams.get('severity') ?? 'all') as Severity | 'all';
  const assetFilter = searchParams.get('asset') ?? 'all';
  const statusFilter = (searchParams.get('status') ?? 'all') as FindingStatus | 'all';
  const verificationFilter = (searchParams.get('verification') ?? 'all') as Verification | 'all';
  const sortBy = searchParams.get('sortBy') ?? 'severity';
  const sortDir = (searchParams.get('sortDir') ?? 'desc') as 'asc' | 'desc';
  const page = Math.max(1, parseInt(searchParams.get('page') ?? '1', 10));

  // Local search input state (synced with debounced update)
  const [localSearch, setLocalSearch] = React.useState(searchQuery);
  const [exportOpen, setExportOpen] = React.useState(false);

  // Sync local search when URL changes externally
  React.useEffect(() => {
    setLocalSearch(searchQuery);
  }, [searchQuery]);

  // Helper to update query params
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
      // Reset page to 1 when changing filters/search
      if (!('page' in newParams)) {
        updated.delete('page');
      }
      setSearchParams(updated, { replace: true });
    },
    [searchParams, setSearchParams],
  );

  // Debounced search effect
  React.useEffect(() => {
    const handler = setTimeout(() => {
      if (localSearch !== searchQuery) {
        updateParams({ search: localSearch.trim() || null });
      }
    }, 350);
    return () => clearTimeout(handler);
  }, [localSearch, searchQuery, updateParams]);

  // Fetch findings
  const queryParams = React.useMemo(() => {
    return {
      page,
      pageSize: PAGE_SIZE,
      search: searchQuery || undefined,
      severity: severityFilter !== 'all' ? severityFilter : undefined,
      assetId: assetFilter !== 'all' ? assetFilter : undefined,
      status: statusFilter !== 'all' ? statusFilter : undefined,
      verification: verificationFilter !== 'all' ? verificationFilter : undefined,
      sortBy: sortBy as any,
      sortDir,
    };
  }, [page, searchQuery, severityFilter, assetFilter, statusFilter, verificationFilter, sortBy, sortDir]);

  const { data: findingsEnvelope, isLoading, isError, refetch } = useFindings(queryParams);
  const { data: assetsEnvelope } = useAssets({ pageSize: 50 });

  const findings = findingsEnvelope?.data ?? [];
  const totalItems = findingsEnvelope?.total ?? findings.length;
  const totalPages = Math.max(1, Math.ceil(totalItems / PAGE_SIZE));
  const isMock = findingsEnvelope?.isMock;

  // Global counts for the interactive metric row
  const { data: allFindingsEnvelope } = useFindings({ pageSize: 100 });
  const allFindings = allFindingsEnvelope?.data ?? findings;

  const counts = React.useMemo(() => {
    const critical = allFindings.filter((f) => f.severity === 'critical').length;
    const high = allFindings.filter((f) => f.severity === 'high').length;
    const medium = allFindings.filter((f) => f.severity === 'medium').length;
    const low = allFindings.filter((f) => f.severity === 'low').length;
    const informational = allFindings.filter((f) => f.severity === 'informational').length;
    const total = allFindings.length;
    return { critical, high, medium, low, informational, total };
  }, [allFindings]);

  // Toggle metric filter
  const handleToggleMetric = (sev: Severity) => {
    if (severityFilter === sev) {
      updateParams({ severity: null });
    } else {
      updateParams({ severity: sev });
    }
  };

  const handleClearFilters = () => {
    setLocalSearch('');
    setSearchParams(new URLSearchParams(), { replace: true });
    toast.info('All filters reset to defaults');
  };

  const hasActiveFilters = Boolean(
    searchQuery ||
      severityFilter !== 'all' ||
      assetFilter !== 'all' ||
      statusFilter !== 'all' ||
      verificationFilter !== 'all' ||
      sortBy !== 'severity' ||
      sortDir !== 'desc',
  );

  // Desktop Table Columns
  const columns: ColumnDef<Finding>[] = [
    {
      key: 'title',
      header: 'Finding Title & ID',
      sortable: true,
      cell: (item) => (
        <div className="flex flex-col py-1">
          <Link
            to={`/vulnerabilities/${item.id}`}
            className="font-semibold text-sm text-[#131E18] hover:text-[#005A37] transition-colors line-clamp-2"
          >
            {item.title}
          </Link>
          <div className="flex items-center gap-2 mt-0.5 text-xs text-[#6F7A71]">
            <span className="font-mono">{item.cve || item.id}</span>
            <span>•</span>
            <span className="capitalize">{item.tags?.[0] || 'Security check'}</span>
          </div>
        </div>
      ),
    },
    {
      key: 'severity',
      header: 'Severity',
      sortable: true,
      className: 'w-32',
      cell: (item) => <SeverityBadge severity={item.severity} size="sm" />,
    },
    {
      key: 'endpoint',
      header: 'Affected Endpoint',
      sortable: false,
      cell: (item) => (
        <div className="flex items-center gap-1.5 font-mono text-xs text-[#131E18]">
          <Server size={14} className="text-[#6F7A71] shrink-0" aria-hidden="true" />
          <span className="truncate max-w-[240px]">{item.endpoint || 'Perimeter Service'}</span>
        </div>
      ),
    },
    {
      key: 'detectedAt',
      header: 'Detected',
      sortable: true,
      className: 'w-32',
      cell: (item) => (
        <span className="text-xs text-[#6F7A71] font-medium">
          {formatDate(item.detectedAt, 'MMM D, YYYY')}
        </span>
      ),
    },
    {
      key: 'status',
      header: 'Status',
      sortable: true,
      className: 'w-32',
      cell: (item) => {
        const isResolved = item.status === 'resolved' || item.status === 'remediated';
        const isInProgress = item.status === 'in_progress' || item.status === 'in_review';
        return (
          <span
            className={cn(
              'inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold capitalize',
              isResolved && 'bg-[#DDF4E5] text-[#1B5238]',
              isInProgress && 'bg-[#EFF6FF] text-[#2563EB]',
              !isResolved && !isInProgress && 'bg-[#FEF2F2] text-[#DC2626]',
            )}
          >
            <span
              className={cn(
                'w-1.5 h-1.5 rounded-full',
                isResolved && 'bg-[#1B5238]',
                isInProgress && 'bg-[#2563EB]',
                !isResolved && !isInProgress && 'bg-[#DC2626]',
              )}
            />
            {isResolved ? 'Resolved' : isInProgress ? 'In Progress' : 'Open'}
          </span>
        );
      },
    },
    {
      key: 'verification',
      header: 'Verification',
      className: 'w-36',
      cell: (item) => {
        const isPot =
          item.verification === 'potential_match' ||
          (item as any).confidence === 'POTENTIAL' ||
          (item as any).confidence === 'potential';
        const isConf =
          !isPot &&
          (item.verification === 'confirmed' ||
            (item as any).confidence === 'CONFIRMED' ||
            (item as any).confidence === 'confirmed');
        const mapState = isPot ? 'potential' : isConf ? 'confirmed' : 'unverified';
        return <VerificationBadge status={mapState} size="sm" />;
      },
    },
    {
      key: 'actions',
      header: '',
      className: 'w-24 text-right',
      cell: (item) => (
        <Link
          to={`/vulnerabilities/${item.id}`}
          className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-[#E4F1E7] hover:bg-[#26734D] hover:text-white text-xs font-semibold text-[#005A37] transition-all"
        >
          <span>View</span>
          <ChevronRight size={14} aria-hidden="true" />
        </Link>
      ),
    },
  ];

  // Mobile Card Renderer
  const renderMobileCard = (item: Finding) => {
    const isResolved = item.status === 'resolved' || item.status === 'remediated';
    const isInProgress = item.status === 'in_progress' || item.status === 'in_review';
    const borderAccent =
      item.severity === 'critical'
        ? 'border-l-[#991B1B]'
        : item.severity === 'high'
          ? 'border-l-[#DC2626]'
          : item.severity === 'medium'
            ? 'border-l-[#D97706]'
            : 'border-l-[#2563EB]';

    const mapState =
      item.verification === 'potential_match'
        ? 'potential'
        : item.verification === 'confirmed'
          ? 'confirmed'
          : 'unverified';

    return (
      <article
        onClick={() => navigate(`/vulnerabilities/${item.id}`)}
        className={cn(
          'flex flex-col rounded-2xl bg-white border border-[#E5E7EB] border-l-4 shadow-xs p-4 cursor-pointer hover:shadow-md transition-all active:scale-[0.99]',
          borderAccent,
        )}
      >
        <div className="flex items-start justify-between gap-2">
          <div className="flex flex-wrap items-center gap-1.5">
            <SeverityBadge severity={item.severity} size="sm" />
            {item.cvss && (
              <span className="px-2 py-0.5 rounded-full bg-surface-container text-on-surface-variant font-mono text-[10px] font-semibold">
                CVSS {item.cvss}
              </span>
            )}
            <span className="px-2 py-0.5 rounded-full bg-surface-container-high text-[#3F4942] text-[10px] font-medium">
              {item.tags?.[0] || 'Exposure'}
            </span>
          </div>
          <VerificationBadge status={mapState} size="sm" />
        </div>

        <h3 className="font-semibold text-sm text-[#131E18] mt-2.5 line-clamp-2 leading-snug">
          {item.title}
        </h3>

        <div className="flex items-center gap-1.5 mt-2 text-xs font-mono text-[#3F4942] bg-[#EAF7ED] px-2.5 py-1 rounded-lg self-start">
          <Server size={13} className="text-[#005A37] shrink-0" aria-hidden="true" />
          <span className="truncate max-w-[260px]">{item.endpoint || 'Target Host'}</span>
        </div>

        {item.impact && (
          <p className="text-xs text-[#6F7A71] mt-2 line-clamp-2 leading-relaxed">
            {item.impact}
          </p>
        )}

        <div className="flex items-center justify-between mt-3 pt-3 border-t border-[#E5E7EB]">
          <div className="flex items-center gap-1.5 text-xs font-semibold">
            <span
              className={cn(
                'w-2 h-2 rounded-full',
                isResolved && 'bg-[#1B5238]',
                isInProgress && 'bg-[#2563EB]',
                !isResolved && !isInProgress && 'bg-[#DC2626]',
              )}
            />
            <span
              className={cn(
                isResolved && 'text-[#1B5238]',
                isInProgress && 'text-[#2563EB]',
                !isResolved && !isInProgress && 'text-[#DC2626]',
              )}
            >
              {isResolved ? 'Resolved' : isInProgress ? 'In Progress' : 'Open Risk'}
            </span>
            <span className="text-[#BFC9C0]">•</span>
            <span className="text-[#6F7A71] font-normal">
              {formatDate(item.detectedAt, 'MMM D')}
            </span>
          </div>

          <span className="inline-flex items-center gap-0.5 text-xs font-semibold text-[#005A37]">
            <span>Details</span>
            <ChevronRight size={14} aria-hidden="true" />
          </span>
        </div>
      </article>
    );
  };

  return (
    <div className="flex flex-col gap-6 w-full max-w-7xl mx-auto">
      {/* ── Top Context Header ─────────────────────────────────── */}
      <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
        <div className="flex flex-col gap-1.5">
          <div className="flex flex-wrap items-center gap-2">
            {isMock && (
              <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-[#E4F1E7] text-[#005A37] text-xs font-semibold tracking-wider uppercase">
                <span className="w-1.5 h-1.5 rounded-full bg-[#005A37] animate-pulse" />
                Demo Mode
              </span>
            )}
            <span className="text-xs text-[#6F7A71]">•</span>
            <span className="text-xs text-[#6F7A71]">
              Continuous Telemetry Scope: <strong className="font-mono text-[#131E18]">{searchQuery ? `Search: "${searchQuery}"` : 'All Confirmed Targets'}</strong>
            </span>
          </div>
          <div className="flex items-baseline gap-3">
            <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-[#131E18]">
              Vulnerability Findings
            </h1>
            <span className="hidden sm:inline-flex items-center px-2 py-0.5 rounded bg-[#B3EDC9] text-[#386D51] text-xs font-semibold">
              Live Telemetry
            </span>
          </div>
          <p className="text-xs sm:text-sm text-[#6F7A71]">
            Review identified exposure points, track verification posture, and dispatch remediation workflows across confirmed assets.
          </p>
        </div>

        {/* Action Suite */}
        <div className="flex flex-wrap items-center gap-2.5 self-start lg:self-center shrink-0">
          {/* Export Dropdown */}
          <div className="relative">
            <Button
              variant="secondary"
              size="sm"
              leftIcon={<Download size={15} />}
              onClick={() => setExportOpen((prev) => !prev)}
              aria-expanded={exportOpen}
              aria-haspopup="true"
            >
              Export Matrix
            </Button>
            {exportOpen && (
              <div
                className="absolute right-0 top-full mt-1.5 w-48 rounded-xl bg-white shadow-xl border border-[#E5E7EB] z-30 py-1.5 animate-in fade-in"
                role="menu"
              >
                <button
                  type="button"
                  className="w-full flex items-center justify-between px-3.5 py-2 text-left text-xs text-[#131E18] hover:bg-[#EAF7ED] transition-colors"
                  onClick={() => {
                    setExportOpen(false);
                    const csv = generateCsv(
                      [
                        { key: 'id', label: 'Finding ID' },
                        { key: 'title', label: 'Title' },
                        { key: 'severity', label: 'Severity' },
                        { key: 'status', label: 'Status' },
                        { key: 'endpoint', label: 'Endpoint' },
                        { key: 'cvss', label: 'CVSS' },
                        { key: 'detectedAt', label: 'Detected At' },
                      ],
                      findings as any,
                    );
                    downloadCsvFile(csv, `reconshield-findings-${new Date().toISOString().slice(0, 10)}.csv`);
                    toast.success('Exported findings to CSV.');
                  }}
                  role="menuitem"
                >
                  <span className="flex items-center gap-2">
                    <FileSpreadsheet size={14} className="text-[#005A37]" />
                    <span>Export CSV</span>
                  </span>
                  <span className="font-mono text-[#6F7A71] text-[10px]">.csv</span>
                </button>
                <button
                  type="button"
                  className="w-full flex items-center justify-between px-3.5 py-2 text-left text-xs text-[#131E18] hover:bg-[#EAF7ED] transition-colors"
                  onClick={() => {
                    setExportOpen(false);
                    const jsonStr = JSON.stringify(findings, null, 2);
                    const blob = new Blob([jsonStr], { type: 'application/json' });
                    const url = URL.createObjectURL(blob);
                    const a = document.createElement('a');
                    a.href = url;
                    a.download = `reconshield-findings-${new Date().toISOString().slice(0, 10)}.json`;
                    a.click();
                    URL.revokeObjectURL(url);
                    toast.success('Generated JSON vulnerability export.');
                  }}
                  role="menuitem"
                >
                  <span className="flex items-center gap-2">
                    <FileCode size={14} className="text-[#2563EB]" />
                    <span>Export JSON</span>
                  </span>
                  <span className="font-mono text-[#6F7A71] text-[10px]">.json</span>
                </button>
                <button
                  type="button"
                  disabled
                  title="PDF report export is in development for this milestone; CSV export is available."
                  className="w-full flex items-center justify-between px-3.5 py-2 text-left text-xs text-[#6F7A71] opacity-50 cursor-not-allowed"
                  role="menuitem"
                >
                  <span className="flex items-center gap-2">
                    <FileText size={14} className="text-[#6F7A71]" />
                    <span>Executive Brief (PDF)</span>
                  </span>
                  <span className="font-mono text-[#6F7A71] text-[10px]">Soon</span>
                </button>
              </div>
            )}
          </div>

          {!isViewer && (
            <Link to="/assessments/new">
              <Button variant="primary" size="sm" leftIcon={<Plus size={15} />}>
                Run Assessment
              </Button>
            </Link>
          )}
        </div>
      </div>

      {/* ── Bento Severity Metric Row (Interactive Filter Cards) ── */}
      <div className="grid grid-cols-2 sm:grid-cols-3 xl:grid-cols-6 gap-3">
        {/* Critical Card */}
        <button
          type="button"
          onClick={() => handleToggleMetric('critical')}
          className={cn(
            'group flex flex-col p-3.5 rounded-xl bg-white border border-[#E5E7EB] shadow-xs hover:shadow-md transition-all text-left relative overflow-hidden',
            severityFilter === 'critical' && 'ring-2 ring-[#991B1B] bg-[#FEF2F2]',
          )}
        >
          <div className="absolute top-0 left-0 right-0 h-1 bg-[#991B1B]" />
          <div className="flex items-center justify-between w-full mb-1.5">
            <div className="w-7 h-7 rounded-md bg-[#FEF2F2] text-[#991B1B] flex items-center justify-center">
              <Flame size={16} />
            </div>
            <span className="text-[10px] uppercase font-bold tracking-wider text-[#991B1B]">Active</span>
          </div>
          <div className="flex items-baseline gap-1.5">
            <span className="text-2xl font-bold text-[#131E18] leading-none">{counts.critical}</span>
            <span className="text-xs text-[#6F7A71]">findings</span>
          </div>
          <span className="text-xs font-semibold text-[#3F4942] mt-1.5 flex items-center justify-between">
            Critical Severity
            <ChevronRight size={13} className="text-[#6F7A71] group-hover:translate-x-0.5 transition-transform" />
          </span>
        </button>

        {/* High Card */}
        <button
          type="button"
          onClick={() => handleToggleMetric('high')}
          className={cn(
            'group flex flex-col p-3.5 rounded-xl bg-white border border-[#E5E7EB] shadow-xs hover:shadow-md transition-all text-left relative overflow-hidden',
            severityFilter === 'high' && 'ring-2 ring-[#DC2626] bg-[#FEF2F2]',
          )}
        >
          <div className="absolute top-0 left-0 right-0 h-1 bg-[#DC2626]" />
          <div className="flex items-center justify-between w-full mb-1.5">
            <div className="w-7 h-7 rounded-md bg-[#FEF2F2] text-[#DC2626] flex items-center justify-center">
              <ShieldAlert size={16} />
            </div>
            <span className="text-[10px] uppercase font-bold tracking-wider text-[#DC2626]">Urgent</span>
          </div>
          <div className="flex items-baseline gap-1.5">
            <span className="text-2xl font-bold text-[#131E18] leading-none">{counts.high}</span>
            <span className="text-xs text-[#6F7A71]">findings</span>
          </div>
          <span className="text-xs font-semibold text-[#3F4942] mt-1.5 flex items-center justify-between">
            High Severity
            <ChevronRight size={13} className="text-[#6F7A71] group-hover:translate-x-0.5 transition-transform" />
          </span>
        </button>

        {/* Medium Card */}
        <button
          type="button"
          onClick={() => handleToggleMetric('medium')}
          className={cn(
            'group flex flex-col p-3.5 rounded-xl bg-white border border-[#E5E7EB] shadow-xs hover:shadow-md transition-all text-left relative overflow-hidden',
            severityFilter === 'medium' && 'ring-2 ring-[#D97706] bg-[#FFFBEB]',
          )}
        >
          <div className="absolute top-0 left-0 right-0 h-1 bg-[#D97706]" />
          <div className="flex items-center justify-between w-full mb-1.5">
            <div className="w-7 h-7 rounded-md bg-[#FFFBEB] text-[#D97706] flex items-center justify-center">
              <AlertTriangle size={16} />
            </div>
            <span className="text-[10px] uppercase font-bold tracking-wider text-[#D97706]">Attention</span>
          </div>
          <div className="flex items-baseline gap-1.5">
            <span className="text-2xl font-bold text-[#131E18] leading-none">{counts.medium}</span>
            <span className="text-xs text-[#6F7A71]">findings</span>
          </div>
          <span className="text-xs font-semibold text-[#3F4942] mt-1.5 flex items-center justify-between">
            Medium Severity
            <ChevronRight size={13} className="text-[#6F7A71] group-hover:translate-x-0.5 transition-transform" />
          </span>
        </button>

        {/* Low Card */}
        <button
          type="button"
          onClick={() => handleToggleMetric('low')}
          className={cn(
            'group flex flex-col p-3.5 rounded-xl bg-white border border-[#E5E7EB] shadow-xs hover:shadow-md transition-all text-left relative overflow-hidden',
            severityFilter === 'low' && 'ring-2 ring-[#2563EB] bg-[#EFF6FF]',
          )}
        >
          <div className="absolute top-0 left-0 right-0 h-1 bg-[#2563EB]" />
          <div className="flex items-center justify-between w-full mb-1.5">
            <div className="w-7 h-7 rounded-md bg-[#EFF6FF] text-[#2563EB] flex items-center justify-center">
              <Info size={16} />
            </div>
            <span className="text-[10px] uppercase font-bold tracking-wider text-[#2563EB]">Guarded</span>
          </div>
          <div className="flex items-baseline gap-1.5">
            <span className="text-2xl font-bold text-[#131E18] leading-none">{counts.low}</span>
            <span className="text-xs text-[#6F7A71]">findings</span>
          </div>
          <span className="text-xs font-semibold text-[#3F4942] mt-1.5 flex items-center justify-between">
            Low Severity
            <ChevronRight size={13} className="text-[#6F7A71] group-hover:translate-x-0.5 transition-transform" />
          </span>
        </button>

        {/* Informational Card */}
        <button
          type="button"
          onClick={() => handleToggleMetric('informational')}
          className={cn(
            'group flex flex-col p-3.5 rounded-xl bg-white border border-[#E5E7EB] shadow-xs hover:shadow-md transition-all text-left relative overflow-hidden',
            severityFilter === 'informational' && 'ring-2 ring-[#64748B] bg-[#F1F5F9]',
          )}
        >
          <div className="absolute top-0 left-0 right-0 h-1 bg-[#64748B]" />
          <div className="flex items-center justify-between w-full mb-1.5">
            <div className="w-7 h-7 rounded-md bg-[#F1F5F9] text-[#64748B] flex items-center justify-center">
              <HelpCircle size={16} />
            </div>
            <span className="text-[10px] uppercase font-bold tracking-wider text-[#64748B]">Noted</span>
          </div>
          <div className="flex items-baseline gap-1.5">
            <span className="text-2xl font-bold text-[#131E18] leading-none">{counts.informational}</span>
            <span className="text-xs text-[#6F7A71]">records</span>
          </div>
          <span className="text-xs font-semibold text-[#3F4942] mt-1.5 flex items-center justify-between">
            Informational
            <ChevronRight size={13} className="text-[#6F7A71] group-hover:translate-x-0.5 transition-transform" />
          </span>
        </button>

        {/* Total Scope Card */}
        <div className="flex flex-col p-3.5 rounded-xl bg-[#E4F1E7] border border-[#BFC9C0] shadow-xs justify-between">
          <div className="flex items-center justify-between">
            <span className="text-[10px] uppercase font-bold tracking-wider text-[#005A37]">
              Scope Inventory
            </span>
            <span className="px-1.5 py-0.5 rounded bg-white font-mono font-semibold text-[#131E18] text-[10px]">
              99.8% Cov.
            </span>
          </div>
          <div className="my-1">
            <div className="flex items-baseline gap-1.5">
              <span className="text-2xl font-bold text-[#131E18] leading-none">{counts.total}</span>
              <span className="text-xs font-semibold text-[#131E18]">Findings</span>
            </div>
            <span className="text-[11px] text-[#6F7A71]">Total verified points</span>
          </div>
          <div className="w-full bg-[#D9E6DC] rounded-full h-1.5 overflow-hidden flex">
            <div
              className="bg-[#991B1B] h-full"
              style={{ width: `${counts.total > 0 ? (counts.critical / counts.total) * 100 : 0}%` }}
              title="Critical"
            />
            <div
              className="bg-[#DC2626] h-full"
              style={{ width: `${counts.total > 0 ? (counts.high / counts.total) * 100 : 0}%` }}
              title="High"
            />
            <div
              className="bg-[#D97706] h-full"
              style={{ width: `${counts.total > 0 ? (counts.medium / counts.total) * 100 : 0}%` }}
              title="Medium"
            />
            <div
              className="bg-[#2563EB] h-full"
              style={{ width: `${counts.total > 0 ? (counts.low / counts.total) * 100 : 0}%` }}
              title="Low"
            />
          </div>
        </div>
      </div>

      {/* ── Filter & Search Toolbar ─────────────────────────────── */}
      <div className="rounded-2xl bg-white border border-[#E5E7EB] shadow-xs p-4 flex flex-col gap-3">
        <div className="flex flex-col lg:flex-row items-stretch lg:items-center justify-between gap-3">
          {/* Server-side Search */}
          <div className="relative flex-1 min-w-[260px]">
            <Search
              size={18}
              className="absolute left-3.5 top-1/2 -translate-y-1/2 text-[#6F7A71] pointer-events-none"
              aria-hidden="true"
            />
            <input
              type="text"
              value={localSearch}
              onChange={(e) => setLocalSearch(e.target.value)}
              placeholder="Search findings, CVEs, endpoints, or affected assets..."
              className="w-full h-11 min-h-[44px] pl-10 pr-10 rounded-xl bg-[#F0FDF2] border border-[#E5E7EB] text-sm text-[#131E18] placeholder:text-[#6F7A71] focus:outline-none focus:ring-2 focus:ring-[#26734D] transition-all"
              aria-label="Search findings"
            />
            {localSearch && (
              <button
                type="button"
                onClick={() => {
                  setLocalSearch('');
                  updateParams({ search: null });
                }}
                className="absolute right-3 top-1/2 -translate-y-1/2 text-[#6F7A71] hover:text-[#131E18] min-w-[32px] min-h-[32px] flex items-center justify-center"
                aria-label="Clear search query"
              >
                <X size={16} />
              </button>
            )}
          </div>

          {/* Filter Dropdowns */}
          <div className="flex flex-wrap items-center gap-2">
            {/* Severity Filter */}
            <div className="relative">
              <select
                value={severityFilter}
                onChange={(e) => updateParams({ severity: e.target.value })}
                className="h-11 min-h-[44px] pl-3 pr-8 rounded-xl bg-[#F0FDF2] border border-[#E5E7EB] text-xs font-semibold text-[#131E18] appearance-none cursor-pointer focus:outline-none focus:ring-2 focus:ring-[#26734D]"
                aria-label="Filter by severity"
              >
                <option value="all">All Severities</option>
                <option value="critical">Critical ({counts.critical})</option>
                <option value="high">High ({counts.high})</option>
                <option value="medium">Medium ({counts.medium})</option>
                <option value="low">Low ({counts.low})</option>
                <option value="informational">Informational ({counts.informational})</option>
              </select>
              <div className="pointer-events-none absolute right-2.5 top-1/2 -translate-y-1/2 text-[#6F7A71]" aria-hidden="true">
                ▾
              </div>
            </div>

            {/* Asset Filter */}
            <div className="relative">
              <select
                value={assetFilter}
                onChange={(e) => updateParams({ asset: e.target.value })}
                className="h-11 min-h-[44px] pl-3 pr-8 rounded-xl bg-[#F0FDF2] border border-[#E5E7EB] text-xs font-semibold text-[#131E18] appearance-none cursor-pointer focus:outline-none focus:ring-2 focus:ring-[#26734D]"
                aria-label="Filter by asset"
              >
                <option value="all">All Assets</option>
                {(assetsEnvelope?.data ?? []).map((asset) => (
                  <option key={asset.id} value={asset.id}>
                    {asset.hostname}
                  </option>
                ))}
              </select>
              <div className="pointer-events-none absolute right-2.5 top-1/2 -translate-y-1/2 text-[#6F7A71]" aria-hidden="true">
                ▾
              </div>
            </div>

            {/* Status Filter */}
            <div className="relative">
              <select
                value={statusFilter}
                onChange={(e) => updateParams({ status: e.target.value })}
                className="h-11 min-h-[44px] pl-3 pr-8 rounded-xl bg-[#F0FDF2] border border-[#E5E7EB] text-xs font-semibold text-[#131E18] appearance-none cursor-pointer focus:outline-none focus:ring-2 focus:ring-[#26734D]"
                aria-label="Filter by status"
              >
                <option value="all">All Statuses</option>
                <option value="open">Open</option>
                <option value="in_progress">In Progress</option>
                <option value="resolved">Resolved</option>
                <option value="accepted">Accepted Risk</option>
              </select>
              <div className="pointer-events-none absolute right-2.5 top-1/2 -translate-y-1/2 text-[#6F7A71]" aria-hidden="true">
                ▾
              </div>
            </div>

            {/* Sort Dropdown */}
            <div className="relative">
              <select
                value={`${sortBy}:${sortDir}`}
                onChange={(e) => {
                  const [col, dir] = e.target.value.split(':');
                  updateParams({ sortBy: col, sortDir: dir });
                }}
                className="h-11 min-h-[44px] pl-3 pr-8 rounded-xl bg-[#F0FDF2] border border-[#E5E7EB] text-xs font-semibold text-[#131E18] appearance-none cursor-pointer focus:outline-none focus:ring-2 focus:ring-[#26734D]"
                aria-label="Sort findings"
              >
                <option value="severity:desc">Sort: Severity (High to Low)</option>
                <option value="severity:asc">Sort: Severity (Low to High)</option>
                <option value="date:desc">Sort: Date (Newest first)</option>
                <option value="date:asc">Sort: Date (Oldest first)</option>
                <option value="riskScore:desc">Sort: Risk Score / CVSS</option>
                <option value="title:asc">Sort: Title (A-Z)</option>
              </select>
              <div className="pointer-events-none absolute right-2.5 top-1/2 -translate-y-1/2 text-[#6F7A71]" aria-hidden="true">
                ▾
              </div>
            </div>
          </div>
        </div>

        {/* Active Filters Ribbon */}
        {hasActiveFilters && (
          <div className="flex flex-wrap items-center justify-between pt-2 border-t border-[#E5E7EB] gap-2">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-xs font-semibold text-[#6F7A71] uppercase">Active filters:</span>

              {searchQuery && (
                <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-[#EAF7ED] text-xs font-medium text-[#131E18]">
                  Search: <strong className="font-semibold">{searchQuery}</strong>
                  <button
                    type="button"
                    onClick={() => {
                      setLocalSearch('');
                      updateParams({ search: null });
                    }}
                    className="hover:text-[#BA1A1A] p-0.5 rounded focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-[#26734D]"
                    aria-label={`Remove search filter ${searchQuery}`}
                  >
                    <X size={13} aria-hidden="true" />
                  </button>
                </span>
              )}

              {severityFilter !== 'all' && (
                <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-[#EAF7ED] text-xs font-medium text-[#131E18]">
                  Severity: <strong className="font-semibold capitalize">{severityFilter}</strong>
                  <button
                    type="button"
                    onClick={() => updateParams({ severity: null })}
                    className="hover:text-[#BA1A1A] p-0.5 rounded focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-[#26734D]"
                    aria-label={`Remove severity filter ${severityFilter}`}
                  >
                    <X size={13} aria-hidden="true" />
                  </button>
                </span>
              )}

              {assetFilter !== 'all' && (
                <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-[#EAF7ED] text-xs font-medium text-[#131E18]">
                  Asset: <strong className="font-semibold">{assetFilter}</strong>
                  <button
                    type="button"
                    onClick={() => updateParams({ asset: null })}
                    className="hover:text-[#BA1A1A] p-0.5 rounded focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-[#26734D]"
                    aria-label={`Remove asset filter ${assetFilter}`}
                  >
                    <X size={13} aria-hidden="true" />
                  </button>
                </span>
              )}

              {statusFilter !== 'all' && (
                <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-[#EAF7ED] text-xs font-medium text-[#131E18]">
                  Status: <strong className="font-semibold capitalize">{statusFilter}</strong>
                  <button
                    type="button"
                    onClick={() => updateParams({ status: null })}
                    className="hover:text-[#BA1A1A] p-0.5 rounded focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-[#26734D]"
                    aria-label={`Remove status filter ${statusFilter}`}
                  >
                    <X size={13} aria-hidden="true" />
                  </button>
                </span>
              )}
            </div>

            <button
              type="button"
              onClick={handleClearFilters}
              className="inline-flex items-center gap-1 text-xs font-semibold text-[#005A37] hover:underline min-h-[36px] px-2 py-1"
              aria-label="Clear all active filters"
            >
              <RotateCcw size={12} aria-hidden="true" />
              <span>Clear all filters</span>
            </button>
          </div>
        )}
      </div>

      {/* ── Content Area: Loading, Error, Empty, or Table ────────── */}
      {isLoading ? (
        <div className="flex flex-col gap-3">
          <Skeleton className="h-14 w-full rounded-2xl" />
          <Skeleton className="h-16 w-full rounded-2xl" />
          <Skeleton className="h-16 w-full rounded-2xl" />
          <Skeleton className="h-16 w-full rounded-2xl" />
        </div>
      ) : isError ? (
        <ErrorState
          title="Failed to load vulnerability findings"
          message="Could not reach the security telemetry server. Please verify your connection or retry."
          onRetry={() => refetch()}
          retryLabel="Retry Findings"
        />
      ) : findings.length === 0 ? (
        <EmptyState
          icon={<ShieldAlert size={28} />}
          title="No vulnerability findings found"
          description={
            hasActiveFilters
              ? 'No security records matched your current query and filter configuration.'
              : 'Zero security exposures detected across this target inventory.'
          }
          action={
            hasActiveFilters ? (
              <Button variant="secondary" size="sm" onClick={handleClearFilters}>
                Clear filters
              </Button>
            ) : (
              <Link to="/assessments/new">
                <Button variant="primary" size="sm">
                  Run New Assessment
                </Button>
              </Link>
            )
          }
        />
      ) : (
        <div className="flex flex-col gap-4">
          <DataTable
            columns={columns}
            data={findings}
            keyField="id"
            renderMobileCard={renderMobileCard}
            ariaLabel="Vulnerability Findings Table"
          />

          {/* Pagination Controls */}
          {totalPages > 1 && (
            <div className="flex flex-col sm:flex-row items-center justify-between gap-3 pt-2">
              <span className="text-xs text-[#6F7A71]">
                Showing {(page - 1) * PAGE_SIZE + 1}–
                {Math.min(page * PAGE_SIZE, totalItems)} of {totalItems} findings
              </span>
              <Pagination
                currentPage={page}
                totalPages={totalPages}
                totalItems={totalItems}
                pageSize={PAGE_SIZE}
                onPageChange={(newPage) => updateParams({ page: String(newPage) })}
              />
            </div>
          )}
        </div>
      )}
    </div>
  );
}
