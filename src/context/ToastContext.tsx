import * as React from 'react';
import { ToastRegion, type ToastItem, type ToastVariant } from '@/components/ui/Toast';

interface ToastContextValue {
  toasts: ToastItem[];
  addToast: (
    messageOrOptions: string | { message: string; title?: string; variant?: ToastVariant; duration?: number },
    variant?: ToastVariant,
  ) => string;
  dismissToast: (id: string) => void;
  toast: {
    success: (message: string, title?: string, duration?: number) => string;
    error: (message: string, title?: string, duration?: number) => string;
    warning: (message: string, title?: string, duration?: number) => string;
    info: (message: string, title?: string, duration?: number) => string;
  };
}

const ToastContext = React.createContext<ToastContextValue | null>(null);

let globalToastHandler: ((item: Omit<ToastItem, 'id'>) => void) | null = null;

/**
 * Dispatch toast notification from anywhere, including outside React components
 * (such as API client interceptors or error handlers).
 */
export function showGlobalToast(
  message: string,
  variant: ToastVariant = 'info',
  title?: string,
  duration = 5000,
) {
  if (globalToastHandler) {
    globalToastHandler({ message, variant, title, duration });
  } else {
    console.warn('[Toast] No active ToastProvider to display toast:', message);
  }
}

export function ToastProvider({ children }: { children: React.ReactNode }) {
  const [toasts, setToasts] = React.useState<ToastItem[]>([]);
  const counterRef = React.useRef(0);

  const dismissToast = React.useCallback((id: string) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const addToast = React.useCallback(
    (
      messageOrOptions: string | { message: string; title?: string; variant?: ToastVariant; duration?: number },
      variant: ToastVariant = 'info',
    ) => {
      const id = `toast-${++counterRef.current}-${Date.now()}`;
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

  React.useEffect(() => {
    globalToastHandler = (item) => {
      const id = `toast-${++counterRef.current}-${Date.now()}`;
      setToasts((prev) => [...prev, { id, ...item }]);
    };
    return () => {
      globalToastHandler = null;
    };
  }, []);

  const toast = React.useMemo(
    () => ({
      success: (message: string, title?: string, duration?: number) =>
        addToast({ message, title, variant: 'success', duration }),
      error: (message: string, title?: string, duration?: number) =>
        addToast({ message, title, variant: 'error', duration }),
      warning: (message: string, title?: string, duration?: number) =>
        addToast({ message, title, variant: 'warning', duration }),
      info: (message: string, title?: string, duration?: number) =>
        addToast({ message, title, variant: 'info', duration }),
    }),
    [addToast],
  );

  return (
    <ToastContext.Provider value={{ toasts, addToast, dismissToast, toast }}>
      {children}
      <ToastRegion toasts={toasts} onDismiss={dismissToast} position="top-right" />
    </ToastContext.Provider>
  );
}

export function useToastContext(): ToastContextValue {
  const context = React.useContext(ToastContext);
  if (!context) {
    throw new Error('useToastContext must be used within a ToastProvider');
  }
  return context;
}
