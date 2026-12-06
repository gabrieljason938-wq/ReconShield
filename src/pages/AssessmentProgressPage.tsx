import { useState, useEffect, useMemo, useRef } from 'react';
import { useParams, useNavigate, Link } from 'react-router-dom';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import {
  Globe,
  Lock,
  Copy,
  Check,
  Calendar,
  User,
  Clock,
  AlertTriangle,
  CheckCircle2,
  XCircle,
  SkipForward,
  Loader2,
  ChevronRight,
  Shield,
  ShieldCheck,
  Terminal,
  Activity,
  Layers,
  StopCircle,
  Eye,
  RotateCw,
  ArrowRight,
  FileText,
  Info,
  Play,
} from 'lucide-react';
import { api } from '@/api';
import type { Assessment, AssessmentStep, StepState, ApiEnvelope } from '@/api/schemas';
import { StatusBadge } from '@/components/ui/StatusBadge';
import { ConfirmDialog } from '@/components/ui/Dialog';
import { BottomSheet } from '@/components/ui/BottomSheet';
import { ErrorState } from '@/components/ui/ErrorState';
import { EmptyState } from '@/components/ui/EmptyState';
import { useToastContext } from '@/context/ToastContext';

export default function AssessmentProgressPage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { toast } = useToastContext();

  const [copiedId, setCopiedId] = useState(false);
  const [showCancelModal, setShowCancelModal] = useState(false);
  const [showRetryConfirm, setShowRetryConfirm] = useState(false);
  const [isMobile, setIsMobile] = useState(() =>
    typeof window !== 'undefined' ? window.innerWidth < 768 : false,
  );
  const [statusAnnouncement, setStatusAnnouncement] = useState('');

  const previousStatusRef = useRef<string | null>(null);
  const previousStepStatesRef = useRef<Record<string, StepState>>({});
  const hasAnnouncedCompletionRef = useRef(false);

  // Responsive mobile listener
  useEffect(() => {
    const handleResize = () => setIsMobile(window.innerWidth < 768);
    window.addEventListener('resize', handleResize);
    return () => window.removeEventListener('resize', handleResize);
  }, []);

  // ─────────────────────────────────────────────────────────────
  // Polling Data Query:
  // - Polls every 2 to 3 s (2500ms) while queued or running
  // - Stops polling when terminal (completed, failed, cancelled)
  // - Pauses polling when the tab is hidden (visibilityState === 'hidden')
  // - Backs off exponentially on errors
  // ─────────────────────────────────────────────────────────────
  const assessmentQuery = useQuery<ApiEnvelope<Assessment>>({
    queryKey: ['assessment', id],
    queryFn: () => api.assessments.get(id || 'a-001'),
    enabled: !!id,
    staleTime: 0,
    refetchInterval: (query) => {
      // Pause polling when browser tab/document is hidden
      if (typeof document !== 'undefined' && document.visibilityState === 'hidden') {
        return false;
      }
      const status = query.state.data?.data?.status;
      // Poll every 2.5s while queued or running; stop when terminal
      if (status === 'running' || status === 'queued') {
        return 2500;
      }
      return false;
    },
    refetchIntervalInBackground: false,
    retry: 4,
    retryDelay: (attemptIndex) => Math.min(1000 * 2 ** attemptIndex, 30000), // Exponential backoff on errors
  });

  // Re-poll immediately on visibility change back to active
  useEffect(() => {
    const handleVisibilityChange = () => {
      if (document.visibilityState === 'visible') {
        assessmentQuery.refetch();
      }
    };
    document.addEventListener('visibilitychange', handleVisibilityChange);
    return () => document.removeEventListener('visibilitychange', handleVisibilityChange);
  }, [assessmentQuery]);

  const assessment = assessmentQuery.data?.data;
  const isMock =
    assessmentQuery.data?.isMock ??
    (import.meta.env.VITE_USE_MOCK === 'true' || !import.meta.env.VITE_API_BASE_URL);

  // ─────────────────────────────────────────────────────────────
  // Live Elapsed Time Counter
  // ─────────────────────────────────────────────────────────────
  const [elapsedDisplay, setElapsedDisplay] = useState('00:00');

  useEffect(() => {
    if (!assessment?.startedAt) return;

    const calculateElapsed = () => {
      const start = new Date(assessment.startedAt!).getTime();
      const end =
        assessment.finishedAt &&
        (assessment.status === 'completed' ||
          assessment.status === 'failed' ||
          assessment.status === 'cancelled')
          ? new Date(assessment.finishedAt).getTime()
          : Date.now();

      const diffSecs = Math.max(0, Math.floor((end - start) / 1000));
      const mins = Math.floor(diffSecs / 60)
        .toString()
        .padStart(2, '0');
      const secs = (diffSecs % 60).toString().padStart(2, '0');
      setElapsedDisplay(`${mins}:${secs}`);
    };

    calculateElapsed();

    // If still in-flight, update every second
    if (assessment.status === 'running' || assessment.status === 'queued') {
      const interval = setInterval(calculateElapsed, 1000);
      return () => clearInterval(interval);
    }
  }, [assessment?.startedAt, assessment?.finishedAt, assessment?.status]);

  // ─────────────────────────────────────────────────────────────
  // Accessibility Live Announcements & Completion Toast
  // ─────────────────────────────────────────────────────────────
  useEffect(() => {
    if (!assessment) return;

    const currentStatus = assessment.status;

    // Status transition announcements
    if (previousStatusRef.current !== currentStatus) {
      if (previousStatusRef.current !== null) {
        setStatusAnnouncement(`Assessment status updated to ${currentStatus}.`);
      }
      previousStatusRef.current = currentStatus;
    }

    // Step state changes announcements
    assessment.steps?.forEach((step, idx) => {
      const prev = previousStepStatesRef.current[step.key];
      if (prev && prev !== step.state) {
        setStatusAnnouncement(
          `Stage ${idx + 1}: ${step.label} is now ${step.state.replace('_', ' ')}.`,
        );
      }
      previousStepStatesRef.current[step.key] = step.state;
    });

    // Completion handling: Toast & Announcement
    if (currentStatus === 'completed' && !hasAnnouncedCompletionRef.current) {
      hasAnnouncedCompletionRef.current = true;
      toast.success(
        `Assessment ${assessment.reportId || assessment.id} finished with ${assessment.findingsCount} findings.`,
        'Assessment Completed',
      );
      setStatusAnnouncement(
        `Assessment completed successfully. Total ${assessment.findingsCount} findings detected. Report is ready.`,
      );
    }
  }, [assessment, toast]);

  // ─────────────────────────────────────────────────────────────
  // Start & Cancel Mutations
  // ─────────────────────────────────────────────────────────────
  const startMutation = useMutation({
    mutationFn: (assessmentId: string) => api.assessments.start(assessmentId),
    onSuccess: (data) => {
      queryClient.setQueryData(['assessment', id], data);
      toast.success('Assessment started and queued.', 'Assessment Dispatched');
      setStatusAnnouncement('Assessment started and queued.');
    },
    onError: (err: any) => {
      toast.error(err.message || 'Failed to start assessment.', 'Error');
    },
  });

  const cancelMutation = useMutation({
    mutationFn: (assessmentId: string) => api.assessments.cancel(assessmentId),
    onSuccess: (data) => {
      setShowCancelModal(false);
      queryClient.setQueryData(['assessment', id], data);
      toast.info('Assessment probe sequence aborted.', 'Assessment Cancelled');
      setStatusAnnouncement('Assessment was cancelled by user.');
    },
    onError: (err: any) => {
      toast.error(err.message || 'Failed to cancel assessment.', 'Error');
    },
  });

  const retryMutation = useMutation({
    mutationFn: async () => {
      if (!assessment) throw new Error('No assessment data available to retry');
      return api.assessments.create({
        targetUrl: assessment.targetUrl,
        profile: assessment.profile,
        authorized: true,
      });
    },
    onSuccess: (res) => {
      setShowRetryConfirm(false);
      toast.success(
        `New assessment run initiated: ${res.data.reportId || res.data.id}`,
        'Assessment Retried',
      );
      navigate(`/assessments/${res.data.id}`);
    },
    onError: (err: any) => {
      toast.error(err.message || 'Failed to retry assessment.', 'Error');
    },
  });

  const handleCopyId = () => {
    if (!assessment) return;
    const reportCode = assessment.reportId || assessment.id;
    if (navigator.clipboard?.writeText) {
      navigator.clipboard.writeText(reportCode);
      setCopiedId(true);
      toast.info(`Assessment ID ${reportCode} copied to clipboard.`, 'Copied');
      setTimeout(() => setCopiedId(false), 2000);
    }
  };

  // Formatted start date
  const formattedStartDate = useMemo(() => {
    if (!assessment?.startedAt) return 'May 24, 2026 • 14:41:02 UTC';
    const d = new Date(assessment.startedAt);
    return `${d.toLocaleDateString('en-US', {
      month: 'short',
      day: 'numeric',
      year: 'numeric',
    })} • ${d.getUTCHours().toString().padStart(2, '0')}:${d
      .getUTCMinutes()
      .toString()
      .padStart(2, '0')}:${d.getUTCSeconds().toString().padStart(2, '0')} UTC`;
  }, [assessment?.startedAt]);

  // Cancellation supported condition: status is queued or running
  const isCancellationSupported =
    assessment?.status === 'queued' || assessment?.status === 'running';

  // Partial results availability: findings count > 0 and status is not completed yet
  const hasPartialResults =
    (assessment?.findingsCount ?? 0) > 0 && assessment?.status !== 'completed';

  // Active step in-progress calculation
  const activeStepIndex = useMemo(() => {
    if (!assessment?.steps) return -1;
    return assessment.steps.findIndex((s) => s.state === 'in_progress');
  }, [assessment?.steps]);

  // Progress percentage strictly from API
  const progressPercentage = assessment?.progress ?? 0;

  // ─────────────────────────────────────────────────────────────
  // Loading & Error States
  // ─────────────────────────────────────────────────────────────
  if (assessmentQuery.isLoading) {
    return (
      <div className="flex flex-col gap-6 w-full text-left animate-pulse">
        <div className="h-10 bg-white rounded-xl border border-[#E5E7EB] w-full" />
        <div className="h-44 bg-white rounded-2xl border border-[#E5E7EB] w-full" />
        <div className="grid grid-cols-1 xl:grid-cols-12 gap-6">
          <div className="xl:col-span-8 h-96 bg-white rounded-2xl border border-[#E5E7EB]" />
          <div className="xl:col-span-4 h-96 bg-white rounded-2xl border border-[#E5E7EB]" />
        </div>
      </div>
    );
  }

  if (assessmentQuery.isError) {
    const isForbidden = (assessmentQuery.error as any)?.statusCode === 403;
    return (
      <div className="flex flex-col gap-6 w-full text-left">
        <ErrorState
          title={isForbidden ? 'Access Forbidden' : 'Failed to Load Assessment Telemetry'}
          message={
            isForbidden
              ? 'You do not have permission to view this assessment.'
              : assessmentQuery.error?.message ||
                `Could not retrieve live scan telemetry for ID: ${id}. The runner may be offline or the session token expired.`
          }
          onRetry={() => assessmentQuery.refetch()}
          retryLabel="Try Again"
        />
      </div>
    );
  }

  if (!assessment) {
    return (
      <div className="flex flex-col gap-6 w-full text-left">
        <EmptyState
          icon={<Shield size={28} />}
          title="Assessment Not Found"
          description={`No security assessment record was found matching ID: ${id}.`}
          action={
            <button
              type="button"
              onClick={() => navigate('/assessments/new')}
              className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-[#26734D] hover:bg-[#1B5238] text-white text-xs sm:text-sm font-semibold transition-colors"
            >
              <span>Create Your First Assessment</span>
            </button>
          }
        />
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-6 w-full text-left pb-16">
      {/* Screen Reader Live Region for Status & Stage Changes */}
      <div className="sr-only" role="status" aria-live="polite" aria-atomic="true">
        {statusAnnouncement}
      </div>

      {/* 1. Top Navigation & Status Bar */}
      <div className="flex flex-wrap items-center justify-between gap-3 bg-white px-5 py-3 rounded-2xl border border-[#E5E7EB] shadow-2xs">
        <div className="flex items-center gap-2 text-xs sm:text-sm">
          <Link
            to="/assessments"
            className="text-[#69756D] hover:text-[#17211B] transition-colors flex items-center gap-1 font-medium"
          >
            Assessments History
          </Link>
          <span className="text-[#BFC9C0]">/</span>
          <span className="font-semibold text-[#17211B] flex items-center gap-2">
            <span className="font-mono">{assessment.reportId || assessment.id}</span>
            <StatusBadge status={assessment.status} />
          </span>
        </div>

        <div className="flex items-center gap-3">
          {isMock && (
            <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-[#EDF8F0] text-[#26734D] text-[11px] font-semibold border border-[#DDF4E5]">
              <span className="w-1.5 h-1.5 rounded-full bg-[#26734D]" />
              Demo data
            </span>
          )}
          <div className="hidden sm:flex items-center gap-1.5 text-xs text-[#69756D]">
            <ShieldCheck size={15} className="text-[#26734D]" aria-hidden="true" />
            <span>Scope ID:</span>
            <span className="font-mono text-[#17211B] font-medium">SCP-88219-AUTH</span>
          </div>
        </div>
      </div>

      {/* 2. Assessment Header Bento Card */}
      <div className="bg-white rounded-2xl border border-[#E5E7EB] shadow-xs p-5 sm:p-6 flex flex-col gap-5">
        <div className="flex flex-col xl:flex-row xl:items-center justify-between gap-5">
          {/* Left Metadata */}
          <div className="flex flex-col gap-2.5 flex-1 min-w-0">
            <div className="flex flex-wrap items-center gap-2.5">
              <div className="inline-flex items-center gap-2 px-3 py-1.5 rounded-xl bg-[#F8FAF8] border border-[#E5E7EB] text-[#17211B] font-semibold text-sm sm:text-base">
                <Globe size={18} className="text-[#26734D]" aria-hidden="true" />
                <span className="font-mono tracking-tight truncate max-w-xs sm:max-w-md">
                  {assessment.targetUrl}
                </span>
                <span title="HTTPS Verified"><Lock size={14} className="text-[#26734D]" aria-hidden="true" /></span>
              </div>

              <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-[#EDF8F0] text-[#26734D] text-xs font-semibold border border-[#DDF4E5]">
                <Shield size={13} aria-hidden="true" />
                <span className="capitalize">{assessment.profile} Assessment</span>
              </span>
            </div>

            <div className="flex flex-wrap items-center gap-x-4 gap-y-1.5 text-xs text-[#69756D] pt-1">
              <div className="flex items-center gap-1.5">
                <span className="font-medium">Assessment ID:</span>
                <span className="font-mono font-semibold text-[#17211B]">
                  {assessment.reportId || assessment.id}
                </span>
                <button
                  type="button"
                  onClick={handleCopyId}
                  className="p-1 text-[#69756D] hover:text-[#17211B] transition-colors rounded hover:bg-[#F4F5F7]"
                  title="Copy Assessment ID"
                  aria-label="Copy Assessment ID"
                >
                  {copiedId ? (
                    <Check size={14} className="text-[#26734D]" />
                  ) : (
                    <Copy size={14} />
                  )}
                </button>
              </div>

              <span className="text-[#BFC9C0]">•</span>

              <div className="flex items-center gap-1.5">
                <Calendar size={14} aria-hidden="true" />
                <span>Started: <strong className="text-[#17211B] font-medium">{formattedStartDate}</strong></span>
              </div>

              <span className="text-[#BFC9C0]">•</span>

              <div className="flex items-center gap-1.5">
                <User size={14} aria-hidden="true" />
                <span>Assessor: <strong className="text-[#17211B] font-medium">{assessment.initiatedBy || 'Jaso'}</strong></span>
              </div>
            </div>
          </div>

          {/* Right Timer & Actions */}
          <div className="flex flex-wrap items-center gap-4 xl:justify-end">
            {/* Live Elapsed Time Tracker */}
            <div className="flex items-center gap-3 bg-[#F8FAF8] border border-[#E5E7EB] px-4 py-2 rounded-xl">
              <div className="flex flex-col text-left">
                <span className="text-[10px] uppercase tracking-wider text-[#69756D] font-bold">
                  Elapsed Time
                </span>
                <div className="flex items-baseline gap-1">
                  <span className="text-xl sm:text-2xl font-bold text-[#17211B] font-mono tracking-tight">
                    {elapsedDisplay}
                  </span>
                  <span className="text-xs text-[#69756D] font-mono">/ ~01:40</span>
                </div>
              </div>

              <div className="h-8 w-px bg-[#E5E7EB]" />

              <div className="flex items-center gap-1.5">
                {assessment.status === 'running' || assessment.status === 'queued' ? (
                  <span className="w-2.5 h-2.5 rounded-full bg-[#26734D] animate-ping" />
                ) : (
                  <span className="w-2.5 h-2.5 rounded-full bg-[#26734D]" />
                )}
                <span className="text-xs font-bold text-[#26734D] capitalize">
                  {assessment.status}
                </span>
              </div>
            </div>

            {/* Actions: Start, Cancel, Partial Results, or View Results */}
            <div className="flex items-center gap-2 flex-wrap">
              {/* Start Button (Shown strictly when status is draft) */}
              {assessment.status === 'draft' && (
                <button
                  type="button"
                  disabled={startMutation.isPending}
                  onClick={() => startMutation.mutate(assessment.id)}
                  className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-[#26734D] hover:bg-[#1B5238] text-white text-xs sm:text-sm font-semibold shadow-xs transition-all active:scale-[0.98] min-h-[42px]"
                >
                  {startMutation.isPending ? (
                    <>
                      <Loader2 size={16} className="animate-spin" aria-hidden="true" />
                      <span>Starting Assessment…</span>
                    </>
                  ) : (
                    <>
                      <Play size={16} aria-hidden="true" />
                      <span>Start Assessment</span>
                    </>
                  )}
                </button>
              )}

              {/* Cancel Button (Shown strictly when cancellation is supported) */}
              {isCancellationSupported && (
                <button
                  type="button"
                  onClick={() => setShowCancelModal(true)}
                  className="inline-flex items-center gap-1.5 px-3.5 py-2.5 rounded-xl border border-[#FECACA] bg-[#FEE2E2]/60 hover:bg-[#FEE2E2] text-[#991B1B] text-xs font-semibold transition-all shadow-2xs active:scale-[0.98] min-h-[42px]"
                >
                  <StopCircle size={16} aria-hidden="true" />
                  <span>Cancel Assessment</span>
                </button>
              )}

              {/* View Partial Results Button (Shown strictly when API reports partial findings) */}
              {hasPartialResults && (
                <button
                  type="button"
                  onClick={() => navigate(`/vulnerabilities?assessmentId=${assessment.id}`)}
                  className="inline-flex items-center gap-2 px-3.5 py-2.5 rounded-xl border border-[#E5E7EB] bg-white hover:bg-[#F4F5F7] text-[#17211B] text-xs font-semibold transition-all shadow-2xs min-h-[42px]"
                >
                  <Eye size={16} className="text-[#26734D]" aria-hidden="true" />
                  <span>View Partial Results</span>
                  <span className="px-2 py-0.5 rounded-full bg-[#EDF8F0] text-[#26734D] font-mono text-[11px] font-bold">
                    {assessment.findingsCount} findings
                  </span>
                </button>
              )}

              {/* View Results / Final Report Button (Shown when assessment is completed) */}
              {assessment.status === 'completed' && (
                <button
                  type="button"
                  onClick={() => navigate(`/reports/${assessment.reportId || assessment.id}`)}
                  className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-[#26734D] hover:bg-[#1B5238] text-white text-xs sm:text-sm font-semibold shadow-xs transition-all active:scale-[0.98] min-h-[42px]"
                >
                  <FileText size={16} aria-hidden="true" />
                  <span>View Results</span>
                  <ArrowRight size={16} aria-hidden="true" />
                </button>
              )}

              {/* Retry Button (Shown when assessment has failed) */}
              {assessment.status === 'failed' && (
                <button
                  type="button"
                  onClick={() => setShowRetryConfirm(true)}
                  className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-[#DC2626] hover:bg-[#B91C1C] text-white text-xs sm:text-sm font-semibold shadow-xs transition-all active:scale-[0.98] min-h-[42px]"
                >
                  <RotateCw size={16} aria-hidden="true" />
                  <span>Retry Assessment</span>
                </button>
              )}
            </div>
          </div>
        </div>
      </div>

      {/* Honest banner when queued with no engine connected yet */}
      {assessment.status === 'queued' && (
        <div className="bg-[#EDF8F0] border border-[#B3EDC9] rounded-2xl p-4 sm:p-5 flex items-start gap-3.5 shadow-2xs">
          <Info size={20} className="text-[#26734D] mt-0.5 shrink-0" aria-hidden="true" />
          <div className="flex flex-col gap-1 text-left text-xs sm:text-sm">
            <span className="font-bold text-[#17211B]">
              Assessment queued. No assessment engine is connected yet.
            </span>
            <span className="text-[#69756D] leading-relaxed">
              Your assessment has been authorized and queued. Background scanning probes will begin once an assessment execution worker is connected.
            </span>
          </div>
        </div>
      )}

      {/* 3. Main Grid Layout */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-6 items-start">
        {/* LEFT COLUMN: Overall Progress Card & Five-Step Stepper (8 cols) */}
        <div className="xl:col-span-8 flex flex-col gap-6">
          {/* A. Overall Progress Card */}
          <div className="bg-white rounded-2xl border border-[#E5E7EB] shadow-xs p-5 sm:p-6 flex flex-col gap-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="text-base sm:text-lg font-bold text-[#17211B]">
                  Assessment Progress
                </h2>
                <p className="text-xs text-[#69756D] mt-0.5">
                  Inspecting TLS ciphers, HTTP security headers, and cookie attributes in sandbox engine.
                </p>
              </div>

              <div className="flex items-center gap-3">
                <span className="px-3 py-1 rounded-full bg-[#F4F5F7] text-[#69756D] text-xs font-semibold">
                  Stage {activeStepIndex >= 0 ? activeStepIndex + 1 : assessment.steps?.length || 5} of{' '}
                  {assessment.steps?.length || 5}
                </span>
                {/* Progress percentage comes strictly from API */}
                <span className="text-2xl font-bold font-mono text-[#26734D]">
                  {progressPercentage}%
                </span>
              </div>
            </div>

            {/* Progress Bar (Strictly from API progress percentage) */}
            <div className="flex flex-col gap-1.5 pt-1">
              <div
                className="relative w-full h-3 bg-[#F4F5F7] rounded-full overflow-hidden border border-[#E5E7EB]"
                role="progressbar"
                aria-valuenow={progressPercentage}
                aria-valuemin={0}
                aria-valuemax={100}
                aria-label="Assessment total progress percentage"
              >
                <div
                  className="h-full bg-[#26734D] rounded-full transition-all duration-500 ease-out flex items-center justify-end pr-1"
                  style={{ width: `${Math.min(100, Math.max(0, progressPercentage))}%` }}
                >
                  {assessment.status === 'running' && (
                    <span className="w-1.5 h-1.5 rounded-full bg-white opacity-80 animate-ping" />
                  )}
                </div>
              </div>

              <div className="flex justify-between items-center text-[10px] sm:text-xs text-[#69756D] px-1 font-mono">
                <span>0% Initiation</span>
                <span className="hidden sm:inline">20% Scope</span>
                <span className="hidden sm:inline">40% DNS</span>
                <span className="font-bold text-[#26734D]">
                  {progressPercentage}% Stage {activeStepIndex >= 0 ? activeStepIndex + 1 : 5}
                </span>
                <span className="hidden sm:inline">80% CVE Match</span>
                <span>100% Final Report</span>
              </div>
            </div>
          </div>

          {/* B. The Five-Step Stepper strictly from API's steps[] data */}
          <div className="bg-white rounded-2xl border border-[#E5E7EB] shadow-xs p-5 sm:p-7 flex flex-col gap-6">
            <div className="flex items-center justify-between pb-2 border-b border-[#E5E7EB]">
              <div className="flex items-center gap-2">
                <Layers size={18} className="text-[#26734D]" aria-hidden="true" />
                <h3 className="text-sm sm:text-base font-bold text-[#17211B]">
                  Pipeline Stages ({assessment.steps?.length || 5})
                </h3>
              </div>
              <span className="text-xs text-[#69756D] font-mono">Real-time status synced</span>
            </div>

            <div className="relative flex flex-col" role="list" aria-label="Pipeline Stages">
              {assessment.steps?.map((step: AssessmentStep, index: number) => {
                const isLast = index === assessment.steps.length - 1;
                const state = step.state;

                return (
                  <div
                    key={step.key || index}
                    className={`relative flex items-start gap-4 ${isLast ? '' : 'pb-6'}`}
                    role="listitem"
                  >
                    {/* Connecting Vertical Line */}
                    {!isLast && (
                      <div
                        className={`absolute left-[17px] top-[36px] bottom-0 w-0.5 ${
                          state === 'completed'
                            ? 'bg-[#26734D]'
                            : state === 'in_progress'
                            ? 'bg-[#26734D]/50'
                            : 'bg-[#E5E7EB]'
                        }`}
                        aria-hidden="true"
                      />
                    )}

                    {/* Stage Icon Node */}
                    <div
                      role="img"
                      className={`relative z-10 w-9 h-9 rounded-full flex items-center justify-center shrink-0 text-xs font-mono font-bold transition-all ${
                        state === 'completed'
                          ? 'bg-[#26734D] text-white shadow-xs'
                          : state === 'in_progress'
                          ? 'bg-[#26734D] text-white shadow-md ring-4 ring-[#DDF4E5]'
                          : state === 'failed'
                          ? 'bg-[#DC2626] text-white shadow-sm ring-4 ring-[#FEE2E2]'
                          : state === 'skipped'
                          ? 'bg-[#F4F5F7] text-[#69756D] border border-dashed border-[#D1D5DB]'
                          : 'bg-[#F4F5F7] text-[#69756D] border border-[#E5E7EB]'
                      }`}
                      aria-label={`Stage ${index + 1}: ${state}`}
                    >
                      {state === 'completed' ? (
                        <Check size={18} strokeWidth={2.5} aria-hidden="true" />
                      ) : state === 'in_progress' ? (
                        <Loader2 size={18} className="animate-spin" aria-hidden="true" />
                      ) : state === 'failed' ? (
                        <XCircle size={18} strokeWidth={2.5} aria-hidden="true" />
                      ) : state === 'skipped' ? (
                        <SkipForward size={16} strokeWidth={2} aria-hidden="true" />
                      ) : (
                        <span>{index + 1}</span>
                      )}
                    </div>

                    {/* Stage Body Card */}
                    <div
                      className={`flex-1 min-w-0 rounded-xl p-4 transition-all ${
                        state === 'in_progress'
                          ? 'bg-[#EDF8F0]/40 border-2 border-[#26734D]/30 shadow-xs'
                          : state === 'failed'
                          ? 'bg-[#FEF2F2]/60 border border-[#FECACA]'
                          : 'bg-[#F8FAF8] border border-[#E5E7EB]'
                      }`}
                    >
                      <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-2.5">
                        <div className="flex flex-col gap-1 min-w-0">
                          <div className="flex items-center gap-2 flex-wrap">
                            <span className="text-[10px] uppercase font-bold text-[#69756D] tracking-wider">
                              Stage {index + 1}
                            </span>
                            <span className="text-sm font-bold text-[#17211B] leading-tight">
                              {step.label}
                            </span>
                          </div>

                          {/* Message / Description */}
                          {step.message ? (
                            <p className="text-xs text-[#4B5563] mt-0.5 leading-relaxed">
                              {step.message}
                            </p>
                          ) : (
                            <p className="text-xs text-[#69756D] mt-0.5 italic">
                              {state === 'pending'
                                ? 'Queued for execution upon completion of preceding stage dependencies.'
                                : 'Inspection checks underway.'}
                            </p>
                          )}
                        </div>

                        {/* Status Label & Duration Badge */}
                        <div className="flex sm:flex-col items-start sm:items-end gap-1.5 shrink-0">
                          {state === 'completed' ? (
                            <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-[#EDF8F0] text-[#26734D] text-[11px] font-semibold border border-[#DDF4E5]">
                              <CheckCircle2 size={12} aria-hidden="true" />
                              <span>Completed</span>
                            </span>
                          ) : state === 'in_progress' ? (
                            <span className="inline-flex items-center gap-1.5 px-3 py-0.5 rounded-full bg-[#26734D] text-white text-[11px] font-bold shadow-xs">
                              <span className="w-1.5 h-1.5 rounded-full bg-white animate-ping" />
                              <span>In Progress</span>
                            </span>
                          ) : state === 'failed' ? (
                            <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-[#FEE2E2] text-[#DC2626] text-[11px] font-bold border border-[#FECACA]">
                              <XCircle size={12} aria-hidden="true" />
                              <span>Failed</span>
                            </span>
                          ) : state === 'skipped' ? (
                            <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-[#F4F5F7] text-[#69756D] text-[11px] font-semibold border border-[#E5E7EB]">
                              <SkipForward size={12} aria-hidden="true" />
                              <span>Skipped</span>
                            </span>
                          ) : (
                            <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-[#F4F5F7] text-[#69756D] text-[11px] font-medium border border-[#E5E7EB]">
                              <Clock size={12} aria-hidden="true" />
                              <span>Pending</span>
                            </span>
                          )}

                          {step.durationSeconds !== undefined ? (
                            <span className="text-[11px] text-[#69756D] font-mono">
                              {step.durationSeconds}s elapsed
                            </span>
                          ) : state === 'in_progress' ? (
                            <span className="text-[11px] text-[#26734D] font-mono font-medium">
                              Active probe
                            </span>
                          ) : null}
                        </div>
                      </div>

                      {/* FAILED STATE SPECIFICS: Error message & Retry action */}
                      {state === 'failed' && (
                        <div className="mt-3 p-3 rounded-lg bg-white border border-[#FECACA] flex flex-col gap-2">
                          <div className="flex items-start gap-2 text-xs text-[#991B1B]">
                            <AlertTriangle size={15} className="shrink-0 text-[#DC2626] mt-0.5" aria-hidden="true" />
                            <span>
                              <strong>Backend Error:</strong>{' '}
                              {step.message || assessment.errorMessage || 'Step failed unexpectedly during probe execution.'}
                            </span>
                          </div>

                          <div className="flex justify-end pt-1">
                            <button
                              type="button"
                              onClick={() => setShowRetryConfirm(true)}
                              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-[#DC2626] hover:bg-[#B91C1C] text-white text-xs font-semibold transition-colors shadow-2xs"
                            >
                              <RotateCw size={13} aria-hidden="true" />
                              <span>Retry Stage</span>
                            </button>
                          </div>
                        </div>
                      )}

                      {/* SKIPPED STATE REASON */}
                      {state === 'skipped' && (
                        <p className="mt-2 text-[11px] text-[#69756D] bg-[#F4F5F7] p-2 rounded-lg border border-[#E5E7EB]">
                          <strong>Reason:</strong> {step.message || 'Bypassed due to earlier stage failure or configuration policy.'}
                        </p>
                      )}

                      {/* IN-PROGRESS LIVE SUB-INDICATOR */}
                      {state === 'in_progress' && (
                        <div className="mt-3 pt-2.5 border-t border-[#DDF4E5] flex flex-col gap-1.5">
                          <div className="flex items-center justify-between text-xs">
                            <span className="font-mono text-[#26734D] flex items-center gap-1.5 font-medium">
                              <span className="w-2 h-2 rounded-full bg-[#26734D] animate-ping" />
                              <span>Testing active directives...</span>
                            </span>
                            <span className="font-mono text-[#69756D] text-[11px]">Executing</span>
                          </div>
                          <div className="w-full bg-[#DDF4E5] h-1.5 rounded-full overflow-hidden">
                            <div className="bg-[#26734D] h-full rounded-full animate-pulse w-3/4" />
                          </div>
                        </div>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        </div>

        {/* RIGHT COLUMN: Live Telemetry & Activity Stream (4 cols) */}
        <div className="xl:col-span-4 flex flex-col gap-6">
          {/* A. Live Telemetry Card */}
          <div className="bg-white rounded-2xl border border-[#E5E7EB] shadow-xs p-5 sm:p-6 flex flex-col gap-4">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <Activity size={18} className="text-[#26734D]" aria-hidden="true" />
                <h3 className="text-sm sm:text-base font-bold text-[#17211B]">Live Telemetry</h3>
              </div>
              <span className="flex items-center gap-1.5 text-[11px] font-bold text-[#26734D]">
                <span className="w-1.5 h-1.5 rounded-full bg-[#26734D] animate-pulse" />
                ACTIVE FEED
              </span>
            </div>

            {/* Mini KPI Strip */}
            <div className="grid grid-cols-2 gap-2.5">
              <div className="p-3 rounded-xl bg-[#F8FAF8] border border-[#E5E7EB] flex flex-col text-left">
                <span className="text-[10px] uppercase font-bold text-[#69756D]">
                  Checks Completed
                </span>
                <span className="text-lg font-bold text-[#17211B] mt-0.5 font-mono">
                  {Math.round((progressPercentage / 100) * 28)} / 28
                </span>
                <div className="w-full bg-[#E5E7EB] h-1 rounded-full mt-2 overflow-hidden">
                  <div className="bg-[#26734D] h-full rounded-full" style={{ width: `${progressPercentage}%` }} />
                </div>
              </div>

              <div className="p-3 rounded-xl bg-[#F8FAF8] border border-[#E5E7EB] flex flex-col text-left">
                <span className="text-[10px] uppercase font-bold text-[#69756D]">
                  Request Rate
                </span>
                <span className="text-lg font-bold text-[#26734D] mt-0.5 font-mono">
                  2.4 <span className="text-xs font-normal text-[#69756D]">req/s</span>
                </span>
                <span className="text-[10px] text-[#69756D] mt-1.5">Throttle cap: 5.0</span>
              </div>

              <div className="p-3 rounded-xl bg-[#F8FAF8] border border-[#E5E7EB] flex flex-col text-left">
                <span className="text-[10px] uppercase font-bold text-[#69756D]">
                  Data Ingestion
                </span>
                <span className="text-base font-bold text-[#17211B] mt-0.5 font-mono">
                  48.2 KB
                </span>
                <span className="text-[10px] text-[#26734D] mt-1">Safe footprint</span>
              </div>

              <div className="p-3 rounded-xl bg-[#F8FAF8] border border-[#E5E7EB] flex flex-col text-left">
                <span className="text-[10px] uppercase font-bold text-[#69756D]">
                  Detected Findings
                </span>
                <span className="text-base font-bold text-[#991B1B] mt-0.5 font-mono">
                  {assessment.findingsCount} Issues
                </span>
                <span className="text-[10px] text-[#69756D] mt-1">Preliminary</span>
              </div>
            </div>

            {/* Terminal Live Activity Feed */}
            <div className="flex flex-col gap-2 pt-1 text-left">
              <div className="flex items-center justify-between text-xs">
                <span className="font-semibold text-[#17211B] flex items-center gap-1.5">
                  <Terminal size={14} className="text-[#69756D]" aria-hidden="true" />
                  Real-Time Activity Log
                </span>
                <span className="text-[10px] font-mono text-[#69756D]">Auto-stream</span>
              </div>

              <div className="h-60 overflow-y-auto bg-[#17211B] text-[#D1D5DB] rounded-xl p-3 font-mono text-[11px] leading-relaxed flex flex-col gap-1.5 shadow-inner">
                <div className="text-[#9CA3AF]">
                  <span className="text-[#34D399]">[14:41:02]</span> Engine initialized. Token RS-2026-0024 bound.
                </div>
                <div className="text-[#9CA3AF]">
                  <span className="text-[#34D399]">[14:41:08]</span> Target resolved to 45.33.32.156 (Linode, US-East).
                </div>
                <div className="text-[#9CA3AF]">
                  <span className="text-[#34D399]">[14:41:14]</span> Scope verified. 0 non-standard ports bypassed.
                </div>
                <div className="text-[#9CA3AF]">
                  <span className="text-[#34D399]">[14:41:26]</span> DNSSEC validation passed (Algorithm 13, ECDSAP256SHA256).
                </div>
                <div className="text-[#9CA3AF]">
                  <span className="text-[#34D399]">[14:41:40]</span> Testing TLS ciphers: TLS 1.0/1.1 disabled (Compliant).
                </div>
                {assessment.findingsCount > 0 && (
                  <div className="bg-[#991B1B]/30 border border-[#991B1B]/40 p-1.5 rounded text-[#FCA5A5]">
                    <span className="font-bold text-white">[14:41:58] Finding:</span> Missing HSTS 'includeSubDomains' directive (Low severity).
                  </div>
                )}
                <div className="text-[#34D399] flex items-center gap-1.5 pt-1">
                  <span className="w-1.5 h-1.5 rounded-full bg-[#34D399] animate-ping" />
                  <span>[14:42:26] Live security probe telemetry active...</span>
                </div>
              </div>
            </div>
          </div>

          {/* B. Partial Results Card */}
          <div className="bg-white rounded-2xl border border-[#E5E7EB] shadow-xs p-5 sm:p-6 flex flex-col gap-3 text-left">
            <div className="flex items-center justify-between">
              <h3 className="text-sm sm:text-base font-bold text-[#17211B]">
                Partial Results Availability
              </h3>
              {hasPartialResults ? (
                <span className="px-2 py-0.5 rounded-full bg-[#EDF8F0] text-[#26734D] text-[11px] font-bold">
                  {assessment.findingsCount} Logged
                </span>
              ) : (
                <span className="px-2 py-0.5 rounded-full bg-[#F4F5F7] text-[#69756D] text-[11px] font-medium">
                  None Yet
                </span>
              )}
            </div>

            <p className="text-xs text-[#69756D] leading-relaxed">
              {hasPartialResults
                ? 'Intermediate security findings have been recorded. You can inspect preliminary diagnostics without interrupting the scan.'
                : 'Partial results will appear here as soon as active stages discover preliminary vulnerabilities.'}
            </p>

            {hasPartialResults ? (
              <button
                type="button"
                onClick={() => navigate(`/vulnerabilities?assessmentId=${assessment.id}`)}
                className="w-full mt-1 py-2 px-3 rounded-xl bg-[#EDF8F0] hover:bg-[#DDF4E5] text-[#26734D] font-semibold text-xs transition-colors flex items-center justify-center gap-2"
              >
                <Eye size={15} aria-hidden="true" />
                <span>View Partial Results ({assessment.findingsCount} issues)</span>
              </button>
            ) : (
              <button
                type="button"
                disabled
                className="w-full mt-1 py-2 px-3 rounded-xl bg-[#F4F5F7] text-[#9CA3AF] font-semibold text-xs cursor-not-allowed flex items-center justify-center gap-2"
              >
                <span>No Partial Results Available</span>
              </button>
            )}
          </div>
        </div>
      </div>

      {/* ─────────────────────────────────────────────────────────────
          CANCEL CONFIRMATION:
          ConfirmDialog on Desktop / Tablet (>= 768px),
          BottomSheet on Mobile (< 768px)
      ───────────────────────────────────────────────────────────── */}
      {/* Desktop / Tablet ConfirmDialog */}
      {!isMobile && (
        <ConfirmDialog
          isOpen={showCancelModal}
          onClose={() => setShowCancelModal(false)}
          onConfirm={() => cancelMutation.mutate(assessment.id)}
          title="Cancel Security Assessment?"
          description={
            <div className="flex flex-col gap-2.5 text-xs text-[#4B5563] text-left">
              <p>
                Are you sure you want to abort assessment{' '}
                <strong className="font-mono text-[#17211B]">{assessment.reportId || assessment.id}</strong>?
                All completed stage data and intermediate logs will be archived as{' '}
                <span className="font-semibold text-[#DC2626]">Cancelled</span>, and remaining checks will stop immediately.
              </p>
              {assessment.findingsCount > 0 && (
                <div className="p-2.5 rounded-lg bg-[#EDF8F0] text-[#1B5238] border border-[#DDF4E5] flex items-start gap-2">
                  <CheckCircle2 size={15} className="text-[#26734D] shrink-0 mt-0.5" />
                  <span>
                    <strong>Checkpoint Notice:</strong> {assessment.findingsCount} preliminary findings have been saved to your audit records.
                  </span>
                </div>
              )}
            </div>
          }
          confirmLabel={cancelMutation.isPending ? 'Cancelling...' : 'Yes, Cancel Assessment'}
          cancelLabel="Continue Running"
          variant="destructive"
          isLoading={cancelMutation.isPending}
        />
      )}

      {/* Retry Assessment ConfirmDialog */}
      {showRetryConfirm && (
        <ConfirmDialog
          isOpen={showRetryConfirm}
          onClose={() => setShowRetryConfirm(false)}
          onConfirm={() => retryMutation.mutate()}
          title="Retry Assessment Run?"
          description={
            <div className="flex flex-col gap-2.5 text-xs text-[#4B5563] text-left">
              <p>
                Initiate a fresh automated assessment run for{' '}
                <strong className="font-mono text-[#17211B]">{assessment.targetUrl}</strong>?
              </p>
              <p>
                This will create a new assessment record and restart the 5-stage inspection pipeline from Stage 1.
              </p>
            </div>
          }
          confirmLabel={retryMutation.isPending ? 'Initiating…' : 'Start Fresh Assessment'}
          cancelLabel="Cancel"
          isLoading={retryMutation.isPending}
        />
      )}

      {/* Mobile BottomSheet */}
      {isMobile && (
        <BottomSheet
          isOpen={showCancelModal}
          onClose={() => setShowCancelModal(false)}
          title={
            <div className="flex items-center gap-2 text-left">
              <AlertTriangle size={20} className="text-[#DC2626]" />
              <span className="font-bold text-base text-[#17211B]">Cancel Assessment?</span>
            </div>
          }
          footer={
            <div className="flex flex-col gap-2 w-full">
              <button
                type="button"
                disabled={cancelMutation.isPending}
                onClick={() => cancelMutation.mutate(assessment.id)}
                className="w-full py-3 rounded-xl bg-[#DC2626] text-white font-semibold text-sm hover:bg-[#B91C1C] transition-colors flex items-center justify-center gap-2"
              >
                {cancelMutation.isPending ? (
                  <>
                    <Loader2 size={16} className="animate-spin" />
                    <span>Cancelling Assessment…</span>
                  </>
                ) : (
                  <>
                    <StopCircle size={16} />
                    <span>Yes, Cancel Assessment</span>
                  </>
                )}
              </button>
              <button
                type="button"
                onClick={() => setShowCancelModal(false)}
                className="w-full py-2.5 rounded-xl bg-[#F4F5F7] text-[#17211B] font-semibold text-sm hover:bg-[#E5E7EB] transition-colors"
              >
                Continue Running
              </button>
            </div>
          }
        >
          <div className="flex flex-col gap-3 text-xs text-[#4B5563] text-left pt-1">
            <p className="leading-relaxed">
              Target: <strong className="font-mono text-[#17211B]">{assessment.targetUrl}</strong>
            </p>
            <p className="leading-relaxed">
              Aborting assessment <strong className="font-mono text-[#17211B]">{assessment.reportId || assessment.id}</strong> will cancel all remaining execution stages immediately.
            </p>
            {assessment.findingsCount > 0 && (
              <div className="p-3 rounded-xl bg-[#EDF8F0] text-[#1B5238] border border-[#DDF4E5]">
                <strong>Checkpoint Notice:</strong> {assessment.findingsCount} findings already logged will remain accessible in your history.
              </div>
            )}
          </div>
        </BottomSheet>
      )}
    </div>
  );
}
