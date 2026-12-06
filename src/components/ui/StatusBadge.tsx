import * as React from 'react';
import { cn } from '../../lib/utils';
import type { Status } from '../../types';
import { getStatusConfig } from '../../lib/enumMappings';

export type StatusVariant =
  | 'completed'
  | 'running'
  | 'failed'
  | 'queued'
  | 'in_progress'
  | 'draft'
  | 'cancelled'
  | Status
  | string;

export interface StatusBadgeProps extends React.HTMLAttributes<HTMLSpanElement> {
  status?: StatusVariant | null;
  size?: 'sm' | 'md' | 'lg';
  showIcon?: boolean;
}

export function StatusBadge({
  status,
  size = 'md',
  showIcon = true,
  className,
  ...props
}: StatusBadgeProps) {
  const config = getStatusConfig(status);
  const { label, Icon, className: variantClass, animated } = config;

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
      aria-label={`Status: ${label}`}
      className={cn(
        'inline-flex items-center font-bold uppercase tracking-wider rounded-full border select-none',
        sizeStyles[size],
        variantClass,
        className,
      )}
      {...props}
    >
      {showIcon && (
        <Icon
          size={iconSizes[size]}
          aria-hidden="true"
          className={cn('shrink-0', animated && 'animate-spin')}
        />
      )}
      <span>{label}</span>
    </span>
  );
}
