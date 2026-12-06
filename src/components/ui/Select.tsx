import * as React from 'react';
import { ChevronDown } from 'lucide-react';
import { cn } from '../../lib/utils';
import { InlineError } from './InlineError';

export interface SelectOption {
  value: string;
  label: string;
  disabled?: boolean;
}

export interface SelectProps extends React.SelectHTMLAttributes<HTMLSelectElement> {
  label?: string;
  helperText?: string;
  error?: string;
  options?: SelectOption[];
  leftIcon?: React.ReactNode;
  placeholder?: string;
}

export const Select = React.forwardRef<HTMLSelectElement, SelectProps>(
  (
    {
      className,
      label,
      helperText,
      error,
      options = [],
      leftIcon,
      placeholder,
      id,
      disabled,
      required,
      children,
      ...props
    },
    ref,
  ) => {
    const generatedId = React.useId();
    const selectId = id || generatedId;
    const errorId = `${selectId}-error`;
    const helperId = `${selectId}-helper`;

    const describedBy = [
      error ? errorId : null,
      helperText && !error ? helperId : null,
    ]
      .filter(Boolean)
      .join(' ') || undefined;

    return (
      <div className="flex flex-col w-full text-left">
        {label && (
          <label
            htmlFor={selectId}
            className={cn(
              'font-semibold text-xs tracking-wide mb-1.5 transition-colors',
              error
                ? 'text-[#BA1A1A]'
                : disabled
                  ? 'text-[#69756D]/60'
                  : 'text-[#17211B]',
            )}
          >
            {label}
            {required && <span className="text-[#BA1A1A] ml-0.5" aria-hidden="true">*</span>}
          </label>
        )}

        <div className="relative flex items-center w-full">
          {leftIcon && (
            <span
              className={cn(
                'absolute left-3 flex items-center pointer-events-none transition-colors',
                error ? 'text-[#BA1A1A]' : 'text-[#69756D]',
              )}
              aria-hidden="true"
            >
              {leftIcon}
            </span>
          )}

          <select
            ref={ref}
            id={selectId}
            disabled={disabled}
            required={required}
            aria-invalid={!!error}
            aria-describedby={describedBy}
            className={cn(
              'w-full h-10 rounded-lg text-sm transition-all bg-white border appearance-none cursor-pointer',
              'pr-9 font-normal text-[#17211B]',
              leftIcon ? 'pl-9' : 'pl-3.5',
              'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-offset-1',
              error
                ? 'border-[#BA1A1A] bg-[#FFDAD6]/20 focus-visible:ring-[#BA1A1A]'
                : 'border-[#E5E7EB] hover:border-[#BFC9C0] focus-visible:border-[#26734D] focus-visible:ring-[#26734D]',
              disabled && 'bg-[#F4F5F7] border-[#E5E7EB] text-[#69756D]/50 cursor-not-allowed',
              className,
            )}
            {...props}
          >
            {placeholder && (
              <option value="" disabled>
                {placeholder}
              </option>
            )}
            {options.map((opt) => (
              <option key={opt.value} value={opt.value} disabled={opt.disabled}>
                {opt.label}
              </option>
            ))}
            {children}
          </select>

          <span
            className="absolute right-3 pointer-events-none text-[#69756D] flex items-center"
            aria-hidden="true"
          >
            <ChevronDown size={16} />
          </span>
        </div>

        {error && <InlineError id={errorId} message={error} />}
        {!error && helperText && (
          <p id={helperId} className="text-xs text-[#69756D] mt-1.5">
            {helperText}
          </p>
        )}
      </div>
    );
  },
);

Select.displayName = 'Select';
