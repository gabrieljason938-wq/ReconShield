import * as React from 'react';
import { Search, X } from 'lucide-react';
import { cn } from '../../lib/utils';

export interface SearchFieldProps extends React.InputHTMLAttributes<HTMLInputElement> {
  onClear?: () => void;
  shortcut?: string;
}

export const SearchField = React.forwardRef<HTMLInputElement, SearchFieldProps>(
  (
    {
      className,
      value,
      onChange,
      onClear,
      shortcut = '⌘K',
      placeholder = 'Search CVEs, endpoints, hosts, alerts...',
      disabled,
      ...props
    },
    ref,
  ) => {
    const hasValue = Boolean(value && String(value).length > 0);

    return (
      <div className="relative flex items-center w-full">
        <span
          className="absolute left-3 flex items-center text-[#69756D] pointer-events-none"
          aria-hidden="true"
        >
          <Search size={16} />
        </span>

        <input
          ref={ref}
          type="search"
          role="searchbox"
          value={value}
          onChange={onChange}
          disabled={disabled}
          placeholder={placeholder}
          aria-label={props['aria-label'] || 'Search'}
          className={cn(
            'w-full h-10 pl-9 pr-16 bg-white rounded-lg border border-[#E5E7EB] text-[#17211B] text-sm',
            'placeholder:text-[#69756D]/60 transition-all',
            'focus-visible:outline-none focus-visible:border-[#26734D] focus-visible:ring-2 focus-visible:ring-[#26734D]',
            disabled && 'bg-[#F4F5F7] text-[#69756D]/50 cursor-not-allowed',
            className,
          )}
          {...props}
        />

        <div className="absolute right-2.5 flex items-center gap-1.5">
          {hasValue && onClear && (
            <button
              type="button"
              onClick={onClear}
              aria-label="Clear search"
              className="p-1 rounded text-[#69756D] hover:text-[#17211B] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#26734D]"
            >
              <X size={14} aria-hidden="true" />
            </button>
          )}
          {shortcut && !hasValue && (
            <kbd className="hidden sm:inline-flex items-center px-1.5 py-0.5 rounded bg-[#F4F5F7] border border-[#E5E7EB] text-[10px] font-mono font-medium text-[#69756D] select-none pointer-events-none">
              {shortcut}
            </kbd>
          )}
        </div>
      </div>
    );
  },
);

SearchField.displayName = 'SearchField';
