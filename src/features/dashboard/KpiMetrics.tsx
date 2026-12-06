import { TrendingUp, Globe, ShieldAlert, AlertTriangle, CheckCircle2 } from 'lucide-react';
import { MetricCard } from '@/components/ui/MetricCard';
import { SkeletonCard } from '@/components/ui/States';
import type { DashboardStats, DashboardSummary } from '@/api/schemas';

interface KpiMetricsProps {
  stats?: DashboardStats;
  summary?: DashboardSummary;
  isLoading?: boolean;
}

export function KpiMetrics({ stats, summary, isLoading }: KpiMetricsProps) {
  if (isLoading || (!stats && !summary)) {
    return (
      <section aria-label="Key security metrics" className="grid grid-cols-2 lg:grid-cols-4 gap-3 sm:gap-4">
        {Array.from({ length: 4 }).map((_, i) => (
          <SkeletonCard key={i} />
        ))}
      </section>
    );
  }

  const totalAssessments = summary?.totalAssessments ?? stats?.totalAssessments ?? 0;
  const assetsDiscovered = summary?.assetsDiscovered ?? stats?.assetsDiscovered ?? 0;
  const vulnerabilitiesFound = summary?.vulnerabilitiesFound ?? stats?.findingsCount ?? 0;
  const highRiskFindings = summary?.highRiskFindings ?? stats?.highRiskFindings ?? 0;
  const newAssessmentsTrend = stats?.newAssessmentsThisMonth !== undefined ? `+${stats.newAssessmentsThisMonth} this mo` : undefined;
  const newAssetsTrend = stats?.newAssetsThisMonth !== undefined ? `+${stats.newAssetsThisMonth} new` : undefined;
  const activeScans = stats?.activeScans ?? 0;

  return (
    <section aria-label="Key security metrics" className="grid grid-cols-2 lg:grid-cols-4 gap-3 sm:gap-4">
      {/* 1. Total Assessments (Deep Green Hero Card) */}
      <MetricCard
        variant="deep-green"
        title="Total Assessments"
        value={totalAssessments}
        subtitle="Continuous scanning active"
        trend={newAssessmentsTrend ? {
          value: newAssessmentsTrend,
          positive: true,
        } : undefined}
        badge={
          <span className="w-8 h-8 rounded-lg bg-white/10 text-[#A6F3C4] flex items-center justify-center">
            <CheckCircle2 size={18} aria-hidden="true" />
          </span>
        }
        footer={
          <div className="flex items-center justify-between text-xs text-[#DDF4E5]">
            <span>Assessments performed</span>
            <span className="font-mono text-[11px] text-[#A6F3C4]">ReconShield Engine</span>
          </div>
        }
      />

      {/* 2. Assets Discovered (White Card) */}
      <MetricCard
        variant="white"
        title="Assets Discovered"
        value={assetsDiscovered}
        subtitle="Perimeter inventory"
        trend={newAssetsTrend ? {
          value: newAssetsTrend,
          positive: true,
        } : undefined}
        badge={
          <span className="w-8 h-8 rounded-lg bg-[#EDF8F0] text-[#26734D] flex items-center justify-center">
            <Globe size={18} aria-hidden="true" />
          </span>
        }
        footer={
          <div className="flex items-center justify-between text-xs text-[#69756D]">
            <span>Hosts &amp; subdomains</span>
            <span className="font-mono text-[11px] text-[#26734D] font-semibold">Live Monitored</span>
          </div>
        }
      />

      {/* 3. Vulnerabilities Found (White Card) */}
      <MetricCard
        variant="white"
        title="Vulnerabilities Found"
        value={vulnerabilitiesFound}
        subtitle={`Across ${assetsDiscovered} target assets`}
        badge={
          <span className="w-8 h-8 rounded-lg bg-[#EDF8F0] text-[#26734D] flex items-center justify-center">
            <ShieldAlert size={18} aria-hidden="true" />
          </span>
        }
        footer={
          <div className="flex items-center justify-between text-xs text-[#69756D]">
            <span>Active findings</span>
            <span className="font-mono text-[11px] bg-[#EDF8F0] text-[#26734D] px-2 py-0.5 rounded-full font-semibold">
              {activeScans} active scan{activeScans === 1 ? '' : 's'}
            </span>
          </div>
        }
      />

      {/* 4. High-Risk Findings (White Card with Urgent Warning) */}
      <MetricCard
        variant="white"
        title="High-Risk Findings"
        value={<span className="text-[#991B1B] font-mono">{highRiskFindings}</span>}
        subtitle="Priority remediation queue"
        badge={
          <span className="w-8 h-8 rounded-lg bg-[#FEE2E2] text-[#DC2626] flex items-center justify-center">
            <AlertTriangle size={18} aria-hidden="true" />
          </span>
        }
        footer={
          <div className="flex items-center justify-between text-xs text-[#69756D]">
            <span>Require investigation</span>
            <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold bg-[#FEE2E2] text-[#991B1B] border border-[#FECACA]">
              <span className="w-1.5 h-1.5 rounded-full bg-[#DC2626]" />
              Immediate attention
            </span>
          </div>
        }
      />
    </section>
  );
}
