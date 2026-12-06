/**
 * src/api/client.ts
 *
 * Real typed ReconShield HTTP client — one typed function per endpoint.
 * Every response is validated through Zod at runtime at the boundary.
 *
 * Requirements enforced:
 * - Base URL from env: import.meta.env.VITE_API_BASE_URL (defaults to /api/v1 or local dev host)
 * - credentials: 'include' for secure cookie transport (access_token, csrf_token)
 * - CSRF double-submit header (X-CSRF-Token) attached to mutating requests
 * - Configurable request timeouts via AbortController
 * - Error categorization: 401, 403, 404, 409, 422, 429 (with Retry-After), 500+
 * - Sanitized user-facing error messages (never leak raw backend traces or secrets)
 */
import { z } from 'zod';
import {
  ApiError,
  API_ERROR_CODES,
  networkError,
  notFoundError,
} from './errors';
import type { FieldError } from './errors';
import {
  UserSchema,
  AssessmentSchema,
  FindingSchema,
  AssetSchema,
  ReportSchema,
  NotificationSchema,
  SettingsSchema,
  DashboardStatsSchema,
  DashboardSummarySchema,
  SeverityDistributionSchema,
  RecentAssessmentItemSchema,
  RemediationProgressSchema,
  LoginResponseDataSchema,
  type ApiEnvelope,
  type PaginatedEnvelope,
  type AssessmentListParams,
  type FindingListParams,
  type AssetListParams,
  type CreateAssessmentParams,
  type UpdateFindingStatusParams,
  type LoginParams,
  type LoginResponseData,
  type UpdateSettingsParams,
  type User,
  type Assessment,
  type Finding,
  type Asset,
  type Report,
  type Notification,
  type Settings,
  type DashboardStats,
  type DashboardSummary,
  type SeverityDistribution,
  type RecentAssessmentItem,
  type RemediationProgress,
} from './schemas';

// ─────────────────────────────────────────────────────────────
// Configuration & Token State
// ─────────────────────────────────────────────────────────────

export const BASE_URL = (
  import.meta.env.PROD
    ? '/api/v1'
    : (import.meta.env.VITE_API_BASE_URL || '/api/v1')
).replace(/\/$/, '');

const TOKEN_KEY = 'rs_token';
const CSRF_KEY = 'rs_csrf_token';

let inMemoryToken: string | null = null;
let inMemoryCsrfToken: string | null = null;

export function getToken(): string | null {
  if (inMemoryToken) return inMemoryToken;
  try {
    return sessionStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}

export function setToken(token: string): void {
  inMemoryToken = token;
  try {
    sessionStorage.setItem(TOKEN_KEY, token);
  } catch {
    // Storage access restricted
  }
}

export function getCsrfToken(): string | null {
  // 1. Double-submit cookie verification: check document.cookie
  if (typeof document !== 'undefined') {
    const match = document.cookie.match(/(?:^|;\s*)csrf_token=([^;]+)/);
    if (match && match[1]) {
      return decodeURIComponent(match[1]);
    }
  }
  // 2. In-memory or session storage fallback
  if (inMemoryCsrfToken) return inMemoryCsrfToken;
  try {
    return sessionStorage.getItem(CSRF_KEY);
  } catch {
    return null;
  }
}

export function setCsrfToken(token: string): void {
  inMemoryCsrfToken = token;
  try {
    sessionStorage.setItem(CSRF_KEY, token);
  } catch {
    // Storage access restricted
  }
}

export function clearTokens(): void {
  inMemoryToken = null;
  inMemoryCsrfToken = null;
  try {
    sessionStorage.removeItem(TOKEN_KEY);
    sessionStorage.removeItem(CSRF_KEY);
  } catch {
    // Storage access restricted
  }
}

/** Construct standard headers including Bearer authorization and double-submit CSRF */
function buildHeaders(method: string, extra?: Record<string, string>): Headers {
  const headers = new Headers({
    'Content-Type': 'application/json',
    Accept: 'application/json',
    ...extra,
  });

  const token = getToken();
  if (token) {
    headers.set('Authorization', `Bearer ${token}`);
  }

  // Double-submit CSRF header for state-changing HTTP methods
  const mutatingMethods = ['POST', 'PUT', 'PATCH', 'DELETE'];
  if (mutatingMethods.includes(method.toUpperCase())) {
    const csrfToken = getCsrfToken();
    if (csrfToken) {
      headers.set('X-CSRF-Token', csrfToken);
    }
  }

  return headers;
}

function buildUrl(path: string, params?: Record<string, unknown>): string {
  const base = BASE_URL.startsWith('http') ? BASE_URL : `${window.location.origin}${BASE_URL}`;
  const url = new URL(`${base}${path}`);
  if (params) {
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== '') {
        url.searchParams.set(k, String(v));
      }
    });
  }
  return url.toString();
}

