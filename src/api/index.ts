/**
 * src/api/index.ts
 *
 * Entry point for the entire data layer.
 *
 * When VITE_USE_MOCK=true (or when VITE_API_BASE_URL is not set) the app
 * uses the in-memory mock engine; otherwise it uses the real HTTP client.
 *
 * All consumers import from this file — never from client.ts or engine.ts
 * directly.  This keeps the mock/real switch transparent to the rest of
 * the app.
 */

export * from './schemas';
export * from './errors';
export * from '../lib/enumMappings';

import { realClient } from './client';
import { mockClient } from './mock/engine';

export { realClient } from './client';
export { mockClient } from './mock/engine';
export { getToken, setToken, clearTokens, getCsrfToken, setCsrfToken, BASE_URL } from './client';

/**
 * Explicitly labeled Mock Mode flag.
 * OFF by default. Strictly NEVER active in production builds.
 * Can only be active in non-production builds when VITE_USE_MOCK is explicitly set to 'true'.
 */
export const IS_MOCK_MODE: boolean =
  !import.meta.env.PROD && import.meta.env.VITE_USE_MOCK === 'true';

export const isMockMode = IS_MOCK_MODE;
export const MOCK_MODE_LABEL = IS_MOCK_MODE
  ? '[MOCK MODE ACTIVE - DEV ONLY]'
  : '[LIVE API ACTIVE]';

/** The active API client — real HTTP by default, mock engine only when explicitly turned on in development */
export const api = IS_MOCK_MODE ? mockClient : realClient;

// ─────────────────────────────────────────────────────────────
// Named convenience re-exports so pages can do:
//   import { getAssessments } from '@/api'
// These are thin wrappers kept for backward-compatibility with
// existing pages that call the old flat functions.
// ─────────────────────────────────────────────────────────────

export const getAssessments = (page = 1, pageSize = 20) =>
  api.assessments.list({ page, pageSize });

export const getAssessmentById = (id: string) => api.assessments.get(id);

export const createAssessment = (params: Parameters<typeof api.assessments.create>[0]) =>
  api.assessments.create(params);

export const startAssessment = (id: string) => api.assessments.start(id);

export const cancelAssessment = (id: string) => api.assessments.cancel(id);

export const getFindings = (params?: Parameters<typeof api.findings.list>[0]) =>
  api.findings.list(params);

export const getFindingById = (id: string) => api.findings.get(id);

export const updateFindingStatus = (
  id: string,
  params: Parameters<typeof api.findings.updateStatus>[1],
) => api.findings.updateStatus(id, params);

/** @deprecated Use getFindings instead */
export const getVulnerabilities = (
  page = 1,
  pageSize = 20,
  assessmentId?: string,
) => api.findings.list({ page, pageSize, assessmentId });

/** @deprecated Use getFindingById instead */
export const getVulnerabilityById = (id: string) => api.findings.get(id);

export const getAssets = (page = 1, pageSize = 20) => api.assets.list({ page, pageSize });

export const getAssetById = (id: string) => api.assets.get(id);

export const getDashboardStats = () => api.dashboard.getStats();

export const getCurrentUser = () => api.auth.me();

export const login = (params: Parameters<typeof api.auth.login>[0]) => api.auth.login(params);

export const logout = () => api.auth.logout();

export const getNotifications = (page = 1, pageSize = 20) =>
  api.notifications.list({ page, pageSize });

export const getReport = (assessmentId: string) => api.reports.get(assessmentId);
export const listReports = () => api.reports.list();

export const getSettings = () => api.settings.get();

export const updateSettings = (params: Parameters<typeof api.settings.update>[0]) =>
  api.settings.update(params);

// ─────────────────────────────────────────────────────────────
// Legacy type shims — src/types was the old home; keep imports
// that still reference the old shape working
// ─────────────────────────────────────────────────────────────
export type {
  User,
  Assessment,
  AssessmentStep,
  Finding,
  Asset,
  Report,
  Notification,
  Settings,
  DashboardStats,
  ScanProfile,
  Severity,
  AssessmentStatus,
  FindingStatus,
  Verification,
  StepState,
  AssetType,
  AssetScope,
  AssetStatus,
  ApiEnvelope,
  PaginatedEnvelope,
  AssessmentListParams,
  FindingListParams,
  AssetListParams,
  CreateAssessmentParams,
  UpdateFindingStatusParams,
  LoginParams,
  UpdateSettingsParams,
} from './schemas';
