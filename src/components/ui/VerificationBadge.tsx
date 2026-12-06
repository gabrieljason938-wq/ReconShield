import * as React from 'react';
import { ShieldAlert, Search, HelpCircle, CheckCircle } from 'lucide-react';
import { cn } from '../../lib/utils';

export type VerificationState = 'confirmed' | 'potential' | 'unverified' | 'in_scope';

interface VerificationVisualConfig {
  defaultLabel: string;
  Icon: React.ElementType;
  className: string;
}

const VERIFICATION_CONFIG: Record<VerificationState, VerificationVisualConfig> = {
  confirmed: {
    defaultLabel: 'CONFIRMED',
    Icon: ShieldAlert,
    className: 'bg-[#BA1A1A] text-white border-[#93000A]',
  },
  potential: {
    defaultLabel: 'POTENTIAL MATCH',
    Icon: Search,
    className: 'bg-[#FEF3C7] text-[#B45309] border-[#FDE68A]',
  },
  unverified: {
    defaultLabel: 'UNVERIFIED',
    Icon: HelpCircle,
    className: 'bg-[#F1F5F9] text-[#617188] border-[#E2E8F0]',
  },
  in_scope: {
    defaultLabel: 'IN AUDIT SCOPE',
    Icon: CheckCircle,
    className: 'bg-[#DDF4E5] text-[#26734D] border-[#B3EDC9]',
  },
};

export interface VerificationBadgeProps extends React.HTMLAttributes<HTMLSpanElement> {
  status: VerificationState;
  label?: string;
  size?: 'sm' | 'md';
  showIcon?: boolean;
}

export function VerificationBadge({
  status,
  label,
  size = 'md',
  showIcon = true,
  className,
  ...props
}: VerificationBadgeProps) {
  const config = VERIFICATION_CONFIG[status] || VERIFICATION_CONFIG.unverified;
  const { defaultLabel, Icon, className: variantClass } = config;
  const displayLabel = label || defaultLabel;

  const sizeStyles = {
    sm: 'px-2 py-0.5 text-[10px] gap-1',
    md: 'px-2.5 py-1 text-[11px] gap-1.5',
  };

  return (
    <span
      role="status"
      aria-label={`Verification: ${displayLabel}`}
      className={cn(
        'inline-flex items-center font-mono font-bold tracking-wider rounded-md border select-none',
        sizeStyles[size],
        variantClass,
        className,
      )}
      {...props}
    >
      {showIcon && <Icon size={size === 'sm' ? 11 : 13} aria-hidden="true" className="shrink-0" />}
      <span>{displayLabel}</span>
    </span>
  );
}
