import * as React from 'react';
import { cn } from '../../lib/utils';

export interface EmptyStateProps extends React.HTMLAttributes<HTMLDivElement> {
  icon: React.ReactNode;
  title: string;
  description?: string;
  action?: React.ReactNode;
  secondaryAction?: React.ReactNode;
}

export function EmptyState({
  icon,
  title,
  description,
  action,
  secondaryAction,
  className,
  ...props
}: EmptyStateProps) {
  return (
    <div
      role="region"
      aria-label={title}
      className={cn(
        'flex flex-col items-center justify-center py-12 px-6 text-center rounded-2xl bg-white border border-[#E5E7EB] shadow-xs',
        className,
      )}
      {...props}
    >
      <div
        className="w-14 h-14 rounded-2xl bg-[#E4F1E7] flex items-center justify-center text-[#26734D] mb-4 shadow-inner"
        aria-hidden="true"
      >
        {icon}
      </div>

      <h3 className="text-base font-bold text-[#17211B] mb-1">{title}</h3>

      {description && (
        <p className="text-xs text-[#69756D] max-w-sm mb-5 leading-relaxed">
          {description}
        </p>
      )}

      {(action || secondaryAction) && (
        <div className="flex flex-wrap items-center justify-center gap-2.5">
          {action}
          {secondaryAction}
        </div>
      )}
    </div>
  );
}
