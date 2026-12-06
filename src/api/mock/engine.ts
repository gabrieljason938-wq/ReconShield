/**
 * src/api/mock/engine.ts
 *
 * The mock engine — implements the same ApiClient interface as the real
 * HTTP client but operates entirely in-memory.
 *
 * Realistic behaviours:
 *   • Simulated latency (variable, P95 ≈ 600 ms)
 *   • Pagination, filtering, sorting
 *   • Assessment life-cycle simulation: queued → running (steps advance
 *     over real time) → completed | failed
 *   • Deterministic seed so the same session always sees consistent data
 */
import {
  type ApiEnvelope,
  type PaginatedEnvelope,
  type AssessmentListParams,
  type FindingListParams,
  type AssetListParams,
  type CreateAssessmentParams,
  type UpdateFindingStatusParams,
  type LoginParams,
  type UpdateSettingsParams,
  type Assessment,
  type AssessmentStep,
  type Finding,
  type Asset,
  type Notification,
  type DashboardStats,
  type DashboardSummary,
  type SeverityDistribution,
  type RecentAssessmentItem,
  type RemediationProgress,
  paginatedEnvelope,
} from '../schemas';
import {
  ApiError,
  API_ERROR_CODES,
  notFoundError,
  unauthorizedError,
} from '../errors';
import {
  MOCK_USER,
  MOCK_ASSESSMENTS,
  MOCK_FINDINGS,
  MOCK_ASSETS,
  MOCK_REPORTS,
  MOCK_NOTIFICATIONS,
  MOCK_SETTINGS,
  MOCK_DASHBOARD_STATS,
} from './data';
import { sanitizeCsvCell } from '../../lib/csv';

// ─────────────────────────────────────────────────────────────
// Internal mutable state (module-level singletons)
// ─────────────────────────────────────────────────────────────

// Deep-clone so mutations don't clobber the frozen data module
const assessmentsStore: Assessment[] = JSON.parse(JSON.stringify(MOCK_ASSESSMENTS));
const findingsStore: Finding[] = JSON.parse(JSON.stringify(MOCK_FINDINGS));
const assetsStore: Asset[] = JSON.parse(JSON.stringify(MOCK_ASSETS));
const notificationsStore: Notification[] = JSON.parse(JSON.stringify(MOCK_NOTIFICATIONS));
let settingsStore = JSON.parse(JSON.stringify(MOCK_SETTINGS));

// The "live" assessment currently running through the step-advancement loop
const LIVE_ID = 'a-003';

// ─────────────────────────────────────────────────────────────
// Step advancement — runs every 8 s in real time
// ─────────────────────────────────────────────────────────────

const STEP_SEQUENCE: Array<{
  key: string;
  label: string;
  durationMs: number;
  successMessage: string;
}> = [
  {
    key: 'enumeration',
    label: 'Target Enumeration & Subdomains',
    durationMs: 16_000,
    successMessage: 'Discovered 5 active DNS endpoints',
  },
  {
    key: 'port_scan',
    label: 'Port & Protocol Fingerprinting',
    durationMs: 24_000,
    successMessage: 'L4 SYN scan complete on ports 1–65535',
  },
  {
    key: 'vulnerability_probe',
    label: 'Active Vulnerability Probing',
    durationMs: 32_000,
    successMessage: 'Executed 1,248 probe sequences — 4 issues found',
  },
  {
    key: 'threat_analysis',
    label: 'Threat Posture Analysis',
    durationMs: 20_000,
    successMessage: 'Risk matrix scored against CVSS 3.1 baseline',
  },
  {
    key: 'report_generation',
    label: 'Report Generation',
    durationMs: 8_000,
    successMessage: 'PDF + CSV exports ready for RS-2026-0025',
  },
];

const TOTAL_DURATION_MS = STEP_SEQUENCE.reduce((sum, s) => sum + s.durationMs, 0); // 100 s

// When the engine module is first imported we record the start time and
// advance steps based on elapsed real time.  This means every page refresh
// picks up where the scan left off.
const simulationStartMs = Date.now();
// Allow failure mode to be toggled (defaults false — happy path)
let simulateFail = false;
// Failure happens at the vulnerability_probe step
const FAIL_STEP_INDEX = 2;
// Optional: if the assessment has already been completed/cancelled in this
// module's lifetime we freeze it
let liveAssessmentFinalised = false;

