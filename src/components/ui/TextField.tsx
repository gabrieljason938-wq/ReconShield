import * as React from 'react';
import { cn } from '../../lib/utils';
import { InlineError } from './InlineError';

export interface TextFieldProps extends React.InputHTMLAttributes<HTMLInputElement> {
  label?: string;
  helperText?: string;
  error?: string;
  leftIcon?: React.ReactNode;
  rightIcon?: React.ReactNode;
}

export const TextField = React.forwardRef<HTMLInputElement, TextFieldProps>(
  (
    {
      className,
      label,
      helperText,
      error,
      leftIcon,
      rightIcon,
      id,
      disabled,
      required,
      type = 'text',
      ...props
    },
    ref,
  ) => {
    const generatedId = React.useId();
    const inputId = id || generatedId;
    const errorId = `${inputId}-error`;
    const helperId = `${inputId}-helper`;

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
            htmlFor={inputId}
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
                error
                  ? 'text-[#BA1A1A]'
                  : disabled
                    ? 'text-[#69756D]/40'
                    : 'text-[#69756D]',
              )}
              aria-hidden="true"
            >
              {leftIcon}
            </span>
          )}

          <input
            ref={ref}
            id={inputId}
            type={type}
            disabled={disabled}
            required={required}
            aria-invalid={!!error}
            aria-describedby={describedBy}
            className={cn(
              'w-full h-10 rounded-lg text-sm transition-all bg-white border font-normal placeholder:text-[#69756D]/60',
              'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-offset-1',
              leftIcon ? 'pl-9' : 'pl-3.5',
              rightIcon ? 'pr-9' : 'pr-3.5',
              error
                ? 'border-[#BA1A1A] text-[#17211B] bg-[#FFDAD6]/20 focus-visible:ring-[#BA1A1A]'
                : 'border-[#E5E7EB] text-[#17211B] hover:border-[#BFC9C0] focus-visible:border-[#26734D] focus-visible:ring-[#26734D]',
              disabled && 'bg-[#F4F5F7] border-[#E5E7EB] text-[#69756D]/50 cursor-not-allowed select-none',
              className,
            )}
            {...props}
          />

          {rightIcon && (
            <span
              className={cn(
                'absolute right-3 flex items-center',
                error ? 'text-[#BA1A1A]' : 'text-[#69756D]',
              )}
              aria-hidden="true"
            >
              {rightIcon}
            </span>
          )}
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

TextField.displayName = 'TextField';
