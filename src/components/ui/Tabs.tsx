import * as React from 'react';
import { cn } from '../../lib/utils';

interface TabsContextValue {
  value: string;
  onChange: (value: string) => void;
  variant?: 'pill' | 'underline';
  baseId: string;
}

const TabsContext = React.createContext<TabsContextValue | null>(null);

export interface TabsProps {
  value?: string;
  defaultValue?: string;
  onValueChange?: (value: string) => void;
  variant?: 'pill' | 'underline';
  className?: string;
  children: React.ReactNode;
}

export function Tabs({
  value: controlledValue,
  defaultValue = '',
  onValueChange,
  variant = 'pill',
  className,
  children,
}: TabsProps) {
  const [internalValue, setInternalValue] = React.useState(defaultValue);
  const baseId = React.useId();

  const isControlled = controlledValue !== undefined;
  const currentValue = isControlled ? controlledValue : internalValue;

  const handleChange = React.useCallback(
    (newVal: string) => {
      if (!isControlled) {
        setInternalValue(newVal);
      }
      onValueChange?.(newVal);
    },
    [isControlled, onValueChange],
  );

  return (
    <TabsContext.Provider value={{ value: currentValue, onChange: handleChange, variant, baseId }}>
      <div className={cn('flex flex-col w-full text-left', className)}>{children}</div>
    </TabsContext.Provider>
  );
}

export interface TabListProps extends React.HTMLAttributes<HTMLDivElement> {
  'aria-label'?: string;
}

export const TabList = React.forwardRef<HTMLDivElement, TabListProps>(
  ({ className, children, 'aria-label': ariaLabel = 'Navigation Tabs', ...props }, ref) => {
    const ctx = React.useContext(TabsContext);
    if (!ctx) throw new Error('TabList must be used within Tabs');

    const handleKeyDown = (e: React.KeyboardEvent<HTMLDivElement>) => {
      const tabs = Array.from(
        e.currentTarget.querySelectorAll<HTMLButtonElement>('[role="tab"]:not([disabled])'),
      );
      if (tabs.length === 0) return;

      const currentIndex = tabs.findIndex((tab) => tab.getAttribute('aria-selected') === 'true');

      let nextIndex = currentIndex;
      if (e.key === 'ArrowRight') {
        e.preventDefault();
        nextIndex = (currentIndex + 1) % tabs.length;
      } else if (e.key === 'ArrowLeft') {
        e.preventDefault();
        nextIndex = (currentIndex - 1 + tabs.length) % tabs.length;
      } else if (e.key === 'Home') {
        e.preventDefault();
        nextIndex = 0;
      } else if (e.key === 'End') {
        e.preventDefault();
        nextIndex = tabs.length - 1;
      }

      if (nextIndex !== currentIndex) {
        const nextTab = tabs[nextIndex];
        nextTab?.focus();
        nextTab?.click();
      }
    };

    return (
      <div
        ref={ref}
        role="tablist"
        aria-label={ariaLabel}
        onKeyDown={handleKeyDown}
        className={cn(
          'flex items-center gap-1.5 overflow-x-auto select-none',
          ctx.variant === 'pill'
            ? 'p-1 rounded-xl bg-[#F4F5F7] border border-[#E5E7EB]'
            : 'border-b border-[#E5E7EB] gap-4',
          className,
        )}
        {...props}
      >
        {children}
      </div>
    );
  },
);
TabList.displayName = 'TabList';

export interface TabTriggerProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  value: string;
  icon?: React.ReactNode;
  badge?: React.ReactNode;
}

export const TabTrigger = React.forwardRef<HTMLButtonElement, TabTriggerProps>(
  ({ value, icon, badge, className, children, disabled, ...props }, ref) => {
    const ctx = React.useContext(TabsContext);
    if (!ctx) throw new Error('TabTrigger must be used within Tabs');

    const isSelected = ctx.value === value;
    const tabId = `${ctx.baseId}-tab-${value}`;
    const panelId = `${ctx.baseId}-panel-${value}`;

    return (
      <button
        ref={ref}
        type="button"
        role="tab"
        id={tabId}
        aria-controls={panelId}
        aria-selected={isSelected}
        tabIndex={isSelected ? 0 : -1}
        disabled={disabled}
        onClick={() => ctx.onChange(value)}
        className={cn(
          'inline-flex items-center justify-center gap-2 whitespace-nowrap text-sm font-semibold transition-all min-h-[44px]',
          'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#26734D] focus-visible:ring-offset-1',
          ctx.variant === 'pill' && [
            'px-3.5 py-1.5 rounded-lg',
            isSelected
              ? 'bg-[#1B5238] text-white shadow-sm'
              : 'text-[#69756D] hover:text-[#17211B] hover:bg-[#E4F1E7]/50',
          ],
          ctx.variant === 'underline' && [
            'py-2.5 px-1 border-b-2 font-medium',
            isSelected
              ? 'border-[#26734D] text-[#1B5238] font-semibold'
              : 'border-transparent text-[#69756D] hover:text-[#17211B] hover:border-[#BFC9C0]',
          ],
          disabled && 'opacity-40 cursor-not-allowed pointer-events-none',
          className,
        )}
        {...props}
      >
        {icon && <span className="shrink-0" aria-hidden="true">{icon}</span>}
        <span>{children}</span>
        {badge && (
          <span
            className={cn(
              'px-1.5 py-0.5 rounded-full text-[11px] font-mono leading-none',
              isSelected ? 'bg-white/20 text-white' : 'bg-[#E4F1E7] text-[#26734D]',
            )}
          >
            {badge}
          </span>
        )}
      </button>
    );
  },
);
TabTrigger.displayName = 'TabTrigger';

export interface TabContentProps extends React.HTMLAttributes<HTMLDivElement> {
  value: string;
}

export const TabContent = React.forwardRef<HTMLDivElement, TabContentProps>(
  ({ value, className, children, ...props }, ref) => {
    const ctx = React.useContext(TabsContext);
    if (!ctx) throw new Error('TabContent must be used within Tabs');

    const isSelected = ctx.value === value;
    const tabId = `${ctx.baseId}-tab-${value}`;
    const panelId = `${ctx.baseId}-panel-${value}`;

    if (!isSelected) return null;

    return (
      <div
        ref={ref}
        role="tabpanel"
        id={panelId}
        aria-labelledby={tabId}
        tabIndex={0}
        className={cn('pt-4 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#26734D]', className)}
        {...props}
      >
        {children}
      </div>
    );
  },
);
TabContent.displayName = 'TabContent';
