import { useState, useEffect } from 'react';
import { useNavigate, useLocation } from 'react-router-dom';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { Mail, Lock, Eye, EyeOff, Shield, Check, AlertCircle, AlertTriangle, CheckCircle2 } from 'lucide-react';
import { LoginFormSchema, type LoginForm } from '@/types';
import { useAuth } from '@/features/auth/AuthContext';
import { useToastContext } from '@/context/ToastContext';
import { cn } from '@/lib/utils';
import { isApiError, API_ERROR_CODES } from '@/api/errors';

export default function LoginPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const { login } = useAuth();
  const { toast } = useToastContext();

  const [showPassword, setShowPassword] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [authError, setAuthError] = useState<string | null>(null);
  const [isSuccess, setIsSuccess] = useState(false);

  // Check if redirected here due to expired session
  useEffect(() => {
    const state = location.state as { sessionExpired?: boolean; message?: string } | null;
    if (state?.sessionExpired || state?.message) {
      toast.error(
        state.message || 'Your session has expired. Please sign in again.',
        'Session Expired',
      );
    }
  }, [location.state, toast]);

  const {
    register,
    handleSubmit,
    setError,
    formState: { errors },
  } = useForm<LoginForm>({
    resolver: zodResolver(LoginFormSchema) as any,
    defaultValues: {
      email: '',
      password: '',
      remember: true,
    },
  });

  const onSubmit = async (data: LoginForm) => {
    setIsSubmitting(true);
    setAuthError(null);
    setIsSuccess(false);

    try {
      await login(
        {
          email: data.email,
          password: data.password,
        },
        data.remember,
      );

      setIsSuccess(true);
      toast.success('Authenticated successfully. Redirecting to dashboard…', 'Signed In');

      // Short delay for visual confirmation before redirect
      setTimeout(() => {
        const from = (location.state as { from?: { pathname?: string } })?.from?.pathname || '/';
        navigate(from, { replace: true });
      }, 500);
    } catch (err: unknown) {
      setIsSuccess(false);
      setError('email', { type: 'manual' });
      setError('password', { type: 'manual' });

      if (isApiError(err)) {
        if (err.statusCode === 429 || err.code === API_ERROR_CODES.RATE_LIMITED) {
          const retryMsg = err.retryAfter
            ? `Too many login attempts. Please wait ${err.retryAfter} seconds before retrying.`
            : 'Too many login attempts. Please wait before retrying.';
          setAuthError(retryMsg);
        } else if (
          err.code === API_ERROR_CODES.NETWORK_ERROR ||
          err.code === API_ERROR_CODES.TIMEOUT ||
          err.statusCode === 503 ||
          err.statusCode === 502 ||
          err.statusCode === 504 ||
          (err.statusCode !== undefined && err.statusCode >= 500)
        ) {
          setAuthError('Authentication service is currently unavailable. Please try again later.');
        } else if (err.statusCode === 401) {
          const rawMsg = (err.message || '').toLowerCase();
          if (rawMsg.includes('deactivated') || rawMsg.includes('disabled') || rawMsg.includes('inactive')) {
            setAuthError('This account has been deactivated. Please contact your administrator.');
          } else {
            setAuthError('Incorrect email or password');
          }
        } else if (err.statusCode === 422) {
          setAuthError(err.message || 'Validation failed. Please verify your email and password.');
        } else {
          setAuthError('Incorrect email or password');
        }
      } else {
        setAuthError('Incorrect email or password');
      }
    } finally {
      setIsSubmitting(false);
    }
  };

  const isFormLoading = isSubmitting;
  const showSuccessBanner = isSuccess;
  const showInvalidBanner = !!authError;
  const bannerErrorMessage = authError || 'Incorrect email or password';

  return (
    <div className="min-h-screen relative flex flex-col justify-between overflow-x-hidden bg-[#F4F5F7] text-[#17211B] font-sans antialiased">
      {/* Ambient Decorative Pale-Mint Background Shapes */}
      <div className="fixed inset-0 pointer-events-none z-0 overflow-hidden" aria-hidden="true">
        <div className="absolute -top-32 -left-32 w-96 h-96 bg-[#EDF8F0] rounded-full blur-3xl opacity-80" />
        <div className="absolute top-1/3 -right-24 w-80 h-80 bg-[#DDF4E5] rounded-full blur-3xl opacity-50" />
        <div className="absolute -bottom-28 left-1/3 w-96 h-96 bg-[#EDF8F0] rounded-full blur-3xl opacity-60" />
      </div>

      {/* Header Bar */}
      <header className="relative z-10 w-full border-b border-[#E5E7EB] bg-white/80 backdrop-blur-md px-4 sm:px-6 lg:px-12 py-3.5">
        <div className="max-w-7xl mx-auto flex items-center justify-between gap-3">
          {/* Brand & Tagline */}
          <div className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-xl bg-[#1B5238] flex items-center justify-center text-white shadow-xs">
              <Shield className="w-5 h-5 text-white" aria-hidden="true" />
            </div>
            <div>
              <span className="text-lg font-bold tracking-tight text-[#17211B]">ReconShield</span>
              <span className="hidden sm:inline-block ml-2 text-xs font-medium text-[#4E9F76] bg-[#EDF8F0] px-2 py-0.5 rounded-full border border-[#DDF4E5]">
                Cybersecurity SaaS
              </span>
            </div>
          </div>

          {/* System Status Indicator */}
          <div className="flex items-center gap-2">
            <div className="flex items-center gap-1.5 text-xs text-[#69756D] bg-[#F4F5F7] px-3 py-1.5 rounded-xl border border-[#E5E7EB]">
              <span className="w-2 h-2 rounded-full bg-[#26734D] animate-pulse" />
              <span className="font-medium text-[#17211B]">Security Engine Online</span>
            </div>
          </div>
        </div>
      </header>

      {/* Main Split Layout */}
      <main className="relative z-10 flex-1 flex flex-col justify-center items-center py-8 sm:py-12 px-4 sm:px-6 lg:px-8">
        <div className="w-full max-w-5xl mx-auto grid grid-cols-1 lg:grid-cols-12 gap-8 lg:gap-14 items-center">
          
          {/* Left Column: Branding, Value Prop & Reassurance */}
          <div className="lg:col-span-6 flex flex-col justify-center space-y-5 sm:space-y-6 text-left">
            {/* Logo Badge */}
            <div className="inline-flex items-center gap-2.5 px-3 py-1.5 rounded-full bg-[#EDF8F0] border border-[#DDF4E5] w-fit shadow-xs">
              <Shield className="w-4 h-4 text-[#26734D]" aria-hidden="true" />
              <span className="text-xs font-semibold text-[#1B5238] tracking-wide">
                Enterprise Security Architecture
              </span>
            </div>

            <div>
              <h1 className="text-3xl sm:text-4xl lg:text-[42px] font-bold text-[#17211B] tracking-tight leading-[1.15]">
                Discover. Assess.<br />
                <span className="text-[#26734D]">Secure.</span>
              </h1>
              <p className="mt-3 text-sm sm:text-base text-[#69756D] leading-relaxed max-w-md">
                Continuous website vulnerability scanning, automated perimeter assessment, and actionable remediation workflows for small businesses, developers, and authorized security assessors.
              </p>
            </div>

            {/* Trust & Security Pillars Bento Highlights */}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-2 max-w-md">
              <div className="bg-white/90 border border-[#E5E7EB] rounded-2xl p-3.5 shadow-xs">
                <div className="flex items-center gap-2 text-xs font-bold text-[#17211B]">
                  <div className="w-6 h-6 rounded-lg bg-[#EDF8F0] text-[#26734D] flex items-center justify-center shrink-0">
                    <CheckCircle2 className="w-3.5 h-3.5" aria-hidden="true" />
                  </div>
                  WCAG 2.2 AA
                </div>
                <p className="text-[11px] text-[#69756D] mt-1">High-contrast accessibility standards</p>
              </div>

              <div className="bg-white/90 border border-[#E5E7EB] rounded-2xl p-3.5 shadow-xs">
                <div className="flex items-center gap-2 text-xs font-bold text-[#17211B]">
                  <div className="w-6 h-6 rounded-lg bg-[#EDF8F0] text-[#26734D] flex items-center justify-center shrink-0">
                    <Lock className="w-3.5 h-3.5" aria-hidden="true" />
                  </div>
                  Zero-Trust Audit
                </div>
                <p className="text-[11px] text-[#69756D] mt-1">Authorized scope verification</p>
              </div>
            </div>

            <div className="pt-1">
              <div className="flex items-center gap-2 text-xs text-[#69756D]">
                <span className="inline-block w-2 h-2 rounded-full bg-[#26734D] animate-pulse" />
                <span>Live Security Engine Active &bull; SSL/TLS Inspection v2.4</span>
              </div>
            </div>
          </div>

          {/* Right Column: Login Card */}
          <div className="lg:col-span-6 flex justify-center lg:justify-end w-full">
            <div className="w-full max-w-[440px] bg-white rounded-2xl border border-[#E5E7EB] shadow-[0_4px_20px_-2px_rgba(23,33,27,0.05),0_2px_6px_-1px_rgba(23,33,27,0.02)] p-6 sm:p-9 relative transition-all duration-300">
              
              {/* Card Header */}
              <div className="text-left mb-6">
                <h2 className="text-2xl font-bold text-[#17211B] tracking-tight">Welcome back</h2>
                <p className="text-sm text-[#69756D] mt-1.5">Sign in to continue to your security dashboard.</p>
              </div>

              {/* DYNAMIC STATE ALERTS */}

              {/* 1. Success Message Alert */}
              {showSuccessBanner && (
                <div
                  id="alert-success"
                  role="status"
                  aria-live="polite"
                  className="mb-5 p-3.5 rounded-xl bg-[#EDF8F0] border border-[#DDF4E5] flex items-center gap-2.5 text-xs font-medium text-[#1B5238] animate-slide-in text-left"
                >
                  <CheckCircle2 className="w-4 h-4 text-[#26734D] shrink-0" aria-hidden="true" />
                  <span>Signed in. Redirecting…</span>
                </div>
              )}

              {/* 2. Invalid Credentials Error Banner */}
              {showInvalidBanner && !showSuccessBanner && (
                <div
                  id="alert-invalid"
                  role="alert"
                  aria-live="assertive"
                  className="mb-5 p-3.5 rounded-xl bg-[#FEE2E2] border border-[#FECACA] flex items-center gap-2.5 text-xs font-semibold text-[#991B1B] animate-slide-in text-left"
                >
                  <AlertCircle className="w-4 h-4 text-[#DC2626] shrink-0" aria-hidden="true" />
                  <span>{bannerErrorMessage}</span>
                </div>
              )}

              {/* Form Body */}
              <form onSubmit={handleSubmit(onSubmit)} noValidate className="space-y-5">
                
                {/* Email Field */}
                <div className="text-left">
                  <label htmlFor="email-input" className="block text-xs font-semibold text-[#17211B] mb-1.5">
                    Email address
                  </label>
                  <div className="relative">
                    <div className="absolute inset-y-0 left-0 pl-3.5 flex items-center pointer-events-none text-[#69756D]">
                      <Mail className="w-4 h-4" aria-hidden="true" />
                    </div>
                    <input
                      id="email-input"
                      type="email"
                      autoComplete="email"
                      placeholder="name@company.com"
                      disabled={isFormLoading}
                      aria-invalid={!!errors.email || showInvalidBanner}
                      aria-describedby={errors.email ? 'email-error' : undefined}
                      className={cn(
                        'w-full pl-10 pr-4 py-2.5 rounded-xl border text-sm text-[#17211B] placeholder-[#69756D] placeholder:opacity-60 transition-colors shadow-xs',
                        'focus:outline-none focus:ring-2 focus:ring-[#26734D] focus:ring-offset-1',
                        errors.email || showInvalidBanner
                          ? 'border-[#DC2626] bg-[#FEF2F2]'
                          : 'border-[#E5E7EB] bg-white',
                        isFormLoading && 'opacity-60 bg-[#F4F5F7] cursor-not-allowed',
                      )}
                      {...register('email')}
                    />
                  </div>

                  {/* Inline Error for Empty/Invalid Email */}
                  {errors.email?.message && (
                    <p id="email-error" role="alert" className="mt-1.5 text-xs text-[#DC2626] font-medium flex items-center gap-1">
                      <AlertTriangle className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
                      <span>{errors.email.message}</span>
                    </p>
                  )}
                </div>

                {/* Password Field with Show/Hide Toggle */}
                <div className="text-left">
                  <label htmlFor="password-input" className="block text-xs font-semibold text-[#17211B] mb-1.5">
                    Password
                  </label>
                  <div className="relative">
                    <div className="absolute inset-y-0 left-0 pl-3.5 flex items-center pointer-events-none text-[#69756D]">
                      <Lock className="w-4 h-4" aria-hidden="true" />
                    </div>
                    <input
                      id="password-input"
                      type={showPassword ? 'text' : 'password'}
                      autoComplete="current-password"
                      placeholder="••••••••••••"
                      disabled={isFormLoading}
                      aria-invalid={!!errors.password || showInvalidBanner}
                      aria-describedby={errors.password ? 'password-error' : undefined}
                      className={cn(
                        'w-full pl-10 pr-11 py-2.5 rounded-xl border text-sm text-[#17211B] placeholder-[#69756D] placeholder:opacity-60 transition-colors shadow-xs',
                        'focus:outline-none focus:ring-2 focus:ring-[#26734D] focus:ring-offset-1',
                        errors.password || showInvalidBanner
                          ? 'border-[#DC2626] bg-[#FEF2F2]'
                          : 'border-[#E5E7EB] bg-white',
                        isFormLoading && 'opacity-60 bg-[#F4F5F7] cursor-not-allowed',
                      )}
                      {...register('password')}
                    />

                    {/* Show / Hide Toggle Button */}
                    <button
                      type="button"
                      id="toggle-password"
                      onClick={() => setShowPassword((prev) => !prev)}
                      disabled={isFormLoading}
                      className="absolute inset-y-0 right-0 pr-3.5 flex items-center text-[#69756D] hover:text-[#17211B] transition-colors focus:outline-none focus:text-[#26734D] rounded-r-xl"
                      aria-label={showPassword ? 'Hide password' : 'Show password'}
                    >
                      {showPassword ? (
                        <EyeOff className="w-4 h-4" aria-hidden="true" />
                      ) : (
                        <Eye className="w-4 h-4" aria-hidden="true" />
                      )}
                    </button>
                  </div>

                  {/* Inline Error for Empty Password */}
                  {errors.password?.message && (
                    <p id="password-error" role="alert" className="mt-1.5 text-xs text-[#DC2626] font-medium flex items-center gap-1">
                      <AlertTriangle className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
                      <span>{errors.password.message}</span>
                    </p>
                  )}
                </div>

                {/* Remember Me & Forgot Password */}
                <div className="flex items-center justify-between text-xs pt-0.5">
                  <label className="flex items-center gap-2 cursor-pointer select-none">
                    <input
                      type="checkbox"
                      id="remember-me"
                      disabled={isFormLoading}
                      className="w-4 h-4 rounded border-[#E5E7EB] text-[#26734D] focus:ring-[#26734D] focus:ring-offset-1 transition"
                      {...register('remember')}
                    />
                    <span className="text-[#17211B] font-medium">Remember me</span>
                  </label>

                  <a
                    href="#forgot"
                    onClick={(e) => {
                      e.preventDefault();
                      toast.info('Password recovery instructions sent to registered security contacts.', 'Account Recovery');
                    }}
                    className="font-semibold text-[#26734D] hover:text-[#1B5238] transition-colors underline-offset-2 hover:underline focus:outline-none focus:ring-1 focus:ring-[#26734D] rounded"
                  >
                    Forgot password?
                  </a>
                </div>

                {/* Full-Width Primary Button "Sign In" */}
                <button
                  type="submit"
                  id="submit-btn"
                  disabled={isFormLoading}
                  className={cn(
                    'w-full py-2.5 px-4 rounded-xl text-white text-sm font-semibold shadow-xs transition-all flex items-center justify-center gap-2',
                    'focus:outline-none focus:ring-2 focus:ring-[#26734D] focus:ring-offset-2',
                    showSuccessBanner
                      ? 'bg-[#1B5238] hover:bg-[#1B5238]'
                      : isFormLoading
                        ? 'bg-[#26734D]/80 cursor-wait'
                        : 'bg-[#26734D] hover:bg-[#1B5238] active:scale-[0.99]',
                    isFormLoading && 'opacity-80',
                  )}
                >
                  {isFormLoading ? (
                    <>
                      <svg className="animate-spin w-4 h-4 text-white" fill="none" viewBox="0 0 24 24" aria-hidden="true">
                        <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                        <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z" />
                      </svg>
                      <span>Verifying…</span>
                    </>
                  ) : showSuccessBanner ? (
                    <>
                      <Check className="w-4 h-4 text-white" aria-hidden="true" />
                      <span>Authenticated</span>
                    </>
                  ) : (
                    <span>Sign In</span>
                  )}
                </button>

                {/* Register Link */}
                <div className="text-center pt-1 text-xs text-[#69756D]">
                  Don&apos;t have an account?{' '}
                  <a
                    href="#register"
                    onClick={(e) => {
                      e.preventDefault();
                      toast.info('Account registrations require organizational invite from your security administrator.', 'Enterprise Access');
                    }}
                    className="font-semibold text-[#26734D] hover:text-[#1B5238] hover:underline ml-1"
                  >
                    Register
                  </a>
                </div>

                {/* Divider */}
                <div className="border-t border-[#E5E7EB] pt-4" />

                {/* Small Trust Note with Lock Icon */}
                <div className="flex items-center justify-center gap-1.5 text-[11px] text-[#69756D]">
                  <Lock className="w-3.5 h-3.5 text-[#26734D] shrink-0" aria-hidden="true" />
                  <span>For authorized security assessments only.</span>
                </div>

              </form>
            </div>
          </div>

        </div>
      </main>

      {/* Global Footer */}
      <footer className="relative z-10 w-full border-t border-[#E5E7EB] bg-white py-4 px-4 sm:px-6 lg:px-12 text-xs text-[#69756D]">
        <div className="max-w-7xl mx-auto flex flex-col sm:flex-row items-center justify-between gap-3 text-center sm:text-left">
          <div className="flex flex-wrap items-center justify-center sm:justify-start gap-2">
            <span className="font-semibold text-[#17211B]">ReconShield &copy; {new Date().getFullYear()}</span>
            <span>&bull;</span>
            <span>Enterprise Attack Surface Discovery &amp; Vulnerability Platform</span>
          </div>
          <div className="flex items-center gap-4 text-[11px]">
            <a href="#terms" className="hover:text-[#17211B] hover:underline">
              Terms of Service
            </a>
            <a href="#privacy" className="hover:text-[#17211B] hover:underline">
              Privacy Policy
            </a>
            <a href="#security" className="hover:text-[#17211B] hover:underline">
              Security Disclosure
            </a>
          </div>
        </div>
      </footer>
    </div>
  );
}
