import * as React from 'react';
import { TrendingUp, TrendingDown } from 'lucide-react';
import { cn } from '../../lib/utils';

export interface MetricCardProps extends React.HTMLAttributes<HTMLDivElement> {
  variant?: 'white' | 'deep-green';
  title: string;
  value: React.ReactNode;
  subtitle?: string;
  trend?: {
    value: string;
    positive?: boolean;
    label?: string;
  };
  badge?: React.ReactNode;
  icon?: React.ReactNode;
  progress?: number;
  footer?: React.ReactNode;
}

export const MetricCard = React.forwardRef<HTMLDivElement, MetricCardProps>(
  (
    {
      variant = 'white',
      title,
      value,
      subtitle,
      trend,
      badge,
      icon,
      progress,
      footer,
      className,
      children,
      ...props
    },
    ref,
  ) => {
    if (variant === 'deep-green') {
      return (
        <div
          ref={ref}
          className={cn(
            'relative overflow-hidden rounded-2xl p-4 sm:p-6 lg:p-7 text-white shadow-sm flex flex-col justify-between text-left',
            'bg-[#005A37] border border-[#1B5238]',
            className,
          )}
          {...props}
        >
          {/* Header */}
          <div className="flex items-start justify-between relative z-10 gap-3">
            <div className="flex flex-col gap-1">
              <span className="font-mono text-xs uppercase tracking-widest text-[#A6F3C4] font-bold">
                {title}
              </span>
              {subtitle && <p className="text-sm font-semibold text-white/90">{subtitle}</p>}
            </div>
            {badge && <div>{badge}</div>}
          </div>

          {/* Value and Trend */}
          <div className="flex items-baseline gap-3 my-5 relative z-10 flex-wrap">
            <span className="text-4xl sm:text-5xl font-bold tracking-tight text-white font-mono">
              {value}
            </span>
            {trend && (
              <span className="text-xs text-[#A6F3C4] font-semibold flex items-center gap-1 ml-auto">
                {trend.positive ? (
                  <TrendingUp size={15} aria-hidden="true" />
                ) : (
                  <TrendingDown size={15} aria-hidden="true" />
                )}
                <span>{trend.value}</span>
                {trend.label && <span className="text-white/60 font-normal">{trend.label}</span>}
              </span>
            )}
          </div>

          {/* Optional Progress */}
          {progress !== undefined && (
            <div className="pt-2 flex flex-col gap-2 relative z-10">
              <div className="w-full h-2 rounded-full bg-[#1B5238] overflow-hidden flex">
                <div
                  className="h-full bg-[#B3EDC9] rounded-full transition-all duration-300"
                  style={{ width: `${Math.min(100, Math.max(0, progress))}%` }}
                />
              </div>
            </div>
          )}

          {footer && <div className="mt-4 pt-3 border-t border-white/10 relative z-10">{footer}</div>}
          {children}

          {/* Ambient SVG Graphic */}
          <svg
            className="absolute -right-8 -bottom-10 w-44 h-44 text-[#1B5238]/60 pointer-events-none select-none"
            fill="currentColor"
            viewBox="0 0 100 100"
            aria-hidden="true"
          >
            <circle cx="50" cy="50" fill="none" opacity="0.3" r="40" stroke="currentColor" strokeWidth="6" />
            <path d="M50 10 L50 90 M10 50 L90 50" opacity="0.25" stroke="currentColor" strokeWidth="2" />
          </svg>
        </div>
      );
    }

    // White variant
    return (
      <div
        ref={ref}
        className={cn(
          'rounded-2xl bg-white border border-[#E5E7EB] p-4 sm:p-5 lg:p-6 shadow-sm flex flex-col justify-between text-left transition-all',
          className,
        )}
        {...props}
      >
        <div className="flex items-start justify-between gap-3">
          <div className="flex flex-col gap-1">
            <div className="flex items-center gap-2">
              {icon && <span className="text-[#26734D]" aria-hidden="true">{icon}</span>}
              <span className="font-semibold text-xs uppercase tracking-wider text-[#69756D]">
                {title}
              </span>
            </div>
            {subtitle && <p className="text-xs text-[#69756D]">{subtitle}</p>}
          </div>
          {badge && <div>{badge}</div>}
        </div>

        <div className="flex items-baseline gap-3 my-4 flex-wrap">
          <span className="text-3xl sm:text-4xl font-bold tracking-tight text-[#17211B] font-mono">
            {value}
          </span>
          {trend && (
            <span
              className={cn(
                'text-xs font-semibold flex items-center gap-1',
                trend.positive ? 'text-[#26734D]' : 'text-[#BA1A1A]',
              )}
            >
              {trend.positive ? (
                <TrendingUp size={14} aria-hidden="true" />
              ) : (
                <TrendingDown size={14} aria-hidden="true" />
              )}
              <span>{trend.value}</span>
              {trend.label && <span className="text-[#69756D] font-normal">{trend.label}</span>}
            </span>
          )}
        </div>

        {progress !== undefined && (
          <div className="my-2">
            <div className="w-full h-2 rounded-full bg-[#F4F5F7] overflow-hidden flex">
              <div
                className="h-full bg-[#26734D] rounded-full transition-all duration-300"
                style={{ width: `${Math.min(100, Math.max(0, progress))}%` }}
              />
            </div>
          </div>
        )}

        {footer && <div className="mt-3 pt-3 border-t border-[#E5E7EB]">{footer}</div>}
        {children}
      </div>
    );
  },
);

MetricCard.displayName = 'MetricCard';
