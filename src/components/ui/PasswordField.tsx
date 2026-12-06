import * as React from 'react';
import { Eye, EyeOff, Lock } from 'lucide-react';
import { cn } from '../../lib/utils';
import { InlineError } from './InlineError';

export interface PasswordFieldProps extends Omit<React.InputHTMLAttributes<HTMLInputElement>, 'type'> {
  label?: string;
  helperText?: string;
  error?: string;
  leftIcon?: React.ReactNode;
}

export const PasswordField = React.forwardRef<HTMLInputElement, PasswordFieldProps>(
  (
    {
      className,
      label = 'Password',
      helperText,
      error,
      leftIcon = <Lock size={15} />,
      id,
      disabled,
      required,
      ...props
    },
    ref,
  ) => {
    const [visible, setVisible] = React.useState(false);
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
                error ? 'text-[#BA1A1A]' : 'text-[#69756D]',
              )}
              aria-hidden="true"
            >
              {leftIcon}
            </span>
          )}

          <input
            ref={ref}
            id={inputId}
            type={visible ? 'text' : 'password'}
            disabled={disabled}
            required={required}
            aria-invalid={!!error}
            aria-describedby={describedBy}
            className={cn(
              'w-full h-10 rounded-lg text-sm transition-all bg-white border',
              leftIcon ? 'pl-9' : 'pl-3.5',
              'pr-10 placeholder:text-[#69756D]/60',
              'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-offset-1',
              error
                ? 'border-[#BA1A1A] text-[#17211B] bg-[#FFDAD6]/20 focus-visible:ring-[#BA1A1A]'
                : 'border-[#E5E7EB] text-[#17211B] hover:border-[#BFC9C0] focus-visible:border-[#26734D] focus-visible:ring-[#26734D]',
              disabled && 'bg-[#F4F5F7] border-[#E5E7EB] text-[#69756D]/50 cursor-not-allowed select-none',
              className,
            )}
            {...props}
          />

          <button
            type="button"
            disabled={disabled}
            onClick={() => setVisible((prev) => !prev)}
            aria-label={visible ? 'Hide password' : 'Show password'}
            aria-pressed={visible}
            className="absolute right-3 p-1 rounded-md text-[#69756D] hover:text-[#17211B] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#26734D] transition-colors disabled:opacity-40 disabled:cursor-not-allowed"
          >
            {visible ? <EyeOff size={16} aria-hidden="true" /> : <Eye size={16} aria-hidden="true" />}
          </button>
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

PasswordField.displayName = 'PasswordField';
