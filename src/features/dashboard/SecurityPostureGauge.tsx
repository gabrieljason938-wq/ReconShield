import { useNavigate } from 'react-router-dom';
import { HelpCircle, ArrowRight, ShieldCheck } from 'lucide-react';
import type { DashboardStats } from '@/api/schemas';

interface SecurityPostureGaugeProps {
  stats?: DashboardStats;
  postureScore?: number | null;
  postureScoreReason?: string | null;
  targetBaseline?: string;
}

export function SecurityPostureGauge({ stats, postureScore, postureScoreReason, targetBaseline }: SecurityPostureGaugeProps) {
  const navigate = useNavigate();

  const rawScore = postureScore !== undefined ? postureScore : stats?.securityPostureScore;
  const isScoreAvailable = rawScore !== null && rawScore !== undefined;
  const score = isScoreAvailable ? rawScore : 0;

  const label = isScoreAvailable
    ? (score >= 80 ? 'Resilient' : score >= 50 ? 'Moderate' : 'At Risk')
    : (postureScoreReason || 'Not enough data');

  const rank = isScoreAvailable
    ? (stats?.postureRank || (score >= 80 ? 'Optimal Posture' : score >= 50 ? 'Moderate Posture' : 'Needs Attention'))
    : 'Not enough data';

  // SVG Gauge calculations
  // Semi-circle radius = 78; circumference of full circle = 2 * PI * 78 ≈ 490.08
  // Semi-circle arc length = PI * 78 ≈ 245
  const arcLength = 245;
  const progressDash = isScoreAvailable
    ? Math.min(arcLength, Math.max(0, (score / 100) * arcLength))
    : 0;

  return (
    <section
      aria-label="Security posture score"
      className="rounded-2xl bg-white border border-[#E5E7EB] shadow-xs p-5 sm:p-6 flex flex-col justify-between text-left"
    >
      <div>
        {/* Header */}
        <div className="flex items-center justify-between gap-2 mb-2">
          <div className="flex items-center gap-1.5">
            <h2 className="text-base sm:text-lg font-bold text-[#17211B]">Security Posture</h2>
            <span
              className="text-[#69756D] hover:text-[#17211B] cursor-help transition-colors"
              title="Composite score calculated from CVSS severity weighted vectors and asset exposure level"
            >
              <HelpCircle size={15} aria-hidden="true" />
            </span>
          </div>

          <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-[#EDF8F0] text-[#26734D] border border-[#DDF4E5] shrink-0">
            <ShieldCheck size={13} aria-hidden="true" />
            <span>{rank}</span>
          </span>
        </div>

        <p className="text-xs text-[#69756D] leading-relaxed">
          Illustrative aggregate score derived from latest automated policy checks and live exposure scans.
        </p>

        {/* Semi-Circular Radial Gauge */}
        <div className="flex flex-col items-center justify-center pt-4 pb-2 relative">
          <div className="relative w-56 h-32 flex items-end justify-center overflow-hidden">
            <svg
              className="w-56 h-56 transform -rotate-180"
              viewBox="0 0 200 200"
              aria-hidden="true"
            >
              {/* Background track arc */}
              <circle
                cx="100"
                cy="100"
                fill="none"
                r="78"
                stroke="#E5E7EB"
                strokeWidth="16"
                strokeDasharray={`${arcLength} ${arcLength}`}
                strokeLinecap="round"
              />
              {/* Graded progress arc */}
              <circle
                cx="100"
                cy="100"
                fill="none"
                r="78"
                stroke="#26734D"
                strokeWidth="16"
                strokeDasharray={`${progressDash} ${arcLength}`}
                strokeLinecap="round"
                className="transition-all duration-1000 ease-out"
              />
            </svg>

            {/* Score in center */}
            <div className="absolute bottom-2 flex flex-col items-center text-center">
              <div className="flex items-baseline gap-1">
                <span className="text-4xl font-extrabold tracking-tight text-[#17211B] font-mono">
                  {isScoreAvailable ? score : 'N/A'}
                </span>
                {isScoreAvailable && <span className="text-sm text-[#69756D] font-semibold">/ 100</span>}
              </div>
              <span className="text-[11px] uppercase tracking-wider text-[#26734D] font-bold">
                {label}
              </span>
            </div>
          </div>

          {/* Scale labels */}
          <div className="w-full flex justify-between px-4 sm:px-6 text-[10px] sm:text-xs text-[#69756D] font-mono mt-1">
            <span>0 (At Risk)</span>
            <span>50 (Moderate)</span>
            <span>100 (Optimal)</span>
          </div>

          <p className="text-[11px] sm:text-xs text-[#69756D] text-center mt-3 italic">
            {isScoreAvailable
              ? 'Illustrative aggregate score derived from latest automated policy checks and live exposure scans.'
              : (postureScoreReason || 'Not enough data: at least 3 security checks must be evaluated to calculate posture score.')}
          </p>
        </div>
      </div>

      {/* Target Baseline & Details Action */}
      <div className="pt-3.5 border-t border-[#E5E7EB] mt-2 flex items-center justify-between gap-3">
        <div className="flex flex-col min-w-0">
          <span className="text-[10px] text-[#69756D] uppercase font-semibold tracking-wider">
            Target Baseline
          </span>
          <span className="text-xs font-mono text-[#17211B] truncate font-medium">
            {targetBaseline || 'RS Perimeter Inventory'}
          </span>
        </div>

        <button
          type="button"
          onClick={() => navigate('/assessments')}
          className="inline-flex items-center gap-1 text-xs font-semibold text-[#26734D] hover:text-[#1B5238] hover:underline whitespace-nowrap focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-[#26734D] rounded"
        >
          <span>View Details</span>
          <ArrowRight size={13} aria-hidden="true" />
        </button>
      </div>
    </section>
  );
}