// Global timeout constant (15 seconds default)
export const DEFAULT_REQUEST_TIMEOUT_MS = 15000;

/** Dispatch a global event for telemetry, logging, or notifications */
export function dispatchGlobalApiError(error: ApiError): void {
  if (typeof window !== 'undefined') {
    window.dispatchEvent(
      new CustomEvent('api:error', {
        detail: {
          error,
          code: error.code,
          message: error.message,
          statusCode: error.statusCode,
          requestId: error.requestId,
        },
      }),
    );
  }
}

/** Helper to construct an AbortController with an automatic timeout */
function createTimeoutController(timeoutMs: number = DEFAULT_REQUEST_TIMEOUT_MS): {
  controller: AbortController;
  cleanup: () => void;
  timedOut: { current: boolean };
} {
  const controller = new AbortController();
  const timedOut = { current: false };
  const timer = setTimeout(() => {
    timedOut.current = true;
    controller.abort();
  }, timeoutMs);

  return {
    controller,
    cleanup: () => clearTimeout(timer),
    timedOut,
  };
}

/** Parse the backend's standard error body and throw a sanitized typed ApiError */
async function handleErrorResponse(res: Response): Promise<never> {
  let body: Record<string, unknown> = {};
  try {
    body = await res.json();
  } catch {
    // Non-JSON response
  }

  const message =
    (body.message as string | undefined) ??
    (body.detail as string | undefined) ??
    (body.error as string | undefined) ??
    res.statusText ??
    'An unexpected error occurred';

  const requestId = res.headers.get('x-request-id') ?? (body.requestId as string | undefined) ?? undefined;
  const fieldErrors = (body.fieldErrors as FieldError[] | undefined) ?? undefined;
  const retryAfterHeader = res.headers.get('retry-after') || res.headers.get('Retry-After');
  const retryAfter = retryAfterHeader ? parseInt(retryAfterHeader, 10) : undefined;

  let apiError: ApiError;

  if (res.status === 401) {
    if (typeof window !== 'undefined') {
      window.dispatchEvent(
        new CustomEvent('auth:unauthorized', {
          detail: { message: 'Session expired. Please sign in again.' },
        }),
      );
    }
    clearTokens();
    apiError = new ApiError({
      message: message || 'Session expired. Please sign in again.',
      code: API_ERROR_CODES.UNAUTHORIZED,
      statusCode: 401,
      requestId,
    });
  } else if (res.status === 403) {
    if (typeof window !== 'undefined') {
      window.dispatchEvent(
        new CustomEvent('auth:forbidden', {
          detail: { message: message || 'You do not have permission to perform this action.' },
        }),
      );
    }
    apiError = new ApiError({
      message: message || 'You do not have permission to perform this action.',
      code: API_ERROR_CODES.FORBIDDEN,
      statusCode: 403,
      requestId,
    });
  } else if (res.status === 404) {
    apiError = new ApiError({ message, code: API_ERROR_CODES.NOT_FOUND, statusCode: 404, requestId });
  } else if (res.status === 409) {
    apiError = new ApiError({ message, code: API_ERROR_CODES.CONFLICT, statusCode: 409, requestId });
  } else if (res.status === 422) {
    apiError = new ApiError({
      message,
      code: API_ERROR_CODES.VALIDATION_ERROR,
      statusCode: 422,
      fieldErrors,
      requestId,
    });
  } else if (res.status === 429) {
    apiError = new ApiError({
      message: retryAfter
        ? `Too many requests. Please wait ${retryAfter} seconds before retrying.`
        : 'Too many requests. Please slow down.',
      code: API_ERROR_CODES.RATE_LIMITED,
      statusCode: 429,
      retryAfter,
      requestId,
    });
  } else if (res.status >= 500) {
    apiError = new ApiError({
      message: 'The security assessment service encountered an unexpected error. Please retry shortly.',
      code: API_ERROR_CODES.INTERNAL_SERVER_ERROR,
      statusCode: res.status,
      requestId,
    });
  } else {
    apiError = new ApiError({ message, code: API_ERROR_CODES.UNKNOWN, statusCode: res.status });
  }

  dispatchGlobalApiError(apiError);
  throw apiError;
}

