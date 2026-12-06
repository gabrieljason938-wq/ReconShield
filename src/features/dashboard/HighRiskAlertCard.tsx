import { useNavigate } from 'react-router-dom';
import { AlertOctagon, ArrowRight } from 'lucide-react';

interface HighRiskAlertCardProps {
  count?: number;
  className?: string;
}

export function HighRiskAlertCard({ count = 3, className = '' }: HighRiskAlertCardProps) {
  const navigate = useNavigate();

  if (count <= 0) return null;

  return (
    <div
      role="region"
      aria-label="High-risk security alert"
      className={`bg-[#FEE2E2] border border-[#FECACA] text-[#991B1B] p-4 rounded-2xl flex flex-col gap-3 shadow-xs transition-all ${className}`}
    >
      <div className="flex items-start gap-3">
        <div className="w-10 h-10 rounded-xl bg-white text-[#DC2626] flex items-center justify-center shrink-0 shadow-xs">
          <AlertOctagon size={22} aria-hidden="true" />
        </div>
        <div className="flex-1 min-w-0">
          <div className="flex items-center justify-between gap-2">
            <span className="font-bold text-sm sm:text-base text-[#991B1B]">
              {count} High-Risk Findings
            </span>
            <span className="bg-[#DC2626] text-white text-[10px] font-bold px-2 py-0.5 rounded-full uppercase tracking-wider">
              URGENT
            </span>
          </div>
          <p className="text-xs text-[#991B1B]/90 mt-1 leading-relaxed">
            Require immediate investigation &amp; remediation to prevent perimeter exposure.
          </p>
        </div>
      </div>

      <div className="flex justify-end pt-1">
        <button
          type="button"
          onClick={() => navigate('/vulnerabilities?severity=high')}
          className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg bg-white text-[#DC2626] hover:bg-[#FEF2F2] font-semibold text-xs transition-colors shadow-2xs focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#DC2626]"
        >
          <span>Review Findings</span>
          <ArrowRight size={14} aria-hidden="true" />
        </button>
      </div>
    </div>
  );
}