function buildInitialSteps(): AssessmentStep[] {
  return STEP_SEQUENCE.map((s) => ({
    key: s.key,
    label: s.label,
    state: 'pending' as const,
    startedAt: undefined,
    completedAt: undefined,
    durationSeconds: undefined,
  }));
}

function computeLiveAssessmentState(): Partial<Assessment> {
  if (liveAssessmentFinalised) return {};

  const elapsedMs = Date.now() - simulationStartMs;
  const steps: AssessmentStep[] = buildInitialSteps();

  let consumed = 0;
  let activeStepIndex = -1;
  let progress = 0;

  for (let i = 0; i < STEP_SEQUENCE.length; i++) {
    const s = STEP_SEQUENCE[i];
    if (elapsedMs >= consumed + s.durationMs) {
      // This step is done
      const shouldFail = simulateFail && i === FAIL_STEP_INDEX;
      steps[i] = {
        ...steps[i],
        state: shouldFail ? 'failed' : 'completed',
        message: shouldFail
          ? 'Rate-limit exceeded — probe rejected by WAF after 412 requests'
          : s.successMessage,
        startedAt: new Date(simulationStartMs + consumed).toISOString(),
        completedAt: new Date(simulationStartMs + consumed + s.durationMs).toISOString(),
        durationSeconds: Math.round(s.durationMs / 1000),
      };
      if (shouldFail) {
        // All subsequent steps → skipped
        for (let j = i + 1; j < STEP_SEQUENCE.length; j++) {
          steps[j] = { ...steps[j], state: 'skipped' };
        }
        liveAssessmentFinalised = true;
        return {
          status: 'failed',
          progress: Math.round(((consumed + s.durationMs) / TOTAL_DURATION_MS) * 100),
          steps,
          finishedAt: new Date(simulationStartMs + consumed + s.durationMs).toISOString(),
          errorMessage: 'Vulnerability probe blocked by target WAF after 412 requests.',
        };
      }
      consumed += s.durationMs;
      activeStepIndex = i;
      progress = Math.round((consumed / TOTAL_DURATION_MS) * 100);
    } else {
      // This step is in-progress
      const inStepElapsed = elapsedMs - consumed;
      const inStepFraction = Math.min(inStepElapsed / s.durationMs, 1);
      const overallProgress =
        consumed / TOTAL_DURATION_MS + (inStepFraction * s.durationMs) / TOTAL_DURATION_MS;
      progress = Math.round(overallProgress * 100);
      steps[i] = {
        ...steps[i],
        state: 'in_progress',
        message: `${Math.round(inStepFraction * 100)}% complete`,
        startedAt: new Date(simulationStartMs + consumed).toISOString(),
      };
      activeStepIndex = i;
      break; // remaining steps stay pending
    }
  }

  // All steps completed
  if (activeStepIndex === STEP_SEQUENCE.length - 1 && steps[activeStepIndex].state === 'completed') {
    liveAssessmentFinalised = true;
    return {
      status: 'completed',
      progress: 100,
      steps,
      finishedAt: new Date(simulationStartMs + TOTAL_DURATION_MS).toISOString(),
      highestSeverity: 'medium',
      findingsCount: 4,
      criticalCount: 0,
      highCount: 0,
      mediumCount: 2,
      lowCount: 2,
      informationalCount: 0,
      assetsDiscovered: 5,
    };
  }

  return {
    status: 'running',
    progress,
    steps,
  };
}

function getLiveAssessment(): Assessment {
  const base = assessmentsStore.find((a) => a.id === LIVE_ID)!;
  const live = computeLiveAssessmentState();
  return { ...base, ...live };
}

// ─────────────────────────────────────────────────────────────
// Latency simulation
// ─────────────────────────────────────────────────────────────

function jitter(baseMs = 300): number {
  // Gaussian-ish: base ± 40%
  return baseMs * (0.6 + Math.random() * 0.8);
}

async function delay(baseMs = 300): Promise<void> {
  return new Promise((r) => setTimeout(r, jitter(baseMs)));
}

// ─────────────────────────────────────────────────────────────
// Sorting helper
// ─────────────────────────────────────────────────────────────