/** Core fetch wrapper — validates JSON body with schema, enforces timeouts and credentials */
async function request<T>(
  method: string,
  path: string,
  options?: {
    body?: unknown;
    params?: Record<string, unknown>;
    headers?: Record<string, string>;
    schema?: z.ZodType<T>;
    timeoutMs?: number;
  },
): Promise<ApiEnvelope<T>> {
  const url = buildUrl(path, options?.params);
  const timeoutMs = options?.timeoutMs ?? DEFAULT_REQUEST_TIMEOUT_MS;
  const { controller, cleanup, timedOut } = createTimeoutController(timeoutMs);

  let res: Response;
  try {
    res = await fetch(url, {
      method,
      headers: buildHeaders(method, options?.headers),
      body: options?.body ? JSON.stringify(options.body) : undefined,
      signal: controller.signal,
      credentials: 'include', // Includes access_token and csrf_token cookies
    });
  } catch (err: unknown) {
    cleanup();
    if (timedOut.current) {
      const timeoutErr = new ApiError({
        message: `Request timed out after ${timeoutMs}ms for ${method} ${path}`,
        code: API_ERROR_CODES.TIMEOUT,
        statusCode: 408,
      });
      dispatchGlobalApiError(timeoutErr);
      throw timeoutErr;
    }
    const netErr = networkError(err);
    dispatchGlobalApiError(netErr);
    throw netErr;
  } finally {
    cleanup();
  }

  if (!res.ok) {
    await handleErrorResponse(res);
  }

  const json = await res.json();
  const raw = json?.data !== undefined ? json.data : json;

  if (options?.schema) {
    const parsed = options.schema.safeParse(raw);
    if (!parsed.success) {
      const valErr = new ApiError({
        message: `Response validation failed for ${method} ${path}`,
        code: API_ERROR_CODES.VALIDATION_ERROR,
        cause: parsed.error,
      });
      dispatchGlobalApiError(valErr);
      throw valErr;
    }
    return { data: parsed.data, isMock: false, requestId: json?.requestId };
  }

  return { data: raw as T, isMock: false, requestId: json?.requestId };
}

/** Core paginated fetch — validates collection items at the boundary */
async function requestPaginated<T>(
  path: string,
  params: Record<string, unknown>,
  schema: z.ZodType<T>,
  options?: { timeoutMs?: number },
): Promise<PaginatedEnvelope<T>> {
  const url = buildUrl(path, params);
  const timeoutMs = options?.timeoutMs ?? DEFAULT_REQUEST_TIMEOUT_MS;
  const { controller, cleanup, timedOut } = createTimeoutController(timeoutMs);

  let res: Response;
  try {
    res = await fetch(url, {
      method: 'GET',
      headers: buildHeaders('GET'),
      signal: controller.signal,
      credentials: 'include', // Includes session cookies
    });
  } catch (err: unknown) {
    cleanup();
    if (timedOut.current) {
      const timeoutErr = new ApiError({
        message: `Request timed out after ${timeoutMs}ms for GET ${path}`,
        code: API_ERROR_CODES.TIMEOUT,
        statusCode: 408,
      });
      dispatchGlobalApiError(timeoutErr);
      throw timeoutErr;
    }
    const netErr = networkError(err);
    dispatchGlobalApiError(netErr);
    throw netErr;
  } finally {
    cleanup();
  }

  if (!res.ok) await handleErrorResponse(res);

  const json = await res.json();
  const items: T[] = [];
  for (const item of json.data ?? []) {
    const parsed = schema.safeParse(item);
    if (!parsed.success) {
      console.warn('[api] item failed boundary validation, skipping', parsed.error.issues);
      continue;
    }
    items.push(parsed.data);
  }

  return {
    data: items,
    total: json.total ?? items.length,
    page: json.page ?? 1,
    pageSize: json.pageSize ?? items.length,
    hasNextPage: json.hasNextPage ?? false,
    hasPrevPage: json.hasPrevPage ?? false,
    isMock: false,
    requestId: json.requestId,
  };
}

