import * as React from 'react';
import { X, CheckCircle2, AlertCircle, AlertTriangle, Info } from 'lucide-react';
import { cn } from '../../lib/utils';

export type ToastVariant = 'success' | 'error' | 'info' | 'warning';

export interface ToastItem {
  id: string;
  title?: string;
  message: string;
  variant?: ToastVariant;
  duration?: number;
}

export interface ToastProps extends ToastItem {
  onDismiss: (id: string) => void;
}

const VARIANT_CONFIG: Record<
  ToastVariant,
  {
    Icon: React.ElementType;
    containerClass: string;
    iconClass: string;
    titleClass: string;
  }
> = {
  success: {
    Icon: CheckCircle2,
    containerClass: 'bg-white border-[#86EFAC] text-[#17211B] shadow-xl',
    iconClass: 'text-[#26734D]',
    titleClass: 'text-[#26734D]',
  },
  error: {
    Icon: AlertCircle,
    containerClass: 'bg-white border-[#FFB4AB] text-[#17211B] shadow-xl',
    iconClass: 'text-[#BA1A1A]',
    titleClass: 'text-[#BA1A1A]',
  },
  warning: {
    Icon: AlertTriangle,
    containerClass: 'bg-white border-[#FDE68A] text-[#17211B] shadow-xl',
    iconClass: 'text-[#B45309]',
    titleClass: 'text-[#B45309]',
  },
  info: {
    Icon: Info,
    containerClass: 'bg-white border-[#BFC9C0] text-[#17211B] shadow-xl',
    iconClass: 'text-[#26734D]',
    titleClass: 'text-[#17211B]',
  },
};

export function Toast({
  id,
  title,
  message,
  variant = 'info',
  duration = 5000,
  onDismiss,
}: ToastProps) {
  React.useEffect(() => {
    if (duration <= 0) return;
    const timer = setTimeout(() => onDismiss(id), duration);
    return () => clearTimeout(timer);
  }, [id, duration, onDismiss]);

  const config = VARIANT_CONFIG[variant];
  const { Icon, containerClass, iconClass, titleClass } = config;

  return (
    <div
      role="status"
      aria-live={variant === 'error' ? 'assertive' : 'polite'}
      className={cn(
        'pointer-events-auto flex items-start gap-3 p-4 rounded-xl border text-left min-w-[280px] max-w-sm transition-all duration-200 animate-slide-in',
        containerClass,
      )}
    >
      <Icon size={18} className={cn('shrink-0 mt-0.5', iconClass)} aria-hidden="true" />

      <div className="flex flex-col flex-1 min-w-0">
        {title && <span className={cn('text-xs font-bold', titleClass)}>{title}</span>}
        <p className="text-xs text-[#17211B] leading-relaxed mt-0.5">{message}</p>
      </div>

      <button
        type="button"
        onClick={() => onDismiss(id)}
        aria-label="Dismiss notification"
        className="shrink-0 p-2 rounded-lg text-[#69756D] hover:text-[#17211B] hover:bg-[#F4F5F7] transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#26734D] min-h-[44px] min-w-[44px] flex items-center justify-center -mr-2 -mt-2"
      >
        <X size={16} aria-hidden="true" />
      </button>
    </div>
  );
}

export interface ToastRegionProps {
  toasts: ToastItem[];
  onDismiss: (id: string) => void;
  position?: 'top-right' | 'top-left' | 'bottom-right' | 'bottom-left';
}

export function ToastRegion({
  toasts,
  onDismiss,
  position = 'top-right',
}: ToastRegionProps) {
  if (toasts.length === 0) return null;

  const positionStyles = {
    'top-right': 'top-4 right-4 items-end',
    'top-left': 'top-4 left-4 items-start',
    'bottom-right': 'bottom-4 right-4 items-end',
    'bottom-left': 'bottom-4 left-4 items-start',
  };

  return (
    <div
      aria-label="Notifications"
      className={cn(
        'fixed z-50 flex flex-col gap-2.5 pointer-events-none max-w-full',
        positionStyles[position],
      )}
    >
      {toasts.map((toast) => (
        <Toast key={toast.id} {...toast} onDismiss={onDismiss} />
      ))}
    </div>
  );
}

export function useToast() {
  const [toasts, setToasts] = React.useState<ToastItem[]>([]);
  const counter = React.useRef(0);

  const addToast = React.useCallback(
    (
      messageOrOptions: string | { message: string; title?: string; variant?: ToastVariant; duration?: number },
      variant: ToastVariant = 'info',
    ) => {
      const id = `toast-${++counter.current}-${Date.now()}`;
      if (typeof messageOrOptions === 'string') {
        setToasts((prev) => [...prev, { id, message: messageOrOptions, variant }]);
      } else {
        setToasts((prev) => [
          ...prev,
          {
            id,
            message: messageOrOptions.message,
            title: messageOrOptions.title,
            variant: messageOrOptions.variant || 'info',
            duration: messageOrOptions.duration,
          },
        ]);
      }
      return id;
    },
    [],
  );

  const dismissToast = React.useCallback((id: string) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  return { toasts, addToast, dismissToast };
}
