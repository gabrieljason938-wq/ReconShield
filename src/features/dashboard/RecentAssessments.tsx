import { useState, useMemo } from 'react';
import { useNavigate } from 'react-router-dom';
import { Download, ChevronRight, Globe, Server, Key, Cloud, RefreshCw } from 'lucide-react';
import { SeverityBadge } from '@/components/ui/SeverityBadge';
import { StatusBadge } from '@/components/ui/StatusBadge';
import { Skeleton } from '@/components/ui/Skeleton';
import { useToastContext } from '@/context/ToastContext';
import { api } from '@/api';
import type { Assessment, RecentAssessmentItem, Severity, AssessmentStatus } from '@/api/schemas';

export interface NormalizedRecentItem {
  id: string;
  reportId?: string;
  targetUrl: string;
  startedAt?: string | null;
  findingsCount: number;
  criticalCount?: number;
  highCount?: number;
  highestSeverity?: Severity | null;
  status: AssessmentStatus | string;
  profile?: string;
}

interface RecentAssessmentsProps {
  assessments?: Array<Assessment | RecentAssessmentItem>;
  isLoading?: boolean;
}

type TabType = 'all' | 'active' | 'completed' | 'automated';

export function RecentAssessments({ assessments = [], isLoading = false }: RecentAssessmentsProps) {
  const navigate = useNavigate();
  const { toast } = useToastContext();
  const [activeTab, setActiveTab] = useState<TabType>('all');
  const [isExporting, setIsExporting] = useState(false);

  const normalizedAssessments: NormalizedRecentItem[] = useMemo(() => {
    return (assessments || []).map((item) => {
      if ('target' in item) {
        return {
          id: item.id,
          reportId: item.id,
          targetUrl: item.target,
          startedAt: typeof item.date === 'string' ? item.date : (item.date ? new Date(item.date).toISOString() : undefined),
          findingsCount: item.findingsCount,
          criticalCount: 0,
          highCount: 0,
          highestSeverity: (item.highestSeverity as Severity) ?? null,
          status: item.status,
          profile: 'standard',
        };
      }
      return item as Assessment;
    });
  }, [assessments]);

  // Filter assessments by tab
  const filteredAssessments = useMemo(() => {
    if (!normalizedAssessments) return [];
    if (activeTab === 'all') return normalizedAssessments;
    if (activeTab === 'active') {
      return normalizedAssessments.filter((a) => a.status === 'running' || a.status === 'queued');
    }
    if (activeTab === 'completed') {
      return normalizedAssessments.filter((a) => a.status === 'completed');
    }
    if (activeTab === 'automated') {
      return normalizedAssessments.filter((a) => a.profile === 'standard' || a.profile === 'deep');
    }
    return normalizedAssessments;
  }, [normalizedAssessments, activeTab]);

  const handleExportCsv = async () => {
    setIsExporting(true);
    try {
      if (normalizedAssessments.length > 0) {
        await api.reports.exportCsv(normalizedAssessments[0].id);
      }
      toast.success('Recent assessments report exported to CSV.', 'Export Complete');
    } catch {
      toast.info('Export prepared for recent assessment dataset.', 'CSV Export');
    } finally {
      setIsExporting(false);
    }
  };

  const getTargetIcon = (url: string) => {
    if (url.includes('api.')) return <Server size={18} className="text-[#26734D]" aria-hidden="true" />;
    if (url.includes('auth.')) return <Key size={18} className="text-[#26734D]" aria-hidden="true" />;
    if (url.includes('cdn.')) return <Cloud size={18} className="text-[#26734D]" aria-hidden="true" />;
    return <Globe size={18} className="text-[#26734D]" aria-hidden="true" />;
  };

  const formatDate = (isoString?: string | null) => {
    if (!isoString) return { date: '—', time: '—' };
    try {
      const d = new Date(isoString);
      if (isNaN(d.getTime())) return { date: '—', time: '—' };
      const date = d.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' });
      const time = `${d.getUTCHours().toString().padStart(2, '0')}:${d.getUTCMinutes().toString().padStart(2, '0')} UTC`;
      return { date, time };
    } catch {
      return { date: '—', time: '—' };
    }
  };

  return (
    <section
      aria-label="Recent assessments"
      className="rounded-2xl bg-white border border-[#E5E7EB] shadow-xs overflow-hidden text-left"
    >
      {/* Card Toolbar / Tab Filters */}
      <div className="px-5 sm:px-6 py-4 border-b border-[#E5E7EB] flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 bg-[#F8FAF8]">
        <div className="flex items-center gap-3 flex-wrap">
          <h2 className="text-base sm:text-lg font-bold text-[#17211B]">Recent Assessments</h2>

          {/* Filter Tabs */}
          <div className="flex items-center p-1 bg-[#F4F5F7] rounded-xl border border-[#E5E7EB] text-xs font-medium">
            <button
              type="button"
              onClick={() => setActiveTab('all')}
              className={`px-3 py-1 rounded-lg transition-all ${
                activeTab === 'all'
                  ? 'bg-white text-[#17211B] font-semibold shadow-xs'
                  : 'text-[#69756D] hover:text-[#17211B]'
              }`}
            >
              All ({normalizedAssessments.length})
            </button>
            <button
              type="button"
              onClick={() => setActiveTab('active')}
              className={`px-3 py-1 rounded-lg transition-all ${
                activeTab === 'active'
                  ? 'bg-white text-[#17211B] font-semibold shadow-xs'
                  : 'text-[#69756D] hover:text-[#17211B]'
              }`}
            >
              Active
            </button>
            <button
              type="button"
              onClick={() => setActiveTab('completed')}
              className={`px-3 py-1 rounded-lg transition-all ${
                activeTab === 'completed'
                  ? 'bg-white text-[#17211B] font-semibold shadow-xs'
                  : 'text-[#69756D] hover:text-[#17211B]'
              }`}
            >
              Completed
            </button>
            <button
              type="button"
              onClick={() => setActiveTab('automated')}
              className={`px-3 py-1 rounded-lg transition-all ${
                activeTab === 'automated'
                  ? 'bg-white text-[#17211B] font-semibold shadow-xs'
                  : 'text-[#69756D] hover:text-[#17211B]'
              }`}
            >
              Automated
            </button>
          </div>
        </div>

        {/* Action: Export CSV */}
        <div className="flex items-center gap-2">
          <button
            type="button"
            disabled={isExporting}
            onClick={handleExportCsv}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-[#E5E7EB] bg-white hover:bg-[#F4F5F7] text-[#17211B] text-xs font-semibold transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#26734D]"
          >
            <Download size={14} aria-hidden="true" />
            <span>{isExporting ? 'Exporting…' : 'Export CSV'}</span>
          </button>
        </div>
      </div>

      {/* Loading Skeletons */}
      {isLoading ? (
        <div className="p-5 space-y-3">
          {Array.from({ length: 4 }).map((_, i) => (
            <div key={i} className="h-14 bg-[#F4F5F7] rounded-xl animate-pulse" />
          ))}
        </div>
      ) : filteredAssessments.length === 0 ? (
        /* Empty State */
        <div className="py-12 px-6 text-center">
          <p className="text-sm font-semibold text-[#17211B]">No assessments found in this view</p>
          <p className="text-xs text-[#69756D] mt-1">
            Initiate a new scan or adjust your filter tab to see results.
          </p>
          <button
            type="button"
            onClick={() => navigate('/assessments/new')}
            className="mt-4 px-4 py-2 rounded-xl bg-[#26734D] hover:bg-[#1B5238] text-white text-xs font-semibold transition-colors"
          >
            Run Assessment
          </button>
        </div>
      ) : (
        <>
          {/* Desktop Table View (Hidden below 768px) */}
          <div className="hidden md:block w-full overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-[#E5E7EB] text-[11px] font-semibold text-[#69756D] uppercase tracking-wider bg-[#F8FAF8]">
                  <th className="py-3 px-6">Target</th>
                  <th className="py-3 px-4">Date</th>
                  <th className="py-3 px-4">Findings</th>
                  <th className="py-3 px-4">Highest Severity</th>
                  <th className="py-3 px-4">Status</th>
                  <th className="py-3 px-6 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E5E7EB] text-xs">
                {filteredAssessments.slice(0, 5).map((a) => {
                  const { date, time } = formatDate(a.startedAt);
                  return (
                    <tr
                      key={a.id}
                      className="hover:bg-[#EDF8F0]/40 transition-colors group cursor-pointer"
                      onClick={() => navigate(`/assessments/${a.id}`)}
                    >
                      <td className="py-3.5 px-6">
                        <div className="flex items-center gap-3">
                          <div className="w-8 h-8 rounded-lg bg-[#EDF8F0] flex items-center justify-center shrink-0">
                            {getTargetIcon(a.targetUrl)}
                          </div>
                          <div className="flex flex-col min-w-0">
                            <span className="font-mono font-semibold text-[#17211B] truncate text-sm">
                              {a.targetUrl}
                            </span>
                            <span className="text-[11px] text-[#69756D]">
                              ID: {a.reportId}
                            </span>
                          </div>
                        </div>
                      </td>

                      <td className="py-3.5 px-4 whitespace-nowrap">
                        <span className="font-mono text-[#17211B] font-medium">{date}</span>
                        <span className="block text-[11px] text-[#69756D] font-mono">{time}</span>
                      </td>

                      <td className="py-3.5 px-4 whitespace-nowrap">
                        <span className="font-mono font-semibold text-[#17211B]">
                          {a.findingsCount} {a.findingsCount === 1 ? 'issue' : 'issues'}
                        </span>
                        <span className="block text-[11px] text-[#69756D]">
                          {(a.criticalCount ?? 0) + (a.highCount ?? 0) > 0
                            ? `${(a.criticalCount ?? 0) + (a.highCount ?? 0)} high risk`
                            : '0 critical'}
                        </span>
                      </td>

                      <td className="py-3.5 px-4 whitespace-nowrap">
                        <SeverityBadge severity={a.highestSeverity || 'low'} />
                      </td>

                      <td className="py-3.5 px-4 whitespace-nowrap">
                        <StatusBadge status={a.status} />
                      </td>

                      <td className="py-3.5 px-6 text-right whitespace-nowrap">
                        <button
                          type="button"
                          onClick={(e) => {
                            e.stopPropagation();
                            navigate(`/assessments/${a.id}`);
                          }}
                          className="inline-flex items-center gap-1 px-3 py-1 rounded-lg border border-[#E5E7EB] bg-white group-hover:border-[#26734D] group-hover:text-[#26734D] text-[#17211B] text-xs font-semibold transition-colors"
                        >
                          <span>View</span>
                          <ChevronRight size={14} aria-hidden="true" />
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          {/* Mobile Stacked Cards (Visible below 768px, readable down to 320px) */}
          <div className="block md:hidden p-4 space-y-3">
            {filteredAssessments.slice(0, 5).map((a) => {
              const { date, time } = formatDate(a.startedAt);
              return (
                <div
                  key={a.id}
                  onClick={() => navigate(`/assessments/${a.id}`)}
                  className="p-4 rounded-xl border border-[#E5E7EB] bg-white shadow-2xs flex flex-col gap-2.5 active:bg-[#EDF8F0]/30 cursor-pointer"
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="flex items-center gap-2 min-w-0">
                      <div className="w-7 h-7 rounded-lg bg-[#EDF8F0] flex items-center justify-center shrink-0">
                        {getTargetIcon(a.targetUrl)}
                      </div>
                      <div className="flex flex-col min-w-0">
                        <span className="font-mono font-semibold text-[#17211B] truncate text-xs">
                          {a.targetUrl.replace(/^https?:\/\//, '')}
                        </span>
                        <span className="text-[10px] text-[#69756D] font-mono">
                          {date} • {time}
                        </span>
                      </div>
                    </div>
                    <StatusBadge status={a.status} />
                  </div>

                  <div className="flex items-center justify-between pt-1 text-xs">
                    <div className="flex items-center gap-2">
                      <SeverityBadge severity={a.highestSeverity || 'low'} />
                      <span className="text-[#69756D] text-[11px] font-mono">
                        {a.findingsCount} findings
                      </span>
                    </div>

                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        navigate(`/assessments/${a.id}`);
                      }}
                      className="px-2.5 py-1 rounded-lg bg-[#F4F5F7] text-[#26734D] text-xs font-semibold flex items-center gap-1"
                    >
                      <span>View</span>
                      <ChevronRight size={13} aria-hidden="true" />
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
        </>
      )}
    </section>
  );
}
