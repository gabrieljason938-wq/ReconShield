import * as React from 'react';
import { Loader2 } from 'lucide-react';
import { cn } from '../../lib/utils';

export interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: 'primary' | 'secondary' | 'destructive' | 'outline' | 'ghost';
  size?: 'sm' | 'md' | 'lg' | 'icon';
  loading?: boolean;
  loadingText?: string;
  leftIcon?: React.ReactNode;
  rightIcon?: React.ReactNode;
}

export const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  (
    {
      className,
      variant = 'primary',
      size = 'md',
      loading = false,
      loadingText,
      disabled = false,
      leftIcon,
      rightIcon,
      children,
      type = 'button',
      ...props
    },
    ref,
  ) => {
    const isDisabled = disabled || loading;

    const baseStyles =
      'inline-flex items-center justify-center font-semibold transition-all select-none rounded-lg focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-offset-2 disabled:cursor-not-allowed active:scale-[0.98]';

    const variantStyles: Record<NonNullable<ButtonProps['variant']>, string> = {
      primary:
        'bg-[#26734D] text-white hover:bg-[#1B5238] active:bg-[#133D29] focus-visible:ring-[#26734D] focus-visible:ring-offset-2 disabled:bg-[#26734D]/40 disabled:text-white/70 shadow-sm',
      secondary:
        'bg-[#E4F1E7] text-[#17211B] hover:bg-[#DFEBE1] active:bg-[#D9E6DC] border border-[#BFC9C0] focus-visible:ring-[#26734D] disabled:bg-[#E4F1E7]/40 disabled:text-[#69756D]/50 disabled:border-[#E5E7EB]',
      destructive:
        'bg-[#BA1A1A] text-white hover:bg-[#93000A] active:bg-[#780007] focus-visible:ring-[#BA1A1A] disabled:bg-[#BA1A1A]/40 disabled:text-white/70 shadow-sm',
      outline:
        'bg-white text-[#17211B] border border-[#E5E7EB] hover:bg-[#F8FAF8] hover:border-[#69756D] active:bg-[#EDF8F0] focus-visible:ring-[#26734D] disabled:bg-white disabled:text-[#69756D]/40 disabled:border-[#E5E7EB]',
      ghost:
        'bg-transparent text-[#26734D] hover:bg-[#EDF8F0] active:bg-[#DDF4E5] focus-visible:ring-[#26734D] disabled:bg-transparent disabled:text-[#69756D]/40',
    };

    const sizeStyles: Record<NonNullable<ButtonProps['size']>, string> = {
      sm: 'h-8 px-3 text-xs gap-1.5',
      md: 'h-10 px-4 text-sm gap-2', // 40px standard desktop
      lg: 'h-12 px-6 text-base gap-2.5', // 48px touch ergonomic
      icon: 'h-10 w-10 p-0',
    };

    return (
      <button
        ref={ref}
        type={type}
        disabled={isDisabled}
        aria-busy={loading ? 'true' : undefined}
        aria-disabled={isDisabled ? 'true' : undefined}
        className={cn(baseStyles, variantStyles[variant], sizeStyles[size], className)}
        {...props}
      >
        {loading ? (
          <>
            <Loader2 className="animate-spin shrink-0" size={size === 'sm' ? 14 : size === 'lg' ? 18 : 16} aria-hidden="true" />
            <span>{loadingText || children}</span>
          </>
        ) : (
          <>
            {leftIcon && <span className="shrink-0 flex items-center" aria-hidden="true">{leftIcon}</span>}
            {children}
            {rightIcon && <span className="shrink-0 flex items-center" aria-hidden="true">{rightIcon}</span>}
          </>
        )}
      </button>
    );
  },
);

Button.displayName = 'Button';