function sortItems<T>(
  items: T[],
  sortBy: keyof T | undefined,
  sortDir: 'asc' | 'desc' | undefined,
): T[] {
  if (!sortBy) return items;
  const dir = sortDir === 'desc' ? -1 : 1;
  return [...items].sort((a, b) => {
    const av = a[sortBy];
    const bv = b[sortBy];
    if (av === bv) return 0;
    if (av === undefined || av === null) return 1;
    if (bv === undefined || bv === null) return -1;
    return av < bv ? -dir : dir;
  });
}

// ─────────────────────────────────────────────────────────────
// Auth session (trivial for mock)
// ─────────────────────────────────────────────────────────────

let mockToken: string | null =
  (typeof sessionStorage !== 'undefined' ? sessionStorage.getItem('rs_token') : null) ??
  `mock_${MOCK_USER.id}_${Date.now()}`;

function envelope<T>(data: T): ApiEnvelope<T> {
  return { data, isMock: true, requestId: `mock-${Math.random().toString(36).slice(2)}` };
}

// ─────────────────────────────────────────────────────────────
// Mock client implementation
// ─────────────────────────────────────────────────────────────

export const mockClient = {
  // ── Auth ──────────────────────────────────────────────────
  auth: {
    async login(params: LoginParams): Promise<ApiEnvelope<{ user: typeof MOCK_USER; token: string }>> {
      await delay(400);
      const isBadEmail =
        params.email.includes('unknown') ||
        params.email.includes('invalid') ||
        params.email.includes('wrong') ||
        params.email.includes('fail');
      const isBadPassword =
        params.password.length < 8 ||
        params.password.toLowerCase().includes('wrong') ||
        params.password === 'badpassword' ||
        params.password === 'invalid';

      if (isBadEmail || isBadPassword) {
        throw new ApiError({
          message: 'Incorrect email or password',
          code: API_ERROR_CODES.UNAUTHORIZED,
          statusCode: 401,
          isMock: true,
        });
      }
      mockToken = `mock_${MOCK_USER.id}_${Date.now()}`;
      if (typeof sessionStorage !== 'undefined') {
        sessionStorage.setItem('rs_token', mockToken);
      }
      return envelope({ user: MOCK_USER, token: mockToken });
    },

    async logout(): Promise<void> {
      await delay(150);
      mockToken = null;
      if (typeof sessionStorage !== 'undefined') {
        sessionStorage.removeItem('rs_token');
      }
    },

    async me(): Promise<ApiEnvelope<typeof MOCK_USER>> {
      await delay(150);
      if (!mockToken) {
        if (typeof window !== 'undefined') {
          window.dispatchEvent(
            new CustomEvent('auth:unauthorized', {
              detail: { message: 'Session expired. Please sign in again.' },
            }),
          );
        }
        throw unauthorizedError(true);
      }
      return envelope(MOCK_USER);
    },
  },

  // ── Assessments ───────────────────────────────────────────
  assessments: {
    async list(params: Partial<AssessmentListParams> = {}): Promise<PaginatedEnvelope<Assessment>> {
      await delay(400);
      const { page = 1, pageSize = 20, status, sortBy, sortDir, search } = params;

      // Merge live assessment
      let items: Assessment[] = assessmentsStore.map((a) =>
        a.id === LIVE_ID ? getLiveAssessment() : a,
      );

      // Filter
      if (status) items = items.filter((a) => a.status === status);
      if (search) {
        const q = search.toLowerCase();
        items = items.filter(
          (a) =>
            a.targetUrl.toLowerCase().includes(q) ||
            a.reportId.toLowerCase().includes(q) ||
            (a.notes ?? '').toLowerCase().includes(q),
        );
      }

      // Sort
      if (sortBy) items = sortItems(items, sortBy as keyof Assessment, sortDir);
      else items = items.sort((a, b) => (b.startedAt ?? '').localeCompare(a.startedAt ?? ''));

      return { ...paginatedEnvelope(items, page, pageSize, true) };
    },

    async get(id: string): Promise<ApiEnvelope<Assessment>> {
      await delay(300);
      const base = assessmentsStore.find((a) => a.id === id);
      if (!base) throw notFoundError('Assessment', id, true);
      const assessment = id === LIVE_ID ? getLiveAssessment() : base;
      return envelope(assessment);
    },

    async create(params: CreateAssessmentParams): Promise<ApiEnvelope<Assessment>> {
      await delay(800);

      // Server-side authorization verification simulation
      if (params.authorized === false) {
        throw new ApiError({
          message: 'Legal authorization consent attestation is required to initiate an assessment.',
          code: API_ERROR_CODES.FORBIDDEN,
          statusCode: 403,
          isMock: true,
        });
      }

      // Check for already-running scan against the same target
      const running = assessmentsStore.find(
        (a) => a.status === 'running' && a.targetUrl === params.targetUrl,
      );
      if (running) {
        throw new ApiError({
          message: `An assessment is already running for ${params.targetUrl}.`,
          code: API_ERROR_CODES.ASSESSMENT_ALREADY_RUNNING,
          statusCode: 409,
          isMock: true,
        });
      }

      const n = assessmentsStore.length + 1;
      const newId = `a-${String(n).padStart(3, '0')}-new`;
      const newAssessment: Assessment = {
        id: newId,
        reportId: `RS-2026-${String(40 + n).padStart(4, '0')}`,
        targetUrl: params.targetUrl,
        profile: params.profile ?? 'standard',
        status: 'queued',
        startedAt: new Date().toISOString(),
        progress: 0,
        steps: [
          { key: 'enumeration', label: 'Target Enumeration & Subdomains', state: 'pending' },
          { key: 'port_scan', label: 'Port & Protocol Fingerprinting', state: 'pending' },
          { key: 'vulnerability_probe', label: 'Active Vulnerability Probing', state: 'pending' },
          { key: 'threat_analysis', label: 'Threat Posture Analysis', state: 'pending' },
          { key: 'report_generation', label: 'Report Generation', state: 'pending' },
        ],
        highestSeverity: null,
        findingsCount: 0,
        criticalCount: 0,
        highCount: 0,
        mediumCount: 0,
        lowCount: 0,
        informationalCount: 0,
        assetsDiscovered: 0,
        initiatedBy: MOCK_USER.name,
        notes: params.notes,
      };
      assessmentsStore.unshift(newAssessment);

      // After 2 s transition to running
      setTimeout(() => {
        const idx = assessmentsStore.findIndex((a) => a.id === newId);
        if (idx !== -1) {
          assessmentsStore[idx] = {
            ...assessmentsStore[idx],
            status: 'running',
            steps: [
              {
                key: 'enumeration',
                label: 'Target Enumeration & Subdomains',
                state: 'in_progress',
                message: 'Resolving DNS records…',
                startedAt: new Date().toISOString(),
              },
              ...assessmentsStore[idx].steps.slice(1),
            ],
          };
        }
      }, 2000);

      return envelope(newAssessment);
    },

    async start(id: string): Promise<ApiEnvelope<Assessment>> {
      await delay(400);
      const idx = assessmentsStore.findIndex((a) => a.id === id);
      if (idx === -1) throw notFoundError('Assessment', id, true);
      assessmentsStore[idx] = {
        ...assessmentsStore[idx],
        status: 'queued',
      };
      return envelope(assessmentsStore[idx]);
    },

    async cancel(id: string): Promise<ApiEnvelope<Assessment>> {
      await delay(400);
      const idx = assessmentsStore.findIndex((a) => a.id === id);
      if (idx === -1) throw notFoundError('Assessment', id, true);
      if (assessmentsStore[idx].status !== 'running' && assessmentsStore[idx].status !== 'queued') {
        throw new ApiError({
          message: 'Only running or queued assessments can be cancelled.',
          code: API_ERROR_CODES.CONFLICT,
          statusCode: 409,
          isMock: true,
        });
      }
      assessmentsStore[idx] = {
        ...assessmentsStore[idx],
        status: 'cancelled',
        finishedAt: new Date().toISOString(),
      };
      return envelope(assessmentsStore[idx]);
    },
  },

  // ── Findings ──────────────────────────────────────────────
  findings: {
    async list(params: Partial<FindingListParams> = {}): Promise<PaginatedEnvelope<Finding>> {
      await delay(350);
      const {
        page = 1,
        pageSize = 20,
        assessmentId,
        assetId,
        severity,
        status,
        verification,
        sortBy,
        sortDir,
        search,
      } = params;

      let items = [...findingsStore];

      if (assessmentId) items = items.filter((f) => f.assessmentId === assessmentId);
      if (assetId) items = items.filter((f) => f.assetId === assetId);
      if (severity) items = items.filter((f) => f.severity === severity);
      if (status) {
        items = items.filter((f) => {
          if (status === 'resolved' || status === 'remediated') {
            return f.status === 'resolved' || f.status === 'remediated';
          }
          if (status === 'in_progress' || status === 'in_review') {
            return f.status === 'in_progress' || f.status === 'in_review';
          }
          return f.status === status;
        });
      }
      if (verification) items = items.filter((f) => f.verification === verification);
      if (search) {
        const q = search.toLowerCase();
        items = items.filter(
          (f) =>
            f.title.toLowerCase().includes(q) ||
            (f.endpoint ?? '').toLowerCase().includes(q) ||
            (f.cve ?? '').toLowerCase().includes(q) ||
            (f.tags ?? []).some((t) => t.toLowerCase().includes(q)),
        );
      }

      const SEVERITY_ORDER: Record<string, number> = {
        critical: 0,
        high: 1,
        medium: 2,
        low: 3,
        informational: 4,
        passed: 5,
      };

      if (sortBy === 'severity') {
        const dir = sortDir === 'asc' ? -1 : 1;
        items = items.sort((a, b) => {
          const sa = SEVERITY_ORDER[a.severity] ?? 99;
          const sb = SEVERITY_ORDER[b.severity] ?? 99;
          return (sa - sb) * dir;
        });
      } else if (sortBy === 'riskScore' || sortBy === 'cvss') {
        const dir = sortDir === 'asc' ? 1 : -1;
        items = items.sort((a, b) => ((a.cvss ?? 0) - (b.cvss ?? 0)) * dir);
      } else if (sortBy === 'date' || sortBy === 'detectedAt') {
        const dir = sortDir === 'asc' ? 1 : -1;
        items = items.sort((a, b) => a.detectedAt.localeCompare(b.detectedAt) * dir);
      } else if (sortBy) {
        items = sortItems(items, sortBy as keyof Finding, sortDir);
      } else {
        // Default: severity asc (critical first), then detectedAt desc
        items = items.sort((a, b) => {
          const sa = SEVERITY_ORDER[a.severity] ?? 99;
          const sb = SEVERITY_ORDER[b.severity] ?? 99;
          if (sa !== sb) return sa - sb;
          return b.detectedAt.localeCompare(a.detectedAt);
        });
      }

      return { ...paginatedEnvelope(items, page, pageSize, true) };
    },

    async get(id: string): Promise<ApiEnvelope<Finding>> {
      await delay(250);
      let found = findingsStore.find((f) => f.id === id || f.id.toLowerCase() === id.toLowerCase());
      if (!found && (id.startsWith('RS-FIND') || id.includes('TLS') || id === 'vuln_01')) {
        found = findingsStore[0];
      }
      if (!found) throw notFoundError('Finding', id, true);
      return envelope(found);
    },

    async updateStatus(
      id: string,
      params: UpdateFindingStatusParams,
    ): Promise<ApiEnvelope<Finding>> {
      await delay(350);
      let idx = findingsStore.findIndex((f) => f.id === id || f.id.toLowerCase() === id.toLowerCase());
      if (idx === -1 && (id.startsWith('RS-FIND') || id.includes('TLS') || id === 'vuln_01')) {
        idx = 0;
      }
      if (idx === -1) throw notFoundError('Finding', id, true);
      findingsStore[idx] = {
        ...findingsStore[idx],
        status: params.status,
        notes: params.notes ?? findingsStore[idx].notes,
        updatedAt: new Date().toISOString(),
      };
      return envelope(findingsStore[idx]);
    },
  },

  // ── Assets ────────────────────────────────────────────────
  assets: {
    async list(params: Partial<AssetListParams> = {}): Promise<PaginatedEnvelope<Asset>> {
      await delay(350);
      const { page = 1, pageSize = 20, type, scope, status, search, sortBy, sortDir } = params;

      let items = [...assetsStore];

      if (type) items = items.filter((a) => a.type === type);
      if (scope) items = items.filter((a) => a.scope === scope);
      if (status) items = items.filter((a) => a.status === status);
      if (search) {
        const q = search.toLowerCase();
        items = items.filter(
          (a) =>
            a.hostname.toLowerCase().includes(q) ||
            (a.ip ?? '').includes(q) ||
            (a.service ?? '').toLowerCase().includes(q),
        );
      }

      if (sortBy) items = sortItems(items, sortBy as keyof Asset, sortDir);
      else items = items.sort((a, b) => (b.riskScore ?? 0) - (a.riskScore ?? 0));

      return { ...paginatedEnvelope(items, page, pageSize, true) };
    },

    async get(id: string): Promise<ApiEnvelope<Asset>> {
      await delay(250);
      const found = assetsStore.find((a) => a.id === id);
      if (!found) throw notFoundError('Asset', id, true);
      return envelope(found);
    },
  },

  // ── Reports ───────────────────────────────────────────────
  reports: {
    async list(): Promise<ApiEnvelope<(typeof MOCK_REPORTS)>> {
      await delay(200);
      return envelope([...MOCK_REPORTS]);
    },

    async get(assessmentId: string): Promise<ApiEnvelope<(typeof MOCK_REPORTS)[0]>> {
      await delay(300);
      let found = MOCK_REPORTS.find(
        (r) => r.assessmentId === assessmentId || r.reportId === assessmentId || r.id === assessmentId
      );
      if (!found) {
        // Fallback: check if an assessment exists with this ID and synthesize a report
        const assessment = assessmentsStore.find(
          (a) => a.id === assessmentId || a.reportId === assessmentId
        );
        if (assessment) {
          found = {
            id: `r-${assessment.id}`,
            assessmentId: assessment.id,
            reportId: assessment.reportId || `RS-2026-00${assessment.id.slice(-2)}`,
            generatedAt: (assessment as any).completedAt || assessment.startedAt,
            generatedBy: 'Jason Rivera',
            summary: `Automated assessment report for ${assessment.targetUrl}. Completed with ${assessment.findingsCount} findings.`,
            findingsCount: assessment.findingsCount,
            criticalCount: assessment.criticalCount,
            highCount: assessment.highCount,
            mediumCount: assessment.mediumCount,
            lowCount: assessment.lowCount,
            informationalCount: assessment.informationalCount,
            targetUrl: assessment.targetUrl,
            profile: assessment.profile,
            formats: ['pdf', 'csv'],
            downloadUrl: `/reports/${assessment.id}/download`,
          };
        }
      }
      if (!found) throw notFoundError('Report', assessmentId, true);
      return envelope(found);
    },

    async exportCsv(assessmentId: string): Promise<Blob> {
      await delay(800);
      const report = MOCK_REPORTS.find(
        (r) => r.assessmentId === assessmentId || r.reportId === assessmentId || r.id === assessmentId
      );
      if (!report) throw notFoundError('Report', assessmentId, true);
      const findings = findingsStore.filter((f) => f.assessmentId === report.assessmentId);
      const headers = ['ID', 'Title', 'Severity', 'Status', 'Verification', 'Endpoint', 'CVE', 'CVSS', 'DetectedAt'];
      const csv = [
        headers.map((h) => sanitizeCsvCell(h)).join(','),
        ...findings.map((f) =>
          [
            sanitizeCsvCell(f.id),
            sanitizeCsvCell(f.title),
            sanitizeCsvCell(f.severity),
            sanitizeCsvCell(f.status),
            sanitizeCsvCell(f.verification),
            sanitizeCsvCell(f.endpoint ?? ''),
            sanitizeCsvCell(f.cve ?? ''),
            sanitizeCsvCell(f.cvss ?? ''),
            sanitizeCsvCell(f.detectedAt),
          ].join(','),
        ),
      ].join('\r\n');
      return new Blob([csv], { type: 'text/csv' });
    },

    async exportPdf(assessmentId: string): Promise<Blob> {
      await delay(1200);
      const report = MOCK_REPORTS.find(
        (r) => r.assessmentId === assessmentId || r.reportId === assessmentId || r.id === assessmentId
      );
      if (!report) throw notFoundError('Report', assessmentId, true);
      // Return a placeholder or PDF blob
      return new Blob([`PDF:${report.reportId}`], { type: 'application/pdf' });
    },
  },

  // ── Notifications ─────────────────────────────────────────
  notifications: {
    async list(
      params: { page?: number; pageSize?: number } = {},
    ): Promise<PaginatedEnvelope<Notification>> {
      await delay(250);
      const { page = 1, pageSize = 20 } = params;
      const sorted = [...notificationsStore].sort((a, b) =>
        b.createdAt.localeCompare(a.createdAt),
      );
      return { ...paginatedEnvelope(sorted, page, pageSize, true) };
    },

    async markRead(id: string): Promise<void> {
      await delay(150);
      const idx = notificationsStore.findIndex((n) => n.id === id);
      if (idx !== -1) notificationsStore[idx] = { ...notificationsStore[idx], isRead: true };
    },

    async markAllRead(): Promise<void> {
      await delay(200);
      for (let i = 0; i < notificationsStore.length; i++) {
        notificationsStore[i] = { ...notificationsStore[i], isRead: true };
      }
    },
  },

  // ── Settings ──────────────────────────────────────────────
  settings: {
    async get(): Promise<ApiEnvelope<typeof settingsStore>> {
      await delay(200);
      return envelope(settingsStore);
    },

    async update(params: UpdateSettingsParams): Promise<ApiEnvelope<typeof settingsStore>> {
      await delay(400);
      settingsStore = { ...settingsStore, ...params };
      return envelope(settingsStore);
    },
  },

  // ── Dashboard ─────────────────────────────────────────────
  dashboard: {
    async getSummary(): Promise<ApiEnvelope<DashboardSummary>> {
      await delay(250);
      return envelope({
        totalAssessments: assessmentsStore.length,
        assetsDiscovered: assetsStore.length,
        vulnerabilitiesFound: findingsStore.length,
        highRiskFindings: findingsStore.filter((f) => f.severity === 'critical' || f.severity === 'high').length,
        postureScore: MOCK_DASHBOARD_STATS.securityPostureScore,
        postureScoreReason: null,
      });
    },

    async getSeverityDistribution(): Promise<ApiEnvelope<SeverityDistribution>> {
      await delay(200);
      return envelope({
        critical: findingsStore.filter((f) => f.severity === 'critical').length,
        high: findingsStore.filter((f) => f.severity === 'high').length,
        medium: findingsStore.filter((f) => f.severity === 'medium').length,
        low: findingsStore.filter((f) => f.severity === 'low').length,
        informational: findingsStore.filter((f) => f.severity === 'informational').length,
      });
    },

    async getRecentAssessments(limit = 5): Promise<ApiEnvelope<RecentAssessmentItem[]>> {
      await delay(250);
      const items: RecentAssessmentItem[] = assessmentsStore.slice(0, limit).map((a) => ({
        id: a.id,
        target: a.targetUrl,
        date: a.startedAt || new Date().toISOString(),
        findingsCount: a.findingsCount,
        highestSeverity: a.highestSeverity,
        status: a.status,
      }));
      return envelope(items);
    },

    async getRemediationProgress(): Promise<ApiEnvelope<RemediationProgress>> {
      await delay(200);
      const open = findingsStore.filter((f) => f.status === 'open' || f.status === 'in_progress' || f.status === 'in_review').length;
      const resolved = findingsStore.filter((f) => f.status === 'resolved' || f.status === 'remediated').length;
      const acceptedRisk = findingsStore.filter((f) => f.status === 'accepted').length;
      return envelope({
        open,
        resolved,
        acceptedRisk,
        total: open + resolved + acceptedRisk,
      });
    },

    async getStats(): Promise<ApiEnvelope<DashboardStats>> {
      await delay(450);
      // Reflect live active scan count
      const liveA = getLiveAssessment();
      const activeScans = liveA.status === 'running' ? 1 : 0;
      return envelope({ ...MOCK_DASHBOARD_STATS, activeScans });
    },
  },

  targets: {
    async getLabScopes(): Promise<ApiEnvelope<string[]>> {
      return envelope(['demo.example.com', 'lab.reconshield.local', '*.reconshield.local', 'localhost', '127.0.0.1']);
    },
  },
};

// Export toggle for test scenarios
export function setSimulateFail(fail: boolean) {
  simulateFail = fail;
}
