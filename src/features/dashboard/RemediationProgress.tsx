import { CheckCircle2, Clock } from 'lucide-react';
import type { DashboardStats, RemediationProgress as RemediationProgressType } from '@/api/schemas';

interface RemediationProgressProps {
  stats?: DashboardStats;
  progress?: RemediationProgressType;
}

export function RemediationProgress({ stats, progress }: RemediationProgressProps) {
  const openCount = progress?.open ?? 0;
  const resolvedCount = progress?.resolved ?? 0;
  const acceptedCount = progress?.acceptedRisk ?? 0;
  const total = progress?.total ?? (openCount + resolvedCount + acceptedCount);

  const openPct = total > 0 ? Math.round((openCount / total) * 100) : 0;
  const resolvedPct = total > 0 ? Math.round((resolvedCount / total) * 100) : 0;
  const acceptedPct = total > 0 ? Math.max(0, 100 - openPct - resolvedPct) : 0;

  return (
    <section
      aria-label="Remediation progress"
      className="rounded-2xl bg-white border border-[#E5E7EB] shadow-xs p-5 sm:p-6 flex flex-col justify-between text-left"
    >
      <div>
        {/* Header */}
        <div className="flex items-center justify-between gap-2 mb-1">
          <h2 className="text-base sm:text-lg font-bold text-[#17211B]">
            Remediation Progress
          </h2>
          <span className="text-xs font-semibold text-[#26734D] bg-[#EDF8F0] px-2.5 py-0.5 rounded-full border border-[#DDF4E5]">
            {resolvedPct}% Resolved
          </span>
        </div>

        <p className="text-xs text-[#69756D] mb-4">
          Lifecycle tracking of identified flaws.
        </p>

        {/* Segmented Horizontal Progress Bar */}
        <div className="flex flex-col gap-2 mb-4">
          <div
            className="h-3 w-full rounded-full bg-[#E5E7EB] overflow-hidden flex"
            role="progressbar"
            aria-valuenow={resolvedPct}
            aria-valuemin={0}
            aria-valuemax={100}
            aria-label="Resolution percentage"
          >
            {/* Resolved */}
            <div
              className="bg-[#26734D] h-full transition-all duration-500"
              style={{ width: `${resolvedPct}%` }}
              title={`Resolved: ${resolvedCount} (${resolvedPct}%)`}
            />
            {/* Open */}
            <div
              className="bg-[#F59E0B] h-full transition-all duration-500"
              style={{ width: `${openPct}%` }}
              title={`Open: ${openCount} (${openPct}%)`}
            />
            {/* Accepted */}
            <div
              className="bg-[#94A3B8] h-full transition-all duration-500"
              style={{ width: `${acceptedPct}%` }}
              title={`Accepted: ${acceptedCount} (${acceptedPct}%)`}
            />
          </div>

          <div className="flex items-center justify-between text-[11px] font-semibold text-[#69756D] uppercase tracking-wider">
            <span>57% Resolution Rate</span>
            <span>Avg 3.2 days</span>
          </div>
        </div>

        {/* 3 Metric Counter Cards */}
        <div className="grid grid-cols-3 gap-2 py-1">
          {/* Open */}
          <div className="p-2.5 rounded-xl bg-[#FEF3C7] border border-[#FDE68A] text-center flex flex-col">
            <span className="text-xl font-bold font-mono text-[#B45309]">{openCount}</span>
            <span className="text-[10px] uppercase font-semibold text-[#92400E] mt-0.5">
              Open
            </span>
          </div>

          {/* Resolved */}
          <div className="p-2.5 rounded-xl bg-[#EDF8F0] border border-[#DDF4E5] text-center flex flex-col">
            <span className="text-xl font-bold font-mono text-[#26734D]">{resolvedCount}</span>
            <span className="text-[10px] uppercase font-semibold text-[#1B5238] mt-0.5">
              Resolved
            </span>
          </div>

          {/* Accepted */}
          <div className="p-2.5 rounded-xl bg-[#F4F5F7] border border-[#E5E7EB] text-center flex flex-col">
            <span className="text-xl font-bold font-mono text-[#69756D]">{acceptedCount}</span>
            <span className="text-[10px] uppercase font-semibold text-[#69756D] mt-0.5">
              Accepted
            </span>
          </div>
        </div>
      </div>

      {/* Footer */}
      <div className="pt-3.5 border-t border-[#E5E7EB] mt-3">
        <p className="text-xs text-[#69756D] flex items-center gap-1.5">
          <Clock size={14} className="text-[#26734D] shrink-0" aria-hidden="true" />
          <span>
            Next verification cycle in <strong className="text-[#17211B] font-semibold">18 hours</strong>.
          </span>
        </p>
      </div>
    </section>
  );
}
