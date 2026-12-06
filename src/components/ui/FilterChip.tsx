import * as React from 'react';
import { X } from 'lucide-react';
import { cn } from '../../lib/utils';

export interface FilterChipProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  active?: boolean;
  count?: number | string;
  icon?: React.ReactNode;
  onRemove?: () => void;
}

export const FilterChip = React.forwardRef<HTMLButtonElement, FilterChipProps>(
  ({ active = false, count, icon, onRemove, children, className, disabled, onClick, ...props }, ref) => {
    return (
      <div className="inline-flex items-center">
        <button
          ref={ref}
          type="button"
          disabled={disabled}
          onClick={onClick}
          aria-pressed={active}
          className={cn(
            'inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-semibold transition-all select-none',
            'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#26734D] focus-visible:ring-offset-1',
            active
              ? 'bg-[#26734D] text-white shadow-sm'
              : 'bg-white border border-[#E5E7EB] text-[#17211B] hover:bg-[#F4F5F7] hover:border-[#BFC9C0]',
            disabled && 'opacity-40 cursor-not-allowed pointer-events-none',
            onRemove && 'pr-1.5',
            className,
          )}
          {...props}
        >
          {icon && <span className="shrink-0" aria-hidden="true">{icon}</span>}
          <span>{children}</span>
          {count !== undefined && (
            <span
              className={cn(
                'px-1.5 py-0.5 rounded-full text-[10px] font-mono leading-none',
                active ? 'bg-white/20 text-white font-bold' : 'bg-[#E4F1E7] text-[#26734D] font-bold',
              )}
            >
              {count}
            </span>
          )}
          {onRemove && (
            <span
              role="button"
              tabIndex={0}
              aria-label="Remove filter"
              onClick={(e) => {
                e.stopPropagation();
                onRemove();
              }}
              onKeyDown={(e) => {
                if (e.key === 'Enter' || e.key === ' ') {
                  e.stopPropagation();
                  e.preventDefault();
                  onRemove();
                }
              }}
              className={cn(
                'ml-0.5 p-0.5 rounded-full hover:bg-black/10 transition-colors focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-current',
                active ? 'text-white' : 'text-[#69756D]',
              )}
            >
              <X size={12} aria-hidden="true" />
            </span>
          )}
        </button>
      </div>
    );
  },
);

FilterChip.displayName = 'FilterChip';
