import * as React from 'react';
import { Lock } from 'lucide-react';
import { cn } from '../../lib/utils';
import { InlineError } from './InlineError';

export interface UrlFieldProps extends Omit<React.InputHTMLAttributes<HTMLInputElement>, 'onChange'> {
  label?: string;
  helperText?: string;
  error?: string;
  protocol?: string;
  value?: string;
  onChange?: (value: string, e: React.ChangeEvent<HTMLInputElement>) => void;
}

export const UrlField = React.forwardRef<HTMLInputElement, UrlFieldProps>(
  (
    {
      className,
      label = 'Target Endpoint',
      helperText,
      error,
      protocol = 'https://',
      value,
      onChange,
      id,
      disabled,
      required,
      placeholder = 'subdomain.domain.com',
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

    const handleChange = (e: React.ChangeEvent<HTMLInputElement>) => {
      let raw = e.target.value;
      // If user pasted a full URL including protocol, strip protocol from the internal field
      if (raw.startsWith('https://')) {
        raw = raw.replace('https://', '');
      } else if (raw.startsWith('http://')) {
        raw = raw.replace('http://', '');
      }
      onChange?.(raw, e);
    };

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
          <span
            className={cn(
              'absolute left-3 flex items-center pointer-events-none transition-colors',
              error ? 'text-[#BA1A1A]' : 'text-[#69756D]',
            )}
            aria-hidden="true"
          >
            <Lock size={15} />
          </span>

          <span
            className="absolute left-8 font-mono text-xs text-[#69756D] select-none pointer-events-none"
            aria-hidden="true"
          >
            {protocol}
          </span>

          <input
            ref={ref}
            id={inputId}
            type="text"
            disabled={disabled}
            required={required}
            value={value}
            onChange={handleChange}
            placeholder={placeholder}
            aria-invalid={!!error}
            aria-describedby={describedBy}
            className={cn(
              'w-full h-10 rounded-lg text-sm font-mono transition-all bg-white border',
              'pl-[5.25rem] pr-3.5 placeholder:text-[#69756D]/50 placeholder:font-sans',
              'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-offset-1',
              error
                ? 'border-[#BA1A1A] text-[#17211B] bg-[#FFDAD6]/20 focus-visible:ring-[#BA1A1A]'
                : 'border-[#E5E7EB] text-[#17211B] hover:border-[#BFC9C0] focus-visible:border-[#26734D] focus-visible:ring-[#26734D]',
              disabled && 'bg-[#F4F5F7] border-[#E5E7EB] text-[#69756D]/50 cursor-not-allowed select-none',
              className,
            )}
            {...props}
          />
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

UrlField.displayName = 'UrlField';