// ─────────────────────────────────────────────────────────────
// Authentication API Endpoints
// ─────────────────────────────────────────────────────────────

export const auth = {
  async login(params: LoginParams): Promise<ApiEnvelope<LoginResponseData>> {
    const envelope = await request<LoginResponseData>('POST', '/auth/login', {
      body: params,
      schema: LoginResponseDataSchema,
    });
    setToken(envelope.data.token);
    if (envelope.data.csrfToken) {
      setCsrfToken(envelope.data.csrfToken);
    }
    return envelope;
  },

  async logout(): Promise<void> {
    try {
      await request('POST', '/auth/logout');
    } finally {
      clearTokens();
    }
  },

  async me(): Promise<ApiEnvelope<User>> {
    return request('GET', '/auth/me', { schema: UserSchema });
  },
};

// ─────────────────────────────────────────────────────────────
// Assessments API Endpoints
// ─────────────────────────────────────────────────────────────

export const assessments = {
  async list(params: Partial<AssessmentListParams> = {}): Promise<PaginatedEnvelope<Assessment>> {
    return requestPaginated('/assessments', params as Record<string, unknown>, AssessmentSchema);
  },

  async get(id: string): Promise<ApiEnvelope<Assessment>> {
    const envelope = await request('GET', `/assessments/${id}`, { schema: AssessmentSchema });
    if (!envelope.data) throw notFoundError('Assessment', id);
    return envelope;
  },

  async create(params: CreateAssessmentParams): Promise<ApiEnvelope<Assessment>> {
    return request('POST', '/assessments', { body: params, schema: AssessmentSchema });
  },

  async start(id: string): Promise<ApiEnvelope<Assessment>> {
    return request('POST', `/assessments/${id}/start`, { schema: AssessmentSchema });
  },

  async cancel(id: string): Promise<ApiEnvelope<Assessment>> {
    return request('POST', `/assessments/${id}/cancel`, { schema: AssessmentSchema });
  },
};

// ─────────────────────────────────────────────────────────────
// Findings API Endpoints
// ─────────────────────────────────────────────────────────────

export const findings = {
  async list(params: Partial<FindingListParams> = {}): Promise<PaginatedEnvelope<Finding>> {
    return requestPaginated('/findings', params as Record<string, unknown>, FindingSchema);
  },

  async get(id: string): Promise<ApiEnvelope<Finding>> {
    const envelope = await request('GET', `/findings/${id}`, { schema: FindingSchema });
    if (!envelope.data) throw notFoundError('Finding', id);
    return envelope;
  },

  async updateStatus(
    id: string,
    params: UpdateFindingStatusParams,
  ): Promise<ApiEnvelope<Finding>> {
    return request('PATCH', `/findings/${id}/status`, { body: params, schema: FindingSchema });
  },
};

// ─────────────────────────────────────────────────────────────
// Assets API Endpoints
// ─────────────────────────────────────────────────────────────

export const assets = {
  async list(params: Partial<AssetListParams> = {}): Promise<PaginatedEnvelope<Asset>> {
    return requestPaginated('/assets', params as Record<string, unknown>, AssetSchema);
  },

  async get(id: string): Promise<ApiEnvelope<Asset>> {
    const envelope = await request('GET', `/assets/${id}`, { schema: AssetSchema });
    if (!envelope.data) throw notFoundError('Asset', id);
    return envelope;
  },
};

// ─────────────────────────────────────────────────────────────
// Reports API Endpoints
// ─────────────────────────────────────────────────────────────

