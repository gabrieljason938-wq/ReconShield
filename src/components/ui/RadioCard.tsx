import * as React from 'react';
import { cn } from '../../lib/utils';

interface RadioCardContextValue {
  name: string;
  value: string;
  onChange: (value: string) => void;
  disabled?: boolean;
}

const RadioCardContext = React.createContext<RadioCardContextValue | null>(null);

export interface RadioCardGroupProps {
  name?: string;
  value: string;
  onChange: (value: string) => void;
  disabled?: boolean;
  className?: string;
  label?: string;
  children: React.ReactNode;
}

export function RadioCardGroup({
  name,
  value,
  onChange,
  disabled = false,
  className,
  label,
  children,
}: RadioCardGroupProps) {
  const generatedName = React.useId();
  const groupName = name || generatedName;

  const handleKeyDown = (e: React.KeyboardEvent<HTMLDivElement>) => {
    const radioElements = Array.from(
      e.currentTarget.querySelectorAll<HTMLButtonElement>('[role="radio"]:not([disabled])'),
    );
    const currentIndex = radioElements.findIndex((el) => el.getAttribute('aria-checked') === 'true');

    if (e.key === 'ArrowDown' || e.key === 'ArrowRight') {
      e.preventDefault();
      const nextIndex = (currentIndex + 1) % radioElements.length;
      radioElements[nextIndex]?.focus();
      radioElements[nextIndex]?.click();
    } else if (e.key === 'ArrowUp' || e.key === 'ArrowLeft') {
      e.preventDefault();
      const prevIndex = (currentIndex - 1 + radioElements.length) % radioElements.length;
      radioElements[prevIndex]?.focus();
      radioElements[prevIndex]?.click();
    }
  };

  return (
    <RadioCardContext.Provider value={{ name: groupName, value, onChange, disabled }}>
      <div
        role="radiogroup"
        aria-label={label}
        onKeyDown={handleKeyDown}
        className={cn('flex flex-col gap-2.5 w-full text-left', className)}
      >
        {label && <span className="text-xs font-semibold uppercase tracking-wider text-[#69756D]">{label}</span>}
        {children}
      </div>
    </RadioCardContext.Provider>
  );
}

export interface RadioCardProps {
  value: string;
  title: React.ReactNode;
  description?: React.ReactNode;
  tag?: string;
  icon?: React.ReactNode;
  disabled?: boolean;
  className?: string;
}

export const RadioCard = React.forwardRef<HTMLButtonElement, RadioCardProps>(
  ({ value, title, description, tag, icon, disabled: itemDisabled, className }, ref) => {
    const ctx = React.useContext(RadioCardContext);
    if (!ctx) {
      throw new Error('RadioCard must be used within a RadioCardGroup');
    }

    const isSelected = ctx.value === value;
    const isDisabled = ctx.disabled || itemDisabled;

    const handleClick = () => {
      if (!isDisabled) {
        ctx.onChange(value);
      }
    };

    return (
      <button
        ref={ref}
        type="button"
        role="radio"
        aria-checked={isSelected}
        disabled={isDisabled}
        onClick={handleClick}
        tabIndex={isSelected ? 0 : -1}
        className={cn(
          'w-full p-4 rounded-xl border text-left transition-all duration-150 flex items-center justify-between gap-3',
          'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#26734D] focus-visible:ring-offset-1',
          isSelected
            ? 'bg-[#E4F1E7]/70 border-[#26734D] shadow-sm'
            : 'bg-white border-[#E5E7EB] hover:bg-[#F8FAF8] hover:border-[#BFC9C0]',
          isDisabled && 'opacity-50 cursor-not-allowed pointer-events-none bg-[#F4F5F7]',
          className,
        )}
      >
        <div className="flex items-center gap-3.5 min-w-0">
          <div
            className={cn(
              'w-5 h-5 rounded-full border flex items-center justify-center shrink-0 transition-colors',
              isSelected
                ? 'border-[#26734D] bg-[#26734D]'
                : 'border-[#BFC9C0] bg-white',
            )}
            aria-hidden="true"
          >
            {isSelected && <span className="w-2 h-2 rounded-full bg-white" />}
          </div>

          {icon && <span className="shrink-0 text-[#26734D]" aria-hidden="true">{icon}</span>}

          <div className="flex flex-col min-w-0">
            <span className={cn('text-sm font-semibold truncate', isSelected ? 'text-[#17211B]' : 'text-[#17211B]')}>
              {title}
            </span>
            {description && (
              <span className="text-xs text-[#69756D] mt-0.5 leading-relaxed line-clamp-2">
                {description}
              </span>
            )}
          </div>
        </div>

        {tag ? (
          <span
            className={cn(
              'font-mono text-xs font-bold uppercase tracking-wider shrink-0 px-2 py-0.5 rounded',
              isSelected
                ? 'bg-[#DDF4E5] text-[#26734D]'
                : 'bg-[#F4F5F7] text-[#69756D]',
            )}
          >
            {tag}
          </span>
        ) : isSelected ? (
          <span className="font-mono text-xs font-bold uppercase tracking-wider text-[#26734D] shrink-0">
            SELECTED
          </span>
        ) : (
          <span className="font-mono text-xs font-bold uppercase tracking-wider text-[#69756D]/60 shrink-0">
            STANDBY
          </span>
        )}
      </button>
    );
  },
);

RadioCard.displayName = 'RadioCard';
