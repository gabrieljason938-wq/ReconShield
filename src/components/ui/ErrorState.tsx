import * as React from 'react';
import { AlertCircle, RefreshCw } from 'lucide-react';
import { cn } from '../../lib/utils';
import { Button } from './Button';

export interface ErrorStateProps extends React.HTMLAttributes<HTMLDivElement> {
  icon?: React.ReactNode;
  title?: string;
  message: string;
  onRetry?: () => void;
  retryLabel?: string;
}

export function ErrorState({
  icon,
  title = 'Something went wrong',
  message,
  onRetry,
  retryLabel = 'Try again',
  className,
  ...props
}: ErrorStateProps) {
  return (
    <div
      role="alert"
      aria-live="assertive"
      className={cn(
        'flex flex-col items-center justify-center py-12 px-6 text-center rounded-2xl bg-white border border-[#FFDAD6] shadow-xs',
        className,
      )}
      {...props}
    >
      <div
        className="w-14 h-14 rounded-2xl bg-[#FFDAD6] flex items-center justify-center text-[#93000A] mb-4"
        aria-hidden="true"
      >
        {icon || <AlertCircle size={24} />}
      </div>

      <h3 className="text-base font-bold text-[#17211B] mb-1">{title}</h3>
      <p className="text-xs text-[#69756D] max-w-sm mb-5 leading-relaxed">{message}</p>

      {onRetry && (
        <Button
          variant="primary"
          size="sm"
          onClick={onRetry}
          leftIcon={<RefreshCw size={14} />}
        >
          {retryLabel}
        </Button>
      )}
    </div>
  );
}
