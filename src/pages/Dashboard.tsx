import { useNavigate } from 'react-router-dom';
import { Plus, Shield, RefreshCw } from 'lucide-react';
import {
  useDashboardSummary,
  useSeverityDistribution,
  useRecentAssessments,
  useRemediationProgress,
} from '@/api/hooks/useDashboard';
import {
  KpiMetrics,
  SecurityPostureGauge,
  VulnerabilityDistribution,
  RemediationProgress,
  RecentAssessments,
  HighRiskAlertCard,
} from '@/features/dashboard';
import { EmptyState } from '@/components/ui/EmptyState';
import { ErrorState } from '@/components/ui/ErrorState';
import { Skeleton } from '@/components/ui/Skeleton';

export default function Dashboard() {
  const navigate = useNavigate();

  // Connected to the four discrete /api/dashboard endpoints
  const summaryQuery = useDashboardSummary();
  const distributionQuery = useSeverityDistribution();
  const recentQuery = useRecentAssessments(5);
  const remediationQuery = useRemediationProgress();

  const isMock =
    summaryQuery.data?.isMock ??
    distributionQuery.data?.isMock ??
    (import.meta.env.VITE_USE_MOCK === 'true');

  const summary = summaryQuery.data?.data;
  const distribution = distributionQuery.data?.data;
  const recentAssessments = recentQuery.data?.data || [];
  const remediation = remediationQuery.data?.data;

  const isLoading =
    summaryQuery.isLoading ||
    distributionQuery.isLoading ||
    recentQuery.isLoading ||
    remediationQuery.isLoading;

  const isError =
    summaryQuery.isError ||
    distributionQuery.isError ||
    recentQuery.isError ||
    remediationQuery.isError;

  const isForbidden =
    (summaryQuery.error as any)?.statusCode === 403 ||
    (distributionQuery.error as any)?.statusCode === 403;

  const isEmpty =
    !isLoading && !isError && summary !== undefined && summary.totalAssessments === 0;

  const handleRetry = () => {
    summaryQuery.refetch();
    distributionQuery.refetch();
    recentQuery.refetch();
    remediationQuery.refetch();
  };

  const activeTargetUrl = recentAssessments.length > 0 ? recentAssessments[0].target : undefined;

  return (
    <div className="flex flex-col gap-6 w-full text-left">
      {/* 1. Page Header */}
      <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
        <div className="flex flex-col gap-1.5">
          <div className="flex items-center gap-2.5 flex-wrap">
            <h1 className="text-2xl sm:text-3xl font-bold text-[#17211B] tracking-tight">
              Security Overview
            </h1>

            {/* Show "Demo data" tag ONLY when mock mode is active */}
            {isMock && (
              <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[11px] font-semibold tracking-wide bg-[#EDF8F0] text-[#26734D] border border-[#DDF4E5]">
                <span className="w-1.5 h-1.5 rounded-full bg-[#26734D]" />
                Demo data
              </span>
            )}

            {activeTargetUrl && (
              <span className="hidden sm:inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-md text-[11px] font-mono text-[#69756D] bg-[#E4F1E7]/60 truncate max-w-xs">
                TARGET: {activeTargetUrl}
              </span>
            )}
          </div>

          <p className="text-xs sm:text-sm text-[#69756D] max-w-2xl leading-relaxed">
            Monitor your assets, understand security risks, and track remediation progress across attack surfaces.
          </p>
        </div>

        {/* Quick Action Button */}
        <div className="flex items-center gap-2.5 flex-wrap">
          <button
            type="button"
            onClick={() => navigate('/assessments/new')}
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-[#26734D] hover:bg-[#1B5238] text-white text-xs sm:text-sm font-semibold shadow-xs transition-all active:scale-[0.98] min-h-[44px] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#26734D] focus-visible:ring-offset-2"
          >
            <Plus size={16} aria-hidden="true" />
            <span>New Assessment</span>
          </button>
        </div>
      </div>

      {/* 2. Error State with Retry */}
      {isError ? (
        <ErrorState
          title={isForbidden ? 'Access Restricted' : 'Failed to load dashboard metrics'}
          message={
            isForbidden
              ? 'You do not have permission to view security dashboard metrics under your current account role.'
              : 'Could not retrieve security posture and findings data. Please check your connection and retry.'
          }
          onRetry={handleRetry}
          retryLabel="Try Again"
        />
      ) : isEmpty ? (
        /* 3. Empty State for user with 0 assessments */
        <EmptyState
          icon={<Shield size={28} />}
          title="No assessments found"
          description="You haven't initiated any attack surface assessments yet. Start your first automated perimeter security scan to evaluate vulnerabilities."
          action={
            <button
              type="button"
              onClick={() => navigate('/assessments/new')}
              className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-[#26734D] hover:bg-[#1B5238] text-white text-xs sm:text-sm font-semibold transition-colors"
            >
              <Plus size={16} aria-hidden="true" />
              <span>Create Your First Assessment</span>
            </button>
          }
        />
      ) : (
        /* 4. Loaded Dashboard Content */
        <div className="flex flex-col gap-6 w-full">
          {/* Mobile High-Risk Urgent Alert Card */}
          <div className="block lg:hidden">
            <HighRiskAlertCard count={summary?.highRiskFindings ?? 0} />
          </div>

          {/* KPI Metric Cards Row */}
          <KpiMetrics summary={summary} isLoading={isLoading} />

          {/* Analytical Diagnostics Row */}
          {isLoading ? (
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
              <div className="lg:col-span-5 h-72 rounded-2xl bg-white border border-[#E5E7EB] p-6 animate-pulse" />
              <div className="lg:col-span-4 h-72 rounded-2xl bg-white border border-[#E5E7EB] p-6 animate-pulse" />
              <div className="lg:col-span-3 h-72 rounded-2xl bg-white border border-[#E5E7EB] p-6 animate-pulse" />
            </div>
          ) : (
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
              {/* Security Posture Gauge (5 cols / ~42%) */}
              <div className="lg:col-span-5">
                <SecurityPostureGauge
                  postureScore={summary?.postureScore}
                  postureScoreReason={summary?.postureScoreReason}
                  targetBaseline={activeTargetUrl}
                />
              </div>

              {/* Vulnerability Distribution (4 cols / ~33%) */}
              <div className="lg:col-span-4">
                <VulnerabilityDistribution distribution={distribution} />
              </div>

              {/* Remediation Progress (3 cols / ~25%) */}
              <div className="lg:col-span-3">
                <RemediationProgress progress={remediation} />
              </div>
            </div>
          )}

          {/* Recent Assessments Table / Cards */}
          <RecentAssessments
            assessments={recentAssessments}
            isLoading={recentQuery.isLoading}
          />
        </div>
      )}
    </div>
  );
}
