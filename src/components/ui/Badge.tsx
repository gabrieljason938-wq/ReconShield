export { SeverityBadge, type SeverityBadgeProps, type SeverityLevel } from './SeverityBadge';
export { StatusBadge, type StatusBadgeProps, type StatusVariant } from './StatusBadge';
export { VerificationBadge, type VerificationBadgeProps, type VerificationState } from './VerificationBadge';

// ─────────────────────────────────────────────
// DemoBadge — shown in UI when mock mode is on
// ─────────────────────────────────────────────
export function DemoBadge() {
  return (
    <span
      className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[11px] font-semibold tracking-wide bg-[#EDF8F0] text-[#26734D] border border-[#DDF4E5]"
      role="status"
      aria-label="Demo data mode active"
    >
      <span className="w-1.5 h-1.5 rounded-full bg-[#26734D] animate-pulse" aria-hidden="true" />
      Demo data
    </span>
  );
}

// ─────────────────────────────────────────────
// TargetBadge — mono pill showing target
// ─────────────────────────────────────────────
interface TargetBadgeProps {
  reportId?: string;
  target?: string;
}
export function TargetBadge({ reportId, target }: TargetBadgeProps) {
  const text = reportId ? `TARGET: ${reportId}` : target ?? '';
  return (
    <span className="hidden sm:inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-md text-[11px] font-mono text-[#69756D] bg-[#E4F1E7] border border-[#BFC9C0]">
      {text}
    </span>
  );
}

// ─────────────────────────────────────────────
// ShieldIcon (inline SVG logo mark)
// ─────────────────────────────────────────────
export function ShieldIcon({ className }: { className?: string }) {
  return (
    <svg
      className={className}
      fill="none"
      viewBox="0 0 24 24"
      stroke="currentColor"
      strokeWidth={2}
      aria-hidden="true"
    >
      <path
        strokeLinecap="round"
        strokeLinejoin="round"
        d="M9 12.75L11.25 15 15 9.75m-3-7.036A11.959 11.959 0 013.598 6 11.99 11.99 0 003 9.749c0 5.592 3.824 10.29 9 11.623 5.176-1.332 9-6.03 9-11.622 0-1.31-.21-2.571-.598-3.751h-.152c-3.196 0-6.1-1.248-8.25-3.285z"
      />
    </svg>
  );
}
