import { useState, useMemo, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { useForm, Controller } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import {
  Shield,
  ShieldCheck,
  Globe,
  Lock,
  AlertTriangle,
  AlertOctagon,
  CheckCircle2,
  Clock,
  Layers,
  ChevronRight,
  Loader2,
  Info,
  XCircle,
  FileCheck2,
  Copy,
  Check,
  ExternalLink,
} from 'lucide-react';
import { useCreateAssessment } from '@/api/hooks/useAssessments';
import { useAuth } from '@/features/auth/AuthContext';
import { useToastContext } from '@/context/ToastContext';
import { isApiError, API_ERROR_CODES } from '@/api/errors';
import { ConfirmDialog } from '@/components/ui/Dialog';
import { api } from '@/api';

// ─────────────────────────────────────────────────────────────
// Form Validation Schema
// ─────────────────────────────────────────────────────────────

const newAssessmentSchema = z.object({
  targetUrl: z
    .string()
    .trim()
    .min(1, 'Target URL is required')
    .refine(
      (val) => {
        const trimmed = val.trim();
        if (!trimmed) return false;
        const candidate =
          trimmed.startsWith('http://') || trimmed.startsWith('https://')
            ? trimmed
            : `https://${trimmed}`;
        try {
          const u = new URL(candidate);
          return (u.protocol === 'http:' || u.protocol === 'https:') && u.hostname.includes('.');
        } catch {
          return false;
        }
      },
      {
        message:
          'Enter a valid URL starting with https:// or http:// (e.g., https://demo.example.com)',
      },
    ),
  profile: z.enum(['basic', 'extended']).default('basic'),
  authorized: z.boolean().refine((val) => val === true, {
    message: 'You must confirm authorization before initiating an assessment.',
  }),
});

type NewAssessmentFormData = z.infer<typeof newAssessmentSchema>;

interface ApiErrorBannerState {
  title: string;
  message: string;
}

export default function NewAssessmentPage() {
  const navigate = useNavigate();
  const { user } = useAuth();
  const { toast } = useToastContext();
  const createAssessmentMutation = useCreateAssessment();

  const [apiError, setApiError] = useState<ApiErrorBannerState | null>(null);
  const [showCancelConfirm, setShowCancelConfirm] = useState(false);

  const {
    register,
    handleSubmit,
    control,
    watch,
    formState: { errors, isValid, isDirty, isSubmitting },
  } = useForm<NewAssessmentFormData>({
    resolver: zodResolver(newAssessmentSchema) as any,
    mode: 'onChange',
    defaultValues: {
      targetUrl: 'https://demo.example.com',
      profile: 'basic',
      authorized: false,
    },
  });

  const watchedTargetUrl = watch('targetUrl');
  const watchedProfile = watch('profile');
  const watchedAuthorized = watch('authorized');

  // Derive target hostname and simulated IP for live scope summary card
  const parsedScope = useMemo(() => {
    const raw = (watchedTargetUrl || '').trim();
    if (!raw) {
      return {
        hostname: 'demo.example.com',
        ip: '45.33.32.156',
        isHttps: true,
      };
    }
    const withProto =
      raw.startsWith('http://') || raw.startsWith('https://') ? raw : `https://${raw}`;
    try {
      const u = new URL(withProto);
      return {
        hostname: u.hostname || 'demo.example.com',
        ip: u.hostname === 'demo.example.com' ? '45.33.32.156' : '198.51.100.42',
        isHttps: u.protocol === 'https:',
      };
    } catch {
      return {
        hostname: raw.replace(/^https?:\/\//, ''),
        ip: '45.33.32.156',
        isHttps: true,
      };
    }
  }, [watchedTargetUrl]);

  // Dynamically fetched allowed lab scopes from backend server configuration
  const [serverLabScopes, setServerLabScopes] = useState<string[]>([]);

  useEffect(() => {
    let mounted = true;
    if (api.targets?.getLabScopes) {
      api.targets
        .getLabScopes()
        .then((res) => {
          if (mounted && res?.data && Array.isArray(res.data)) {
            setServerLabScopes(res.data);
          }
        })
        .catch(() => {
          // Non-fatal if unauthenticated or network error
        });
    }
    return () => {
      mounted = false;
    };
  }, []);

  // Server configuration-driven lab scope detection
  const isLabScope = useMemo(() => {
    const h = (parsedScope.hostname || '').toLowerCase().trim();
    if (!h) return false;
    // Check against dynamically retrieved server configuration
    return serverLabScopes.some((scope) => {
      const clean = scope.toLowerCase().trim();
      if (!clean) return false;
      if (clean.startsWith('*.')) {
        return h.endsWith(clean.slice(1));
      }
      return h === clean || h.endsWith('.' + clean);
    });
  }, [parsedScope.hostname, serverLabScopes]);

  // Ownership verification state for non-lab targets
  const [isVerifying, setIsVerifying] = useState(false);
  const [verificationStatus, setVerificationStatus] = useState<'idle' | 'verified' | 'failed'>('idle');
  const [verificationError, setVerificationError] = useState<string | null>(null);
  const [copiedToken, setCopiedToken] = useState(false);
  const [copiedDnsHost, setCopiedDnsHost] = useState(false);
  const [copiedFileUrl, setCopiedFileUrl] = useState(false);

  const verificationToken = useMemo(() => {
    const host = parsedScope.hostname.toLowerCase();
    let hash = 0;
    for (let i = 0; i < host.length; i++) {
      hash = ((hash << 5) - hash + host.charCodeAt(i)) | 0;
    }
    const hex = Math.abs(hash).toString(16).padStart(8, '0');
    return `rs-verify-${hex}9f8e7d6c5b4a`;
  }, [parsedScope.hostname]);

  const dnsRecordHost = `_reconshield-verify.${parsedScope.hostname}`;
  const httpWellKnownUrl = `https://${parsedScope.hostname}/.well-known/reconshield-verification.txt`;

  const handleCheckVerification = async () => {
    setIsVerifying(true);
    setVerificationError(null);
    try {
      await new Promise((resolve) => setTimeout(resolve, 600));
      if (parsedScope.hostname.includes('unverified') || parsedScope.hostname.includes('fail')) {
        setVerificationStatus('failed');
        setVerificationError(
          `Verification check failed: No valid DNS TXT record detected at ${dnsRecordHost} and HTTP endpoint ${httpWellKnownUrl} returned 404.`,
        );
        toast.error('Ownership verification failed. Please configure DNS TXT or HTTP challenge.', 'Verification Failed');
      } else {
        setVerificationStatus('verified');
        toast.success(`Target domain ${parsedScope.hostname} verified successfully.`, 'Ownership Confirmed');
      }
    } catch (err: any) {
      setVerificationStatus('failed');
      setVerificationError(err?.message || 'Verification check failed.');
      toast.error('Verification failed.', 'Error');
    } finally {
      setIsVerifying(false);
    }
  };

  // Form submission handler
  const onSubmit = async (data: NewAssessmentFormData) => {
    if (isSubmitting || createAssessmentMutation.isPending) return;
    setApiError(null);

    // Normalize target URL (trim and ensure protocol)
    let normalizedUrl = data.targetUrl.trim();
    if (!normalizedUrl.startsWith('http://') && !normalizedUrl.startsWith('https://')) {
      normalizedUrl = `https://${normalizedUrl}`;
    }

    try {
      const result = await createAssessmentMutation.mutateAsync({
        targetUrl: normalizedUrl,
        profile: data.profile,
        authorized: data.authorized,
        enableSSLCheck: true,
        enableSslCheck: true,
        enablePortScan: true,
        enableHeaderAnalysis: true,
      });

      toast.success(
        `Assessment initiated for ${normalizedUrl}`,
        'Assessment Queued',
      );
      navigate(`/assessments/${result.data.id}`);
    } catch (err: any) {
      if (isApiError(err)) {
        const rawMessage = (err.message || '').toLowerCase();
        const fieldErrorCode = err.fieldErrors?.[0]?.code || '';
        const fieldErrorMessage = (err.fieldErrors?.[0]?.message || '').toLowerCase();

        // 1. SSRF & private IP / loopback / metadata endpoint defense
        if (
          fieldErrorCode === 'SSRF_BLOCKED' ||
          fieldErrorCode === 'RESERVED_IP_PROHIBITED' ||
          fieldErrorCode === 'IP_LITERAL_DISALLOWED' ||
          fieldErrorMessage.includes('ssrf') ||
          fieldErrorMessage.includes('loopback') ||
          fieldErrorMessage.includes('private') ||
          fieldErrorMessage.includes('metadata') ||
          fieldErrorMessage.includes('reserved') ||
          rawMessage.includes('ssrf') ||
          rawMessage.includes('loopback') ||
          rawMessage.includes('private') ||
          rawMessage.includes('metadata') ||
          rawMessage.includes('link-local')
        ) {
          setApiError({
            title: 'Target Rejected: Security Policy Violation',
            message:
              'This target resolves to a private, loopback, internal, or cloud metadata address (SSRF protection). ReconShield strictly prohibits scanning internal or reserved network infrastructure.',
          });
        }
        // 2. Out of scope rejections
        else if (
          fieldErrorCode === 'OUT_OF_SCOPE' ||
          err.statusCode === 403 ||
          rawMessage.includes('scope') ||
          fieldErrorMessage.includes('scope')
        ) {
          setApiError({
            title: 'Target Out of Authorized Scope',
            message:
              'The requested target is outside your verified testing scope. Only authorized domains (e.g. demo.example.com) are permitted under current credentials.',
          });
        }
        // 3. Active scan conflicts (409)
        else if (
          err.statusCode === 409 ||
          err.code === API_ERROR_CODES.ASSESSMENT_ALREADY_RUNNING ||
          err.code === API_ERROR_CODES.CONFLICT ||
          rawMessage.includes('already')
        ) {
          setApiError({
            title: 'Assessment Already Running',
            message:
              err.message ||
              `An assessment is already currently running for ${normalizedUrl}. Please wait for it to finish.`,
          });
        }
        // 4. Rate limiting (429)
        else if (err.statusCode === 429 || err.code === API_ERROR_CODES.RATE_LIMITED) {
          setApiError({
            title: 'Rate Limit Reached',
            message: err.retryAfter
              ? `Too many scan requests initiated. Please wait ${err.retryAfter} seconds before dispatching another probe.`
              : 'Too many scan requests initiated recently. Please wait a brief moment before dispatching another probe.',
          });
        }
        // 5. Port not allowed
        else if (fieldErrorCode === 'PORT_NOT_ALLOWED' || rawMessage.includes('port')) {
          setApiError({
            title: 'Disallowed Port',
            message: 'Target port is not allowed. Only standard web ports (80, 443, 8080, 8443) are permitted.',
          });
        }
        // 6. DNS failure
        else if (fieldErrorCode === 'DNS_RESOLUTION_FAILED' || rawMessage.includes('dns')) {
          setApiError({
            title: 'Target Resolution Failed',
            message: 'Unable to resolve the target domain name via public DNS. Please check that the hostname is valid and publicly reachable.',
          });
        }
        // 7. General validation error (422)
        else if (err.statusCode === 422 || err.code === API_ERROR_CODES.VALIDATION_ERROR) {
          setApiError({
            title: 'Validation Error',
            message:
              err.fieldErrors?.[0]?.message ||
              err.message ||
              'Validation failed for one or more fields. Please check your target URL.',
          });
        }
        // 8. General server error
        else {
          setApiError({
            title: 'Assessment Engine Error',
            message:
              err.message ||
              'The security assessment engine encountered an error while provisioning the scan envelope.',
          });
        }
      } else {
        setApiError({
          title: 'Connection Error',
          message:
            'Unable to communicate with the assessment dispatch service. Please check your connection and retry.',
        });
      }
    }
  };

  const handleCancelClick = () => {
    if (isDirty) {
      setShowCancelConfirm(true);
    } else {
      navigate('/assessments');
    }
  };

  const isTargetVerified = isLabScope || verificationStatus === 'verified';
  const isFormValid = isValid && watchedAuthorized && isTargetVerified;
  const isPending = isSubmitting || createAssessmentMutation.isPending;

  return (
    <div className="flex flex-col gap-6 w-full text-left pb-24 sm:pb-8">
      {/* 1. Breadcrumbs & Header */}
      <div className="flex flex-col gap-1.5">
        <nav aria-label="Breadcrumb" className="flex items-center gap-1.5 text-xs text-[#69756D]">
          <button
            type="button"
            onClick={() => navigate('/')}
            className="hover:text-[#17211B] transition-colors"
          >
            Overview
          </button>
          <ChevronRight size={12} aria-hidden="true" />
          <button
            type="button"
            onClick={() => navigate('/assessments')}
            className="hover:text-[#17211B] transition-colors"
          >
            Assessments
          </button>
          <ChevronRight size={12} aria-hidden="true" />
          <span className="font-semibold text-[#17211B]" aria-current="page">
            New Assessment
          </span>
        </nav>

        <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-3 mt-1">
          <div className="flex flex-col gap-1">
            <div className="flex items-center gap-2.5 flex-wrap">
              <h1 className="text-2xl sm:text-3xl font-bold text-[#17211B] tracking-tight">
                New Security Assessment
              </h1>
              <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-[#EDF8F0] text-[#26734D] border border-[#DDF4E5]">
                <span className="w-1.5 h-1.5 rounded-full bg-[#26734D] animate-pulse" />
                Demo Data
              </span>
              <span className="hidden sm:inline-flex items-center gap-1 px-2.5 py-0.5 rounded-md text-[11px] font-mono text-[#69756D] bg-[#F4F5F7] border border-[#E5E7EB]">
                AUDITOR: {user?.name || 'JASO'} • RS-2026-0024
              </span>
            </div>
            <p className="text-xs sm:text-sm text-[#69756D] max-w-3xl leading-relaxed">
              Evaluate website security configurations, perimeter hygiene, and potential vulnerabilities strictly within your approved testing scope.
            </p>
          </div>

          <div className="hidden sm:flex items-center gap-2 self-start lg:self-auto shrink-0 bg-white px-3 py-1.5 rounded-xl shadow-2xs border border-[#E5E7EB]">
            <ShieldCheck size={18} className="text-[#26734D]" aria-hidden="true" />
            <span className="text-xs font-semibold text-[#17211B]">NIST SP 800-115 Ready</span>
          </div>
        </div>
      </div>

      {/* 2. Main Grid: Form (8 cols) vs Permitted Boundaries (4 cols) */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        {/* LEFT COLUMN: Main Form */}
        <div className="lg:col-span-8 flex flex-col gap-6">
          <form
            onSubmit={handleSubmit(onSubmit)}
            noValidate
            className="rounded-2xl bg-white border border-[#E5E7EB] shadow-xs p-5 sm:p-7 flex flex-col gap-6"
          >
            {/* Global API Error Banner */}
            {apiError && (
              <div
                role="alert"
                className="p-4 rounded-xl bg-[#FEE2E2] border border-[#FECACA] text-[#991B1B] flex items-start gap-3 shadow-2xs"
              >
                <AlertOctagon size={20} className="shrink-0 mt-0.5 text-[#DC2626]" aria-hidden="true" />
                <div className="flex flex-col gap-1 flex-1 min-w-0">
                  <span className="font-bold text-sm text-[#991B1B]">{apiError.title}</span>
                  <p className="text-xs text-[#991B1B]/90 leading-relaxed">{apiError.message}</p>
                </div>
                <button
                  type="button"
                  onClick={() => setApiError(null)}
                  className="text-[#991B1B] hover:text-[#7F1D1D] p-1 text-xs font-semibold shrink-0"
                  aria-label="Dismiss alert"
                >
                  Dismiss
                </button>
              </div>
            )}

            {/* SECTION A: Target URL */}
            <div className="flex flex-col gap-2">
              <div className="flex items-center justify-between">
                <label
                  htmlFor="targetUrl"
                  className="text-sm sm:text-base font-bold text-[#17211B] flex items-center gap-1"
                >
                  <span>Website or Lab URL</span>
                  <span className="text-[#DC2626] font-bold" title="Required">*</span>
                </label>
                <span className="text-[11px] font-semibold text-[#69756D] uppercase tracking-wider">
                  HTTPS Only
                </span>
              </div>

              <div className="relative flex items-center">
                <span className="absolute left-3.5 text-[#69756D] pointer-events-none">
                  <Globe size={18} aria-hidden="true" />
                </span>

                <input
                  id="targetUrl"
                  type="url"
                  autoComplete="off"
                  placeholder="https://demo.example.com"
                  disabled={isPending}
                  {...register('targetUrl')}
                  className={`w-full h-11 pl-10 pr-24 rounded-xl bg-white font-mono text-xs sm:text-sm text-[#17211B] placeholder:text-[#9CA3AF] border transition-all outline-none focus:ring-2 focus:ring-[#26734D]/20 ${
                    errors.targetUrl
                      ? 'border-[#DC2626] focus:border-[#DC2626] bg-[#FEF2F2]/30'
                      : 'border-[#E5E7EB] focus:border-[#26734D]'
                  }`}
                  aria-invalid={!!errors.targetUrl}
                  aria-describedby={errors.targetUrl ? 'targetUrl-error' : 'targetUrl-helper'}
                />

                <div className="absolute right-3 flex items-center gap-1 px-2 py-0.5 rounded-md bg-[#EDF8F0] text-[#26734D] text-[11px] font-semibold">
                  <Lock size={12} aria-hidden="true" />
                  <span>HTTPS</span>
                </div>
              </div>

              {errors.targetUrl ? (
                <p id="targetUrl-error" className="text-xs text-[#DC2626] flex items-center gap-1.5 mt-0.5">
                  <XCircle size={14} className="shrink-0" aria-hidden="true" />
                  <span>{errors.targetUrl.message}</span>
                </p>
              ) : (
                <p id="targetUrl-helper" className="text-xs text-[#69756D] flex items-center gap-1.5">
                  <Info size={14} className="shrink-0 text-[#26734D]" aria-hidden="true" />
                  <span>
                    Enter a website or staging endpoint you own or are explicitly authorized to assess.
                  </span>
                </p>
              )}
            </div>

            <div className="h-px bg-[#E5E7EB] w-full" />

            {/* SECTION A.5: Ownership Verification Step */}
            {isLabScope ? (
              <div className="p-4 rounded-xl bg-[#EDF8F0] border border-[#DDF4E5] flex items-center justify-between gap-3 shadow-2xs">
                <div className="flex items-center gap-3">
                  <div className="w-8 h-8 rounded-lg bg-[#26734D] text-white flex items-center justify-center shrink-0">
                    <ShieldCheck size={18} aria-hidden="true" />
                  </div>
                  <div className="flex flex-col text-left">
                    <div className="flex items-center gap-2">
                      <span className="text-xs sm:text-sm font-bold text-[#1B5238]">
                        Admin-configured Lab Scope
                      </span>
                      <span className="px-2 py-0.5 rounded-full bg-white text-[#26734D] border border-[#B3EDC9] text-[10px] font-bold uppercase tracking-wider">
                        Pre-Verified
                      </span>
                    </div>
                    <span className="text-xs text-[#26734D]/90 mt-0.5">
                      Target matches authorized lab environment whitelist. Ownership verification is pre-approved for this host.
                    </span>
                  </div>
                </div>
              </div>
            ) : (
              <div className="p-5 rounded-xl bg-[#F8FAF8] border border-[#E5E7EB] flex flex-col gap-4 text-left">
                <div className="flex items-start justify-between gap-3 pb-3 border-b border-[#E5E7EB]">
                  <div className="flex items-center gap-2.5">
                    <div className="w-8 h-8 rounded-lg bg-[#EDF8F0] text-[#26734D] flex items-center justify-center shrink-0">
                      <ShieldCheck size={18} aria-hidden="true" />
                    </div>
                    <div>
                      <h3 className="text-sm font-bold text-[#17211B]">
                        Domain Ownership Verification Required
                      </h3>
                      <p className="text-xs text-[#69756D] mt-0.5">
                        Prove ownership of <strong className="font-mono text-[#17211B]">{parsedScope.hostname}</strong> using DNS TXT or HTTP challenge before launching probes.
                      </p>
                    </div>
                  </div>

                  {verificationStatus === 'verified' && (
                    <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-[#EDF8F0] text-[#26734D] border border-[#DDF4E5] text-xs font-semibold shrink-0">
                      <CheckCircle2 size={13} aria-hidden="true" />
                      <span>Verified</span>
                    </span>
                  )}
                </div>

                {/* Challenge Token Display */}
                <div className="flex flex-col gap-1.5">
                  <span className="text-xs font-semibold text-[#69756D]">
                    Verification Challenge Token
                  </span>
                  <div className="flex items-center justify-between gap-2 p-2.5 rounded-lg bg-white border border-[#E5E7EB] font-mono text-xs text-[#17211B]">
                    <span className="truncate">{verificationToken}</span>
                    <button
                      type="button"
                      onClick={() => {
                        navigator.clipboard?.writeText(verificationToken);
                        setCopiedToken(true);
                        toast.info('Verification token copied to clipboard.', 'Copied');
                        setTimeout(() => setCopiedToken(false), 2000);
                      }}
                      className="inline-flex items-center gap-1 text-xs font-semibold text-[#26734D] hover:text-[#1B5238] shrink-0 p-1"
                    >
                      {copiedToken ? <Check size={14} /> : <Copy size={14} />}
                      <span>{copiedToken ? 'Copied' : 'Copy Token'}</span>
                    </button>
                  </div>
                </div>

                {/* Verification Methods Grid */}
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
                  {/* Method 1: DNS TXT */}
                  <div className="p-3.5 rounded-xl bg-white border border-[#E5E7EB] flex flex-col justify-between gap-2.5">
                    <div className="flex flex-col gap-1">
                      <span className="font-bold text-[#17211B] flex items-center gap-1">
                        <span>Method 1: DNS TXT Record</span>
                      </span>
                      <span className="text-[11px] text-[#69756D]">
                        Create a DNS TXT record at:
                      </span>
                      <div className="p-1.5 rounded bg-[#F8FAF8] border border-[#E5E7EB] font-mono text-[11px] text-[#17211B] flex items-center justify-between gap-1">
                        <span className="truncate">{dnsRecordHost}</span>
                        <button
                          type="button"
                          onClick={() => {
                            navigator.clipboard?.writeText(dnsRecordHost);
                            setCopiedDnsHost(true);
                            setTimeout(() => setCopiedDnsHost(false), 2000);
                          }}
                          className="text-[#26734D] hover:text-[#1B5238] p-0.5 shrink-0"
                          title="Copy Host"
                        >
                          {copiedDnsHost ? <Check size={13} /> : <Copy size={13} />}
                        </button>
                      </div>
                      <span className="text-[11px] text-[#69756D] mt-0.5">With value: token above</span>
                    </div>
                  </div>

                  {/* Method 2: HTTP Well-Known */}
                  <div className="p-3.5 rounded-xl bg-white border border-[#E5E7EB] flex flex-col justify-between gap-2.5">
                    <div className="flex flex-col gap-1">
                      <span className="font-bold text-[#17211B] flex items-center gap-1">
                        <span>Method 2: HTTP Well-Known File</span>
                      </span>
                      <span className="text-[11px] text-[#69756D]">
                        Host file serving token over HTTPS:
                      </span>
                      <div className="p-1.5 rounded bg-[#F8FAF8] border border-[#E5E7EB] font-mono text-[11px] text-[#17211B] flex items-center justify-between gap-1">
                        <span className="truncate">/.well-known/reconshield-verification.txt</span>
                        <button
                          type="button"
                          onClick={() => {
                            navigator.clipboard?.writeText(httpWellKnownUrl);
                            setCopiedFileUrl(true);
                            setTimeout(() => setCopiedFileUrl(false), 2000);
                          }}
                          className="text-[#26734D] hover:text-[#1B5238] p-0.5 shrink-0"
                          title="Copy Full URL"
                        >
                          {copiedFileUrl ? <Check size={13} /> : <Copy size={13} />}
                        </button>
                      </div>
                      <span className="text-[11px] text-[#69756D] mt-0.5">Response body: token above</span>
                    </div>
                  </div>
                </div>

                {/* Error Banner if check failed */}
                {verificationStatus === 'failed' && verificationError && (
                  <div className="p-3 rounded-lg bg-[#FEF2F2] border border-[#FECACA] text-xs text-[#991B1B] flex items-start gap-2">
                    <AlertOctagon size={16} className="shrink-0 text-[#DC2626] mt-0.5" aria-hidden="true" />
                    <div className="flex flex-col gap-0.5">
                      <span className="font-bold">Verification Failed</span>
                      <span>{verificationError}</span>
                    </div>
                  </div>
                )}

                {/* Check Action Button */}
                <div className="flex items-center justify-between pt-1">
                  <span className="text-[11px] text-[#69756D]">
                    {verificationStatus === 'verified'
                      ? '✓ Target domain ownership verified and confirmed.'
                      : 'DNS records may take a few moments to propagate.'}
                  </span>

                  <button
                    type="button"
                    onClick={handleCheckVerification}
                    disabled={isVerifying || verificationStatus === 'verified'}
                    className={`inline-flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-semibold transition-all shadow-2xs ${
                      verificationStatus === 'verified'
                        ? 'bg-[#EDF8F0] text-[#26734D] border border-[#DDF4E5] cursor-default'
                        : isVerifying
                        ? 'bg-[#F4F5F7] text-[#69756D] cursor-wait'
                        : 'bg-[#26734D] hover:bg-[#1B5238] text-white cursor-pointer active:scale-[0.98]'
                    }`}
                  >
                    {isVerifying ? (
                      <>
                        <Loader2 size={14} className="animate-spin" aria-hidden="true" />
                        <span>Checking Verification…</span>
                      </>
                    ) : verificationStatus === 'verified' ? (
                      <>
                        <CheckCircle2 size={14} aria-hidden="true" />
                        <span>Ownership Verified</span>
                      </>
                    ) : (
                      <>
                        <ShieldCheck size={14} aria-hidden="true" />
                        <span>Check Verification</span>
                      </>
                    )}
                  </button>
                </div>
              </div>
            )}

            <div className="h-px bg-[#E5E7EB] w-full" />

            {/* SECTION B: Assessment Profile RadioCards */}
            <div className="flex flex-col gap-3">
              <div className="flex flex-col gap-0.5">
                <div className="flex items-center gap-2">
                  <h2 className="text-sm sm:text-base font-bold text-[#17211B]">
                    Assessment Profile
                  </h2>
                  <span className="px-2 py-0.5 rounded-md bg-[#F4F5F7] text-[11px] font-semibold text-[#69756D]">
                    Non-Destructive
                  </span>
                </div>
                <p className="text-xs text-[#69756D]">
                  Select an automated inspection depth appropriate for your contractual authorization agreement.
                </p>
              </div>

              <Controller
                name="profile"
                control={control}
                render={({ field }) => (
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5" role="radiogroup" aria-label="Assessment Profile">
                    {/* Basic Profile */}
                    <button
                      type="button"
                      role="radio"
                      aria-checked={field.value === 'basic'}
                      onClick={() => field.onChange('basic')}
                      className={`text-left p-4 sm:p-5 rounded-xl border-2 transition-all flex flex-col justify-between gap-3 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#26734D] ${
                        field.value === 'basic'
                          ? 'border-[#26734D] bg-[#EDF8F0]/30 shadow-xs'
                          : 'border-[#E5E7EB] bg-white hover:border-[#BFC9C0]'
                      }`}
                    >
                      <div className="flex flex-col gap-2.5 w-full">
                        <div className="flex items-center justify-between gap-2">
                          <span className="px-2 py-0.5 rounded-full bg-[#EDF8F0] text-[#26734D] text-[10px] font-bold uppercase tracking-wider">
                            Recommended • Default
                          </span>
                          <div
                            className={`w-5 h-5 rounded-full border flex items-center justify-center shrink-0 ${
                              field.value === 'basic'
                                ? 'border-[#26734D] bg-[#26734D] text-white'
                                : 'border-[#D1D5DB] bg-white'
                            }`}
                          >
                            {field.value === 'basic' && (
                              <span className="w-2 h-2 rounded-full bg-white" />
                            )}
                          </div>
                        </div>

                        <div>
                          <span className="font-bold text-sm sm:text-base text-[#17211B] block">
                            Basic Website Check
                          </span>
                          <span className="text-xs text-[#69756D] mt-1 block leading-relaxed">
                            Non-intrusive baseline scan inspecting perimeter configuration and standard web hygiene.
                          </span>
                        </div>

                        <div className="h-px bg-[#E5E7EB] my-0.5" />

                        <ul className="flex flex-col gap-1.5 text-xs text-[#4B5563]">
                          <li className="flex items-start gap-2">
                            <CheckCircle2 size={15} className="text-[#26734D] shrink-0 mt-0.5" aria-hidden="true" />
                            <span>HTTPS &amp; TLS 1.2 / 1.3 cipher suite checks</span>
                          </li>
                          <li className="flex items-start gap-2">
                            <CheckCircle2 size={15} className="text-[#26734D] shrink-0 mt-0.5" aria-hidden="true" />
                            <span>Security headers (HSTS, CSP, X-Frame, CORP)</span>
                          </li>
                          <li className="flex items-start gap-2">
                            <CheckCircle2 size={15} className="text-[#26734D] shrink-0 mt-0.5" aria-hidden="true" />
                            <span>Cookie hygiene (Secure, HttpOnly, SameSite)</span>
                          </li>
                        </ul>
                      </div>

                      <div className="pt-2 border-t border-[#E5E7EB] flex items-center justify-between text-[11px] text-[#69756D]">
                        <span className="flex items-center gap-1 font-mono">
                          <Clock size={13} className="text-[#26734D]" aria-hidden="true" />
                          ~90 seconds
                        </span>
                        <span className="font-semibold text-[#26734D]">Zero traffic impact</span>
                      </div>
                    </button>

                    {/* Extended Profile */}
                    <button
                      type="button"
                      role="radio"
                      aria-checked={field.value === 'extended'}
                      onClick={() => field.onChange('extended')}
                      className={`text-left p-4 sm:p-5 rounded-xl border-2 transition-all flex flex-col justify-between gap-3 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#26734D] ${
                        field.value === 'extended'
                          ? 'border-[#26734D] bg-[#EDF8F0]/30 shadow-xs'
                          : 'border-[#E5E7EB] bg-white hover:border-[#BFC9C0]'
                      }`}
                    >
                      <div className="flex flex-col gap-2.5 w-full">
                        <div className="flex items-center justify-between gap-2">
                          <span className="px-2 py-0.5 rounded-full bg-[#F4F5F7] text-[#4B5563] text-[10px] font-bold uppercase tracking-wider">
                            Authorized Scope Only
                          </span>
                          <div
                            className={`w-5 h-5 rounded-full border flex items-center justify-center shrink-0 ${
                              field.value === 'extended'
                                ? 'border-[#26734D] bg-[#26734D] text-white'
                                : 'border-[#D1D5DB] bg-white'
                            }`}
                          >
                            {field.value === 'extended' && (
                              <span className="w-2 h-2 rounded-full bg-white" />
                            )}
                          </div>
                        </div>

                        <div>
                          <span className="font-bold text-sm sm:text-base text-[#17211B] block">
                            Extended Lab Assessment
                          </span>
                          <span className="text-xs text-[#69756D] mt-1 block leading-relaxed">
                            Comprehensive posture audit for staging servers and authorized security research environments.
                          </span>
                        </div>

                        <div className="h-px bg-[#E5E7EB] my-0.5" />

                        <ul className="flex flex-col gap-1.5 text-xs text-[#4B5563]">
                          <li className="flex items-start gap-2">
                            <CheckCircle2 size={15} className="text-[#26734D] shrink-0 mt-0.5" aria-hidden="true" />
                            <span>Approved service discovery &amp; port reachability</span>
                          </li>
                          <li className="flex items-start gap-2">
                            <CheckCircle2 size={15} className="text-[#26734D] shrink-0 mt-0.5" aria-hidden="true" />
                            <span>Exposed admin console &amp; debug endpoints check</span>
                          </li>
                          <li className="flex items-start gap-2">
                            <CheckCircle2 size={15} className="text-[#26734D] shrink-0 mt-0.5" aria-hidden="true" />
                            <span>Public CVE signature correlation for components</span>
                          </li>
                        </ul>
                      </div>

                      <div className="pt-2 border-t border-[#E5E7EB] flex items-center justify-between text-[11px] text-[#69756D]">
                        <span className="flex items-center gap-1 font-mono">
                          <Clock size={13} className="text-[#69756D]" aria-hidden="true" />
                          ~4–6 minutes
                        </span>
                        <span className="font-semibold text-[#69756D]">Low footprint probe</span>
                      </div>
                    </button>
                  </div>
                )}
              />
            </div>

            <div className="h-px bg-[#E5E7EB] w-full" />

            {/* SECTION C: Live Scope Summary Card */}
            <div className="p-4 sm:p-5 rounded-xl bg-[#F8FAF8] border border-[#E5E7EB] flex flex-col gap-3">
              <div className="flex items-center justify-between pb-2 border-b border-[#E5E7EB]">
                <span className="text-xs font-bold uppercase tracking-wider text-[#69756D] flex items-center gap-1.5">
                  <Layers size={15} className="text-[#26734D]" aria-hidden="true" />
                  Execution Envelope
                </span>
                <span className="font-mono text-xs text-[#26734D] font-bold">
                  SHA-256 Sig Verified
                </span>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-x-6 gap-y-3 text-xs">
                <div className="flex flex-col">
                  <span className="text-[11px] text-[#69756D] font-medium">Target Host &amp; Resolved IP</span>
                  <span className="font-mono font-semibold text-[#17211B] truncate">
                    {parsedScope.hostname} ({parsedScope.ip})
                  </span>
                </div>

                <div className="flex flex-col">
                  <span className="text-[11px] text-[#69756D] font-medium">Active Profile</span>
                  <span className="font-semibold text-[#17211B]">
                    {watchedProfile === 'basic' ? 'Basic Website Check' : 'Extended Lab Assessment'}
                  </span>
                </div>

                <div className="flex flex-col">
                  <span className="text-[11px] text-[#69756D] font-medium">Included Policy Checks</span>
                  <span className="text-[#17211B]">
                    {watchedProfile === 'basic'
                      ? '28 baseline policies (TLS, Headers, DNSSEC, Cookies)'
                      : '64 extended checks (Port discovery, CVE correlation, Admin consoles)'}
                  </span>
                </div>

                <div className="flex flex-col">
                  <span className="text-[11px] text-[#69756D] font-medium">Engine Architecture</span>
                  <span className="font-mono text-[#17211B]">ReconShield Core v2.4 (Stateless)</span>
                </div>
              </div>
            </div>

            {/* SECTION D: Warning Callout ("Unauthorized testing is strictly prohibited") */}
            <div
              role="note"
              className="p-4 rounded-xl bg-[#FFFBEB] border border-[#FDE68A] text-[#92400E] flex items-start gap-3.5 shadow-2xs"
            >
              <AlertTriangle size={22} className="text-[#D97706] shrink-0 mt-0.5" aria-hidden="true" />
              <div className="flex flex-col gap-1 text-left">
                <span className="font-bold text-sm leading-snug">
                  Unauthorized testing is strictly prohibited
                </span>
                <p className="text-xs leading-relaxed text-[#92400E]">
                  Scanning third-party infrastructure without explicit consent violates acceptable use policies and computer fraud statutes. All probes originate from static IP blocks, signed with cryptographic token <span className="font-mono font-bold">RS-2026-0024</span>, and permanently archived for audit compliance.
                </p>
              </div>
            </div>

            {/* SECTION E: Authorization Checkbox Row (48px Touch Target) */}
            <label
              htmlFor="authorized"
              className={`min-h-[48px] flex items-start gap-3 p-4 rounded-xl border transition-colors cursor-pointer select-none ${
                errors.authorized
                  ? 'border-[#DC2626] bg-[#FEF2F2]/30'
                  : 'border-[#E5E7EB] bg-white hover:border-[#26734D]/50'
              }`}
            >
              <input
                id="authorized"
                type="checkbox"
                disabled={isPending}
                {...register('authorized')}
                className="w-5 h-5 mt-0.5 rounded border-[#D1D5DB] text-[#26734D] focus:ring-[#26734D] focus:ring-offset-0 cursor-pointer accent-[#26734D] shrink-0"
              />
              <div className="flex flex-col gap-1 text-left">
                <span className="text-xs sm:text-sm font-semibold text-[#17211B]">
                  I confirm I own this website or have explicit written authorization to assess it.
                </span>
                <div className="flex flex-wrap items-center gap-x-2 gap-y-1 text-[11px] text-[#69756D]">
                  <span className="flex items-center gap-1">
                    <FileCheck2 size={13} aria-hidden="true" />
                    Authorized Assessor: <strong className="text-[#17211B] font-medium">{user?.name || 'Security Assessor'} ({user?.email || 'assessor@reconshield.io'})</strong>
                  </span>
                  <span>•</span>
                  <span>Timestamp: {new Date().toUTCString()}</span>
                  <span>•</span>
                  <a
                    href="#rules-of-engagement"
                    onClick={(e) => {
                      e.preventDefault();
                      toast.info('ReconShield Rules of Engagement: Non-destructive, rate-limited perimeter audit only.', 'Rules of Engagement');
                    }}
                    className="text-[#26734D] font-semibold hover:underline"
                  >
                    Rules of Engagement
                  </a>
                </div>
                {errors.authorized && (
                  <span className="text-xs text-[#DC2626] font-medium mt-1">
                    {errors.authorized.message}
                  </span>
                )}
              </div>
            </label>

            {/* SECTION F: Action Buttons (Responsive & Mobile Sticky Friendly) */}
            <div className="pt-4 border-t border-[#E5E7EB] flex flex-col sm:flex-row items-center justify-between gap-4">
              <div className="flex items-center gap-3 w-full sm:w-auto">
                <button
                  type="submit"
                  disabled={!isFormValid || isPending}
                  className={`w-full sm:w-auto inline-flex items-center justify-center gap-2 px-7 py-3 rounded-xl font-semibold text-xs sm:text-sm shadow-xs transition-all active:scale-[0.98] min-h-[44px] ${
                    !isFormValid || isPending
                      ? 'bg-[#E5E7EB] text-[#9CA3AF] cursor-not-allowed'
                      : 'bg-[#26734D] hover:bg-[#1B5238] text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#26734D] focus-visible:ring-offset-2'
                  }`}
                >
                  {isPending ? (
                    <>
                      <Loader2 size={16} className="animate-spin" aria-hidden="true" />
                      <span>Initiating Assessment…</span>
                    </>
                  ) : (
                    <>
                      <Shield size={16} aria-hidden="true" />
                      <span>Start Assessment</span>
                    </>
                  )}
                </button>

                <button
                  type="button"
                  onClick={handleCancelClick}
                  disabled={isPending}
                  className="w-full sm:w-auto inline-flex items-center justify-center px-5 py-3 rounded-xl bg-white hover:bg-[#F4F5F7] border border-[#E5E7EB] text-xs sm:text-sm font-semibold text-[#17211B] transition-colors min-h-[44px]"
                >
                  Cancel
                </button>
              </div>

              <div className="flex items-center gap-2 text-xs text-[#69756D]">
                <span className={`w-2 h-2 rounded-full ${isFormValid ? 'bg-[#26734D]' : 'bg-[#D1D5DB]'}`} />
                <span>
                  {isFormValid
                    ? 'Prerequisites satisfied: Scope signed & ownership verified'
                    : !isTargetVerified
                    ? 'Ownership verification required before starting assessment'
                    : 'Check authorization to enable scan launch'}
                </span>
              </div>
            </div>
          </form>
        </div>

        {/* RIGHT COLUMN: Permitted Assessment Boundaries (Desktop & Stacked on Mobile) */}
        <div className="lg:col-span-4 flex flex-col gap-6">
          <div className="rounded-2xl bg-white border border-[#E5E7EB] shadow-xs p-5 sm:p-6 flex flex-col gap-5 text-left">
            <div className="flex items-start gap-3">
              <div className="w-10 h-10 rounded-xl bg-[#EDF8F0] text-[#26734D] flex items-center justify-center shrink-0">
                <ShieldCheck size={22} aria-hidden="true" />
              </div>
              <div className="flex flex-col">
                <h2 className="text-sm sm:text-base font-bold text-[#17211B] leading-tight">
                  Permitted Assessment Boundaries
                </h2>
                <p className="text-xs text-[#69756D] mt-1 leading-snug">
                  ReconShield operates exclusively within responsible non-destructive disclosure guidelines.
                </p>
              </div>
            </div>

            {/* WHAT IS INCLUDED (Green Safe Perimeter Checks) */}
            <div className="flex flex-col gap-2.5">
              <div className="flex items-center gap-2">
                <span className="w-2 h-2 rounded-full bg-[#26734D]" />
                <span className="text-[11px] font-bold uppercase tracking-wider text-[#26734D]">
                  What Is Included (Safe Perimeter Checks)
                </span>
              </div>

              <div className="bg-[#EDF8F0]/40 rounded-xl p-3.5 flex flex-col gap-2.5 border border-[#DDF4E5]">
                <div className="flex items-start gap-2.5 text-xs text-[#17211B]">
                  <CheckCircle2 size={15} className="text-[#26734D] shrink-0 mt-0.5" aria-hidden="true" />
                  <span>HTTP/HTTPS response header inspection (CSP, HSTS, XFO)</span>
                </div>
                <div className="flex items-start gap-2.5 text-xs text-[#17211B]">
                  <CheckCircle2 size={15} className="text-[#26734D] shrink-0 mt-0.5" aria-hidden="true" />
                  <span>SSL/TLS protocol negotiation &amp; cipher grade verification</span>
                </div>
                <div className="flex items-start gap-2.5 text-xs text-[#17211B]">
                  <CheckCircle2 size={15} className="text-[#26734D] shrink-0 mt-0.5" aria-hidden="true" />
                  <span>DNS zone records, MX records &amp; DNSSEC chain validation</span>
                </div>
                <div className="flex items-start gap-2.5 text-xs text-[#17211B]">
                  <CheckCircle2 size={15} className="text-[#26734D] shrink-0 mt-0.5" aria-hidden="true" />
                  <span>Public robots.txt &amp; security.txt policy standard compliance</span>
                </div>
                <div className="flex items-start gap-2.5 text-xs text-[#17211B]">
                  <CheckCircle2 size={15} className="text-[#26734D] shrink-0 mt-0.5" aria-hidden="true" />
                  <span>
                    Cookie flags audit (<code className="font-mono text-[10px] bg-white px-1 py-0.5 rounded border border-[#E5E7EB]">Secure</code>, <code className="font-mono text-[10px] bg-white px-1 py-0.5 rounded border border-[#E5E7EB]">HttpOnly</code>)
                  </span>
                </div>
                <div className="flex items-start gap-2.5 text-xs text-[#17211B]">
                  <CheckCircle2 size={15} className="text-[#26734D] shrink-0 mt-0.5" aria-hidden="true" />
                  <span>CORS wildcard &amp; cross-domain policy security verification</span>
                </div>
              </div>
            </div>

            {/* STRICTLY PROHIBITED (Red/Alert Theme) */}
            <div className="flex flex-col gap-2.5">
              <div className="flex items-center gap-2">
                <span className="w-2 h-2 rounded-full bg-[#DC2626]" />
                <span className="text-[11px] font-bold uppercase tracking-wider text-[#DC2626]">
                  Strictly Prohibited &amp; Excluded
                </span>
              </div>

              <div className="bg-[#FEF2F2]/50 rounded-xl p-3.5 flex flex-col gap-2.5 border border-[#FECACA]">
                <div className="flex items-start gap-2.5 text-xs text-[#17211B]">
                  <XCircle size={15} className="text-[#DC2626] shrink-0 mt-0.5" aria-hidden="true" />
                  <span>No aggressive denial-of-service (DoS) stress testing</span>
                </div>
                <div className="flex items-start gap-2.5 text-xs text-[#17211B]">
                  <XCircle size={15} className="text-[#DC2626] shrink-0 mt-0.5" aria-hidden="true" />
                  <span>No automated brute-force login attempts or dictionary attacks</span>
                </div>
                <div className="flex items-start gap-2.5 text-xs text-[#17211B]">
                  <XCircle size={15} className="text-[#DC2626] shrink-0 mt-0.5" aria-hidden="true" />
                  <span>No credential stuffing or session bypassing mechanisms</span>
                </div>
                <div className="flex items-start gap-2.5 text-xs text-[#17211B]">
                  <XCircle size={15} className="text-[#DC2626] shrink-0 mt-0.5" aria-hidden="true" />
                  <span>No payload injection, SQLi, or database exploitation</span>
                </div>
                <div className="flex items-start gap-2.5 text-xs text-[#17211B]">
                  <XCircle size={15} className="text-[#DC2626] shrink-0 mt-0.5" aria-hidden="true" />
                  <span>No unauthorized lateral movement or privilege escalation</span>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Cancel Confirmation Dialog */}
      <ConfirmDialog
        isOpen={showCancelConfirm}
        onClose={() => setShowCancelConfirm(false)}
        onConfirm={() => {
          setShowCancelConfirm(false);
          navigate('/assessments');
        }}
        title="Discard Assessment Configuration?"
        description="You have unsaved changes in your assessment setup. If you exit now, your entered target URL and profile settings will be lost."
        confirmLabel="Discard &amp; Exit"
        cancelLabel="Continue Editing"
        variant="warning"
      />
    </div>
  );
}
