import * as React from 'react';
import { Check, Minus } from 'lucide-react';
import { cn } from '../../lib/utils';

export interface CheckboxProps extends Omit<React.InputHTMLAttributes<HTMLInputElement>, 'type'> {
  label?: React.ReactNode;
  helperText?: string;
  indeterminate?: boolean;
}

export const Checkbox = React.forwardRef<HTMLInputElement, CheckboxProps>(
  (
    {
      className,
      label,
      helperText,
      checked,
      indeterminate = false,
      disabled = false,
      id,
      onChange,
      ...props
    },
    ref,
  ) => {
    const generatedId = React.useId();
    const inputId = id || generatedId;
    const internalRef = React.useRef<HTMLInputElement | null>(null);

    React.useEffect(() => {
      if (internalRef.current) {
        internalRef.current.indeterminate = indeterminate;
      }
    }, [indeterminate]);

    const setMergedRef = (el: HTMLInputElement | null) => {
      internalRef.current = el;
      if (typeof ref === 'function') {
        ref(el);
      } else if (ref) {
        ref.current = el;
      }
    };

    const isCheckedOrIndeterminate = checked || indeterminate;

    return (
      <div className={cn('flex items-start gap-3 select-none text-left', className)}>
        <div className="relative flex items-center justify-center shrink-0 mt-0.5">
          <input
            ref={setMergedRef}
            type="checkbox"
            id={inputId}
            checked={checked}
            disabled={disabled}
            onChange={onChange}
            className="sr-only peer"
            aria-checked={indeterminate ? 'mixed' : checked}
            {...props}
          />

          <div
            className={cn(
              'w-5 h-5 rounded transition-all duration-150 flex items-center justify-center border',
              'peer-focus-visible:ring-2 peer-focus-visible:ring-[#26734D] peer-focus-visible:ring-offset-2',
              isCheckedOrIndeterminate
                ? 'bg-[#26734D] border-[#26734D] text-white shadow-sm'
                : 'bg-white border-[#BFC9C0] hover:border-[#26734D]',
              disabled && 'bg-[#F4F5F7] border-[#E5E7EB] text-[#69756D]/40 cursor-not-allowed pointer-events-none',
            )}
            aria-hidden="true"
          >
            {indeterminate ? (
              <Minus size={13} strokeWidth={3} />
            ) : checked ? (
              <Check size={13} strokeWidth={3} />
            ) : null}
          </div>
        </div>

        {(label || helperText) && (
          <label
            htmlFor={inputId}
            className={cn(
              'flex flex-col text-sm cursor-pointer',
              disabled && 'cursor-not-allowed opacity-60',
            )}
          >
            {label && <span className="font-medium text-[#17211B]">{label}</span>}
            {helperText && <span className="text-xs text-[#69756D] mt-0.5">{helperText}</span>}
          </label>
        )}
      </div>
    );
  },
);

Checkbox.displayName = 'Checkbox';
