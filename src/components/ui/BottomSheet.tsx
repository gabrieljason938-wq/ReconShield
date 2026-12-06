import * as React from 'react';
import { createPortal } from 'react-dom';
import { X } from 'lucide-react';
import { cn } from '../../lib/utils';

export interface BottomSheetProps {
  isOpen: boolean;
  onClose: () => void;
  title?: React.ReactNode;
  children: React.ReactNode;
  footer?: React.ReactNode;
  className?: string;
  maxHeight?: string;
}

export function BottomSheet({
  isOpen,
  onClose,
  title,
  children,
  footer,
  className,
  maxHeight = 'max-h-[85vh]',
}: BottomSheetProps) {
  const sheetRef = React.useRef<HTMLDivElement>(null);
  const titleId = React.useId();

  React.useEffect(() => {
    if (isOpen) {
      const originalOverflow = document.body.style.overflow;
      document.body.style.overflow = 'hidden';

      const handleKeyDown = (e: KeyboardEvent) => {
        if (e.key === 'Escape') {
          e.preventDefault();
          onClose();
        }
      };

      window.addEventListener('keydown', handleKeyDown);

      // Focus close button or first interactive element
      const firstInteractive = sheetRef.current?.querySelector<HTMLElement>(
        'button, [href], input, select, textarea',
      );
      firstInteractive?.focus();

      return () => {
        document.body.style.overflow = originalOverflow;
        window.removeEventListener('keydown', handleKeyDown);
      };
    }
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  const content = (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby={title ? titleId : undefined}
      className="fixed inset-0 z-50 flex flex-col justify-end"
    >
      {/* Backdrop */}
      <div
        className="fixed inset-0 bg-black/50 backdrop-blur-xs transition-opacity animate-fade-in"
        onClick={onClose}
        aria-hidden="true"
      />

      {/* Sheet Surface */}
      <div
        ref={sheetRef}
        className={cn(
          'relative w-full rounded-t-3xl bg-white border-t border-[#E5E7EB] shadow-2xl transition-all z-10 flex flex-col',
          'max-w-2xl mx-auto',
          maxHeight,
          className,
        )}
      >
        {/* Grab Handle */}
        <div className="flex items-center justify-center pt-3 pb-1 shrink-0" aria-hidden="true">
          <div className="w-12 h-1.5 rounded-full bg-[#E5E7EB]" />
        </div>

        {/* Header */}
        <div className="flex items-center justify-between px-6 py-3 border-b border-[#E5E7EB]">
          {title ? (
            <h2 id={titleId} className="text-base font-bold text-[#17211B] truncate">
              {title}
            </h2>
          ) : (
            <div />
          )}

          <button
            type="button"
            onClick={onClose}
            aria-label="Close sheet"
            className="p-1.5 rounded-lg text-[#69756D] hover:text-[#17211B] hover:bg-[#F4F5F7] transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#26734D]"
          >
            <X size={18} aria-hidden="true" />
          </button>
        </div>

        {/* Body */}
        <div className="px-6 py-4 overflow-y-auto flex-1 text-left">{children}</div>

        {/* Optional Footer */}
        {footer && (
          <div className="px-6 py-3 border-t border-[#E5E7EB] bg-[#F8FAF8] rounded-b-none shrink-0 flex items-center justify-end gap-2.5">
            {footer}
          </div>
        )}
      </div>
    </div>
  );

  return typeof document !== 'undefined' ? createPortal(content, document.body) : null;
}
