import * as React from 'react';
import { AlertCircle } from 'lucide-react';
import { cn } from '../../lib/utils';

export interface InlineErrorProps extends React.HTMLAttributes<HTMLParagraphElement> {
  message?: string;
}

export const InlineError = React.forwardRef<HTMLParagraphElement, InlineErrorProps>(
  ({ message, children, className, id, ...props }, ref) => {
    const content = message || children;
    if (!content) return null;

    return (
      <p
        ref={ref}
        id={id}
        role="alert"
        aria-live="polite"
        className={cn(
          'flex items-center gap-1.5 text-xs font-medium text-[#BA1A1A] mt-1.5',
          className,
        )}
        {...props}
      >
        <AlertCircle size={14} className="shrink-0" aria-hidden="true" />
        <span>{content}</span>
      </p>
    );
  },
);

InlineError.displayName = 'InlineError';
