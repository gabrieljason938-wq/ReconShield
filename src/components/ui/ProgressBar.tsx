import * as React from 'react';
import { cn } from '../../lib/utils';

export interface ProgressBarProps extends React.HTMLAttributes<HTMLDivElement> {
  value: number;
  max?: number;
  label?: string;
  showValue?: boolean;
  variant?: 'primary' | 'success' | 'warning' | 'error' | 'mint';
  size?: 'sm' | 'md' | 'lg';
}

export const ProgressBar = React.forwardRef<HTMLDivElement, ProgressBarProps>(
  (
    {
      value,
      max = 100,
      label,
      showValue = false,
      variant = 'primary',
      size = 'md',
      className,
      ...props
    },
    ref,
  ) => {
    const percentage = Math.min(100, Math.max(0, Math.round((value / max) * 100)));

    const sizeStyles = {
      sm: 'h-1.5',
      md: 'h-2.5',
      lg: 'h-4',
    };

    const variantStyles = {
      primary: 'bg-[#26734D]',
      success: 'bg-[#4E9F76]',
      warning: 'bg-[#B45309]',
      error: 'bg-[#BA1A1A]',
      mint: 'bg-[#B3EDC9]',
    };

    return (
      <div ref={ref} className={cn('w-full flex flex-col gap-1.5 text-left', className)} {...props}>
        {(label || showValue) && (
          <div className="flex items-center justify-between text-xs font-semibold text-[#17211B]">
            {label && <span>{label}</span>}
            {showValue && <span className="font-mono text-[#69756D]">{percentage}%</span>}
          </div>
        )}

        <div
          role="progressbar"
          aria-valuenow={value}
          aria-valuemin={0}
          aria-valuemax={max}
          aria-valuetext={label ? `${label}: ${percentage}%` : `${percentage}%`}
          className={cn(
            'w-full rounded-full bg-[#E5E7EB] overflow-hidden transition-all',
            sizeStyles[size],
          )}
        >
          <div
            className={cn('h-full rounded-full transition-all duration-300', variantStyles[variant])}
            style={{ width: `${percentage}%` }}
          />
        </div>
      </div>
    );
  },
);

ProgressBar.displayName = 'ProgressBar';
