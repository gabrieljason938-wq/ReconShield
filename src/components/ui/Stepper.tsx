import { Check, Loader2, XCircle, SkipForward } from 'lucide-react';
import { cn } from '../../lib/utils';

export type StepStatus = 'pending' | 'in_progress' | 'completed' | 'failed' | 'skipped';

export interface StepItem {
  id?: string;
  label: string;
  description?: string;
  status: StepStatus;
}

export interface StepperProps {
  steps: StepItem[];
  orientation?: 'horizontal' | 'vertical';
  className?: string;
  onStepClick?: (index: number, step: StepItem) => void;
}

export function Stepper({
  steps,
  orientation = 'vertical',
  className,
  onStepClick,
}: StepperProps) {
  const getStepIcon = (status: StepStatus, index: number) => {
    switch (status) {
      case 'completed':
        return <Check size={14} strokeWidth={3} aria-hidden="true" />;
      case 'in_progress':
        return <Loader2 size={14} className="animate-spin" aria-hidden="true" />;
      case 'failed':
        return <XCircle size={14} strokeWidth={2.5} aria-hidden="true" />;
      case 'skipped':
        return <SkipForward size={13} strokeWidth={2.5} aria-hidden="true" />;
      case 'pending':
      default:
        return <span className="font-mono text-xs">{index + 1}</span>;
    }
  };

  const getStepBadgeStyles = (status: StepStatus) => {
    switch (status) {
      case 'completed':
        return 'bg-[#26734D] text-white border-[#26734D]';
      case 'in_progress':
        return 'bg-[#26734D] text-white border-[#1B5238] ring-4 ring-[#B3EDC9]';
      case 'failed':
        return 'bg-[#FFDAD6] text-[#93000A] border-[#FFB4AB]';
      case 'skipped':
        return 'bg-[#F4F5F7] text-[#69756D] border-[#E5E7EB] border-dashed';
      case 'pending':
      default:
        return 'bg-[#F4F5F7] text-[#69756D] border-[#E5E7EB]';
    }
  };

  const getStepLabelStyles = (status: StepStatus) => {
    switch (status) {
      case 'completed':
        return 'text-[#17211B] font-medium';
      case 'in_progress':
        return 'text-[#26734D] font-bold';
      case 'failed':
        return 'text-[#93000A] font-semibold';
      case 'skipped':
        return 'text-[#69756D] line-through opacity-70';
      case 'pending':
      default:
        return 'text-[#69756D]';
    }
  };

  if (orientation === 'horizontal') {
    return (
      <ol
        role="list"
        aria-label="Workflow progress"
        className={cn('flex items-center w-full justify-between gap-2', className)}
      >
        {steps.map((step, idx) => {
          const isClickable = Boolean(onStepClick);
          const isCurrent = step.status === 'in_progress';

          return (
            <li
              key={step.id || idx}
              aria-current={isCurrent ? 'step' : undefined}
              className="flex items-center gap-2 flex-1 last:flex-none text-left"
            >
              <button
                type="button"
                disabled={!isClickable}
                onClick={() => onStepClick?.(idx, step)}
                className={cn(
                  'flex items-center gap-2 group text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#26734D] rounded-lg p-1',
                  !isClickable && 'cursor-default',
                )}
              >
                <div
                  className={cn(
                    'w-7 h-7 rounded-full flex items-center justify-center shrink-0 border transition-all duration-200 select-none',
                    getStepBadgeStyles(step.status),
                  )}
                >
                  {getStepIcon(step.status, idx)}
                </div>

                <div className="flex flex-col min-w-0">
                  <span className={cn('text-xs font-semibold truncate', getStepLabelStyles(step.status))}>
                    {step.label}
                  </span>
                  {step.description && (
                    <span className="text-[10px] text-[#69756D] truncate">
                      {step.description}
                    </span>
                  )}
                </div>
              </button>

              {idx < steps.length - 1 && (
                <div
                  className={cn(
                    'h-0.5 flex-1 min-w-[16px] transition-colors',
                    step.status === 'completed' ? 'bg-[#26734D]' : 'bg-[#E5E7EB]',
                  )}
                  aria-hidden="true"
                />
              )}
            </li>
          );
        })}
      </ol>
    );
  }

  // Vertical orientation
  return (
    <ol
      role="list"
      aria-label="Workflow progress"
      className={cn('flex flex-col gap-1 w-full text-left', className)}
    >
      {steps.map((step, idx) => {
        const isClickable = Boolean(onStepClick);
        const isCurrent = step.status === 'in_progress';
        const isLast = idx === steps.length - 1;

        return (
          <li
            key={step.id || idx}
            aria-current={isCurrent ? 'step' : undefined}
            className="relative flex items-start gap-3 pb-4 last:pb-0"
          >
            {/* Connecting line */}
            {!isLast && (
              <div
                className={cn(
                  'absolute left-3.5 top-7 bottom-0 w-0.5 -ml-px transition-colors',
                  step.status === 'completed' ? 'bg-[#26734D]' : 'bg-[#E5E7EB]',
                )}
                aria-hidden="true"
              />
            )}

            <button
              type="button"
              disabled={!isClickable}
              onClick={() => onStepClick?.(idx, step)}
              className={cn(
                'flex items-start gap-3 w-full text-left group focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#26734D] rounded-lg p-0.5',
                !isClickable && 'cursor-default',
              )}
            >
              <div
                className={cn(
                  'w-7 h-7 rounded-full flex items-center justify-center shrink-0 border z-10 transition-all select-none',
                  getStepBadgeStyles(step.status),
                )}
              >
                {getStepIcon(step.status, idx)}
              </div>

              <div className="flex flex-col pt-0.5 min-w-0">
                <span className={cn('text-sm leading-tight', getStepLabelStyles(step.status))}>
                  {step.label}
                </span>
                {step.description && (
                  <span className="text-xs text-[#69756D] mt-1 leading-relaxed">
                    {step.description}
                  </span>
                )}
              </div>
            </button>
          </li>
        );
      })}
    </ol>
  );
}
