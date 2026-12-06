import React, { Component, type ErrorInfo, type ReactNode } from 'react';
import { AlertOctagon, RotateCw, Home, ChevronDown, ChevronUp } from 'lucide-react';

interface Props {
  children: ReactNode;
  fallback?: ReactNode;
  onError?: (error: Error, errorInfo: ErrorInfo) => void;
}

interface State {
  hasError: boolean;
  error: Error | null;
  errorInfo: ErrorInfo | null;
  showDetails: boolean;
}

export class ErrorBoundary extends Component<Props, State> {
  public override state: State = {
    hasError: false,
    error: null,
    errorInfo: null,
    showDetails: false,
  };

  public static getDerivedStateFromError(error: Error): Partial<State> {
    return { hasError: true, error };
  }

  public override componentDidCatch(error: Error, errorInfo: ErrorInfo): void {
    this.setState({ errorInfo });
    this.props.onError?.(error, errorInfo);

    // Dispatch global error event for external loggers or APM
    if (typeof window !== 'undefined') {
      window.dispatchEvent(
        new CustomEvent('app:render-error', {
          detail: {
            message: error.message,
            stack: error.stack,
            componentStack: errorInfo.componentStack,
          },
        }),
      );
    }
  }

  private handleReset = () => {
    this.setState({
      hasError: false,
      error: null,
      errorInfo: null,
      showDetails: false,
    });
  };

  private handleReload = () => {
    if (typeof window !== 'undefined') {
      window.location.reload();
    }
  };

  private toggleDetails = () => {
    this.setState((prev) => ({ showDetails: !prev.showDetails }));
  };

  public override render(): ReactNode {
    if (this.state.hasError) {
      if (this.props.fallback) {
        return this.props.fallback;
      }

      return (
        <div
          role="alert"
          aria-live="assertive"
          className="min-h-[500px] flex items-center justify-center p-6 bg-[#08120D] text-[#E7F4EA]"
        >
          <div className="max-w-xl w-full bg-[#131E18] border border-[#BFC9C0]/30 rounded-2xl p-6 sm:p-8 shadow-2xl flex flex-col gap-5 text-left">
            {/* Header with warning icon */}
            <div className="flex items-center gap-3">
              <div className="w-12 h-12 rounded-xl bg-[#DC2626]/20 text-[#EF4444] border border-[#DC2626]/40 flex items-center justify-center shrink-0">
                <AlertOctagon size={26} aria-hidden="true" />
              </div>
              <div>
                <h1 className="text-lg sm:text-xl font-bold text-white tracking-tight">
                  Telemetry Render Interrupted
                </h1>
                <p className="text-xs sm:text-sm text-[#A6F3C4]/70 mt-0.5">
                  An unhandled exception occurred in the presentation layer.
                </p>
              </div>
            </div>

            {/* Error message callout */}
            <div className="p-3.5 rounded-xl bg-[#08120D] border border-white/10 font-mono text-xs text-[#EF4444] break-words">
              <strong>Error:</strong> {this.state.error?.message || 'Unknown runtime error'}
            </div>

            {/* Diagnostic Details Disclosure */}
            <div className="flex flex-col gap-2">
              <button
                type="button"
                onClick={this.toggleDetails}
                aria-expanded={this.state.showDetails}
                className="flex items-center justify-between text-xs font-mono text-[#A6F3C4] hover:text-white transition-colors py-1 cursor-pointer"
              >
                <span>Diagnostic Stack Trace</span>
                {this.state.showDetails ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
              </button>

              {this.state.showDetails && (
                <div className="p-3 bg-[#08120D] border border-white/5 rounded-xl overflow-x-auto max-h-48 text-[11px] font-mono text-white/70 leading-relaxed whitespace-pre-wrap">
                  {this.state.error?.stack || 'No stack trace available'}
                  {this.state.errorInfo?.componentStack && (
                    <>
                      {'\n\nComponent Hierarchy:'}
                      {this.state.errorInfo.componentStack}
                    </>
                  )}
                </div>
              )}
            </div>

            {/* Action buttons */}
            <div className="flex flex-wrap items-center gap-3 pt-2 border-t border-white/10">
              <button
                type="button"
                onClick={this.handleReset}
                className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-[#005A37] hover:bg-[#007045] text-white text-xs font-semibold shadow-xs transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#26734D]"
              >
                <RotateCw size={14} aria-hidden="true" />
                <span>Try Again</span>
              </button>

              <button
                type="button"
                onClick={this.handleReload}
                className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-white/10 hover:bg-white/15 text-white/90 text-xs font-medium border border-white/10 transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white/20"
              >
                <span>Reload Application</span>
              </button>

              <a
                href="/"
                className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-transparent hover:bg-white/5 text-[#A6F3C4] text-xs font-medium transition-colors ml-auto focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#26734D]"
              >
                <Home size={14} aria-hidden="true" />
                <span>Return to Dashboard</span>
              </a>
            </div>
          </div>
        </div>
      );
    }

    return this.props.children;
  }
}
