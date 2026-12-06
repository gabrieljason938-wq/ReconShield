import * as React from 'react';
import { cn } from '../../lib/utils';
import type { Severity } from '../../types';
import { getSeverityConfig } from '../../lib/enumMappings';

export type SeverityLevel = Severity | 'informational' | 'info' | string;

export interface SeverityBadgeProps extends React.HTMLAttributes<HTMLSpanElement> {
  severity?: SeverityLevel | null;
  size?: 'sm' | 'md' | 'lg';
  showIcon?: boolean;
}

export function SeverityBadge({
  severity,
  size = 'md',
  showIcon = true,
  className,
  ...props
}: SeverityBadgeProps) {
  const config = getSeverityConfig(severity);
  const normalizedKey = String(severity || '').trim().toLowerCase();
  const label = normalizedKey === 'info' ? 'Info' : config.label;
  const Icon = config.Icon;
  const variantClass = config.className;

  const sizeStyles = {
    sm: 'px-2 py-0.5 text-[10px] gap-1',
    md: 'px-2.5 py-1 text-[11px] gap-1.5',
    lg: 'px-3 py-1.5 text-xs gap-2',
  };

  const iconSizes = {
    sm: 11,
    md: 13,
    lg: 15,
  };

  return (
    <span
      role="status"
      aria-label={`Severity: ${label}`}
      className={cn(
        'inline-flex items-center font-bold uppercase tracking-wider rounded-full border shadow-xs select-none',
        sizeStyles[size],
        variantClass,
        className,
      )}
      {...props}
    >
      {showIcon && <Icon size={iconSizes[size]} aria-hidden="true" className="shrink-0" />}
      <span>{label}</span>
    </span>
  );
}