export const reports = {
  async list(): Promise<ApiEnvelope<Report[]>> {
    return request('GET', '/reports', { schema: z.array(ReportSchema) });
  },

  async get(assessmentId: string): Promise<ApiEnvelope<Report>> {
    return request('GET', `/reports/${assessmentId}`, { schema: ReportSchema });
  },

  async exportCsv(assessmentId: string): Promise<Blob> {
    const url = buildUrl(`/reports/${assessmentId}/export`, { format: 'csv' });
    const { controller, cleanup, timedOut } = createTimeoutController();
    let res: Response;
    try {
      res = await fetch(url, {
        method: 'GET',
        headers: buildHeaders('GET', { Accept: 'text/csv' }),
        credentials: 'include',
        signal: controller.signal,
      });
    } catch (err) {
      cleanup();
      if (timedOut.current) {
        throw new ApiError({ message: 'CSV export timed out', code: API_ERROR_CODES.TIMEOUT, statusCode: 408 });
      }
      throw networkError(err);
    } finally {
      cleanup();
    }
    if (!res.ok) await handleErrorResponse(res);
    return res.blob();
  },

  async exportPdf(assessmentId: string): Promise<Blob> {
    const url = buildUrl(`/reports/${assessmentId}/export`, { format: 'pdf' });
    const { controller, cleanup, timedOut } = createTimeoutController();
    let res: Response;
    try {
      res = await fetch(url, {
        method: 'GET',
        headers: buildHeaders('GET', { Accept: 'application/pdf' }),
        credentials: 'include',
        signal: controller.signal,
      });
    } catch (err) {
      cleanup();
      if (timedOut.current) {
        throw new ApiError({ message: 'PDF export timed out', code: API_ERROR_CODES.TIMEOUT, statusCode: 408 });
      }
      throw networkError(err);
    } finally {
      cleanup();
    }
    if (!res.ok) await handleErrorResponse(res);
    return res.blob();
  },
};

// ─────────────────────────────────────────────────────────────
// Notifications API Endpoints
// ─────────────────────────────────────────────────────────────

export const notifications = {
  async list(params: { page?: number; pageSize?: number } = {}): Promise<PaginatedEnvelope<Notification>> {
    return requestPaginated('/notifications', params as Record<string, unknown>, NotificationSchema);
  },

  async markRead(id: string): Promise<void> {
    await request('POST', `/notifications/${id}/read`);
  },

  async markAllRead(): Promise<void> {
    await request('POST', '/notifications/read-all');
  },
};

// ─────────────────────────────────────────────────────────────
// Settings API Endpoints
// ─────────────────────────────────────────────────────────────

export const settings = {
  async get(): Promise<ApiEnvelope<Settings>> {
    return request('GET', '/settings', { schema: SettingsSchema });
  },

  async update(params: UpdateSettingsParams): Promise<ApiEnvelope<Settings>> {
    return request('PATCH', '/settings', { body: params, schema: SettingsSchema });
  },
};

// ─────────────────────────────────────────────────────────────
// Dashboard API Endpoints (The four discrete endpoints)
// ─────────────────────────────────────────────────────────────

export const dashboard = {
  async getSummary(): Promise<ApiEnvelope<DashboardSummary>> {
    return request('GET', '/dashboard/summary', { schema: DashboardSummarySchema });
  },

  async getSeverityDistribution(): Promise<ApiEnvelope<SeverityDistribution>> {
    return request('GET', '/dashboard/severity-distribution', { schema: SeverityDistributionSchema });
  },

  async getRecentAssessments(limit = 5): Promise<ApiEnvelope<RecentAssessmentItem[]>> {
    return request('GET', '/dashboard/recent-assessments', {
      params: { limit },
      schema: z.array(RecentAssessmentItemSchema),
    });
  },

  async getRemediationProgress(): Promise<ApiEnvelope<RemediationProgress>> {
    return request('GET', '/dashboard/remediation-progress', { schema: RemediationProgressSchema });
  },

  async getStats(): Promise<ApiEnvelope<DashboardStats>> {
    return request('GET', '/dashboard/stats', { schema: DashboardStatsSchema });
  },
};

// ─────────────────────────────────────────────────────────────
// Targets API Endpoints
// ─────────────────────────────────────────────────────────────

export const targets = {
  async getLabScopes(): Promise<ApiEnvelope<string[]>> {
    return request('GET', '/targets/lab-scopes', { schema: z.array(z.string()) });
  },
};

// ─────────────────────────────────────────────────────────────
// Grouped export — the full real client
// ─────────────────────────────────────────────────────────────

export const realClient = {
  auth,
  assessments,
  findings,
  assets,
  reports,
  notifications,
  settings,
  dashboard,
  targets,
};

export type ApiClient = typeof realClient;
