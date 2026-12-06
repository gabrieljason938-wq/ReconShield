/**
 * src/api/schemas.ts
 *
 * Canonical Zod schemas for every domain model.
 * All TypeScript types are inferred from schemas — no duplication.
 * These are the single source of truth used by both the HTTP client
 * (runtime validation) and the mock engine.
 */
import { z } from 'zod';

// ─────────────────────────────────────────────────────────────
// Primitive / shared enums
// ─────────────────────────────────────────────────────────────

export const SeveritySchema = z.enum([
  'critical',
  'high',
  'medium',
  'low',
  'informational',
  'passed',
]);
export type Severity = z.infer<typeof SeveritySchema>;

export const AssessmentStatusSchema = z.enum([
  'draft',
  'queued',
  'running',
  'completed',
  'failed',
  'cancelled',
]);
export type AssessmentStatus = z.infer<typeof AssessmentStatusSchema>;

export const FindingStatusSchema = z.enum([
  'open',
  'in_review',
  'in_progress',
  'remediated',
  'resolved',
  'accepted',
  'false_positive',
]);
export type FindingStatus = z.infer<typeof FindingStatusSchema>;

export const VerificationSchema = z.enum([
  'confirmed',
  'potential_match',
  'unverified',
]);
export type Verification = z.infer<typeof VerificationSchema>;

export const StepStateSchema = z.enum([
  'pending',
  'in_progress',
  'completed',
  'failed',
  'skipped',
]);
export type StepState = z.infer<typeof StepStateSchema>;

export const AssetTypeSchema = z.enum([
  'domain',
  'subdomain',
  'ip',
  'api_endpoint',
  'url',
  'cloud_resource',
]);
export type AssetType = z.infer<typeof AssetTypeSchema>;

export const AssetScopeSchema = z.enum(['in_scope', 'requires_authorization']);
export type AssetScope = z.infer<typeof AssetScopeSchema>;

export const AssetStatusSchema = z.enum(['active', 'inactive', 'unknown']);
export type AssetStatus = z.infer<typeof AssetStatusSchema>;

export const ScanProfileSchema = z.enum([
  'surface',
  'standard',
  'deep',
  'api_only',
  'basic',
  'extended',
  'BASIC',
  'EXTENDED_LAB',
]);
export type ScanProfile = z.infer<typeof ScanProfileSchema>;

export const UserRoleSchema = z.enum([
  'admin',
  'security_assessor',
  'viewer',
  'report_consumer',
]);
export type UserRole = z.infer<typeof UserRoleSchema>;

export const NotificationTypeSchema = z.enum([
  'assessment_complete',
  'assessment_failed',
  'finding_added',
  'finding_updated',
  'report_ready',
  'system',
]);
export type NotificationType = z.infer<typeof NotificationTypeSchema>;

export const ReportFormatSchema = z.enum(['pdf', 'csv', 'json']);
export type ReportFormat = z.infer<typeof ReportFormatSchema>;

// ─────────────────────────────────────────────────────────────
// User
// ─────────────────────────────────────────────────────────────

export const UserSchema = z.object({
  id: z.string(),
  name: z.string(),
  email: z.string(),
  role: UserRoleSchema,
  avatarInitials: z.string().default('RS'),
  organizationName: z.string().optional().nullable(),
  createdAt: z.union([z.string(), z.date()]).optional().nullable(),
  lastLoginAt: z.union([z.string(), z.date()]).optional().nullable(),
  isActive: z.boolean().optional(),
});
export type User = z.infer<typeof UserSchema>;

export const LoginResponseDataSchema = z.object({
  user: UserSchema,
  token: z.string(),
  csrfToken: z.string().optional().nullable(),
});
export type LoginResponseData = z.infer<typeof LoginResponseDataSchema>;

// ─────────────────────────────────────────────────────────────
// Assessment Step
// ─────────────────────────────────────────────────────────────

export const AssessmentStepSchema = z.object({
  key: z.string(),
  label: z.string(),
  state: StepStateSchema,
  message: z.string().nullable().optional(),
  startedAt: z.iso.datetime({ offset: true }).nullable().optional(),
  completedAt: z.iso.datetime({ offset: true }).nullable().optional(),
  durationSeconds: z.number().int().nonnegative().nullable().optional(),
});
export type AssessmentStep = z.infer<typeof AssessmentStepSchema>;

// ─────────────────────────────────────────────────────────────
// Assessment
// ─────────────────────────────────────────────────────────────

export const AssessmentSchema = z.object({
  id: z.string(),
  reportId: z.string(),
  targetUrl: z.string(),
  profile: ScanProfileSchema,
  status: AssessmentStatusSchema,
  startedAt: z.iso.datetime({ offset: true }).nullable().optional(),
  finishedAt: z.iso.datetime({ offset: true }).nullable().optional(),
  progress: z.number().min(0).max(100),
  steps: z.array(AssessmentStepSchema),
  highestSeverity: SeveritySchema.nullable(),
  findingsCount: z.number().int().nonnegative(),
  criticalCount: z.number().int().nonnegative(),
  highCount: z.number().int().nonnegative(),
  mediumCount: z.number().int().nonnegative(),
  lowCount: z.number().int().nonnegative(),
  informationalCount: z.number().int().nonnegative(),
  assetsDiscovered: z.number().int().nonnegative(),
  initiatedBy: z.string(),
  notes: z.string().nullable().optional(),
  errorMessage: z.string().nullable().optional(),
});
export type Assessment = z.infer<typeof AssessmentSchema>;

// ─────────────────────────────────────────────────────────────
// Finding (formerly Vulnerability)
// ─────────────────────────────────────────────────────────────

export const FindingSchema = z.object({
  id: z.string(),
  assessmentId: z.string(),
  assetId: z.string().optional().nullable(),
  title: z.string(),
  severity: SeveritySchema,
  status: FindingStatusSchema,
  verification: VerificationSchema,
  confidence: z.string().optional().nullable(),
  endpoint: z.string().optional().nullable(),
  evidence: z.string().optional().nullable(),
  impact: z.string().optional().nullable(),
  recommendation: z.string().optional().nullable(),
  detectionMethod: z.string().optional().nullable(),
  cve: z.string().optional().nullable(),
  cvss: z.number().min(0).max(10).optional().nullable(),
  remediation: z.array(z.string()).optional().default([]),
  notes: z.string().optional().nullable(),
  assignedTo: z.string().optional().nullable(),
  resolvedAt: z.iso.datetime({ offset: true }).optional().nullable(),
  detectedAt: z.iso.datetime({ offset: true }),
  updatedAt: z.iso.datetime({ offset: true }),
  references: z.array(z.string()).optional(),
  vulnerabilityReferences: z.array(z.string()).optional(),
  tags: z.array(z.string()).optional(),
});
export type Finding = z.infer<typeof FindingSchema>;

// ─────────────────────────────────────────────────────────────
// Asset
// ─────────────────────────────────────────────────────────────

export const AssetSchema = z.object({
  id: z.string(),
  hostname: z.string(),
  ip: z.string().optional().nullable(),
  type: AssetTypeSchema,
  service: z.string().optional().nullable(),
  version: z.string().optional().nullable(),
  findingsCount: z.number().int().nonnegative().optional().default(0),
  lastAssessedAt: z.iso.datetime({ offset: true }).optional().nullable(),
  status: AssetStatusSchema.optional().default('active'),
  scope: AssetScopeSchema.optional().default('in_scope'),
  ports: z.array(z.number().int()).optional(),
  technologies: z.array(z.string()).optional(),
  services: z.array(z.any()).optional(),
  riskScore: z.number().min(0).max(100).optional().nullable(),
  asn: z.string().optional().nullable(),
  reverseDns: z.string().optional().nullable(),
  firstDiscoveredAt: z.string().optional().nullable(),
  scopeToken: z.string().optional().nullable(),
});
export type Asset = z.infer<typeof AssetSchema>;

// ─────────────────────────────────────────────────────────────
// Report
// ─────────────────────────────────────────────────────────────

export const ReportSchema = z.object({
  id: z.string(),
  assessmentId: z.string(),
  reportId: z.string(),
  generatedAt: z.iso.datetime({ offset: true }),
  generatedBy: z.string(),
  summary: z.string().optional().nullable(),
  findingsCount: z.number().int().nonnegative(),
  criticalCount: z.number().int().nonnegative(),
  highCount: z.number().int().nonnegative(),
  mediumCount: z.number().int().nonnegative(),
  lowCount: z.number().int().nonnegative(),
  informationalCount: z.number().int().nonnegative(),
  targetUrl: z.string(),
  profile: ScanProfileSchema,
  formats: z.array(ReportFormatSchema),
  downloadUrl: z.string().optional().nullable(),
  snapshot: z.record(z.string(), z.any()).optional().nullable(),
});
export type Report = z.infer<typeof ReportSchema>;

// ─────────────────────────────────────────────────────────────
// Notification
// ─────────────────────────────────────────────────────────────

export const NotificationSchema = z.object({
  id: z.string(),
  type: NotificationTypeSchema,
  title: z.string(),
  message: z.string(),
  isRead: z.boolean(),
  createdAt: z.iso.datetime({ offset: true }),
  resourceId: z.string().optional(),
  resourceType: z.string().optional(),
});
export type Notification = z.infer<typeof NotificationSchema>;

// ─────────────────────────────────────────────────────────────
// Settings
// ─────────────────────────────────────────────────────────────

export const SettingsSchema = z.object({
  userId: z.string(),
  notificationsEmail: z.boolean(),
  notificationsBrowser: z.boolean(),
  alertOnCritical: z.boolean(),
  alertOnHigh: z.boolean(),
  defaultScanProfile: ScanProfileSchema,
  reportFormat: ReportFormatSchema,
  timezone: z.string(),
  organizationName: z.string().optional(),
  apiKey: z.string().optional(),
});
export type Settings = z.infer<typeof SettingsSchema>;

// ─────────────────────────────────────────────────────────────
// Dashboard Models (the four /api/dashboard endpoints)
// ─────────────────────────────────────────────────────────────

export const DashboardSummarySchema = z.object({
  totalAssessments: z.number().int().nonnegative().default(0),
  assetsDiscovered: z.number().int().nonnegative().default(0),
  vulnerabilitiesFound: z.number().int().nonnegative().default(0),
  highRiskFindings: z.number().int().nonnegative().default(0),
  postureScore: z.number().int().min(0).max(100).nullable().optional(),
  postureScoreReason: z.string().nullable().optional(),
});
export type DashboardSummary = z.infer<typeof DashboardSummarySchema>;

export const SeverityDistributionSchema = z.object({
  critical: z.number().int().nonnegative().default(0),
  high: z.number().int().nonnegative().default(0),
  medium: z.number().int().nonnegative().default(0),
  low: z.number().int().nonnegative().default(0),
  informational: z.number().int().nonnegative().default(0),
});
export type SeverityDistribution = z.infer<typeof SeverityDistributionSchema>;

export const RecentAssessmentItemSchema = z.object({
  id: z.string(),
  target: z.string(),
  date: z.union([z.string(), z.date()]),
  findingsCount: z.number().int().nonnegative().default(0),
  highestSeverity: z.string().nullable().optional(),
  status: z.string(),
});
export type RecentAssessmentItem = z.infer<typeof RecentAssessmentItemSchema>;

export const RemediationProgressSchema = z.object({
  open: z.number().int().nonnegative().default(0),
  resolved: z.number().int().nonnegative().default(0),
  acceptedRisk: z.number().int().nonnegative().default(0),
  total: z.number().int().nonnegative().default(0),
});
export type RemediationProgress = z.infer<typeof RemediationProgressSchema>;

// ─────────────────────────────────────────────────────────────
// Dashboard Stats (derived aggregate — not a stored entity)
// ─────────────────────────────────────────────────────────────

export const DashboardStatsSchema = z.object({
  totalAssessments: z.number().int(),
  assetsDiscovered: z.number().int(),
  findingsCount: z.number().int(),
  highRiskFindings: z.number().int(),
  securityPostureScore: z.number().min(0).max(100),
  postureLabel: z.string(),
  postureRank: z.string(),
  newAssessmentsThisMonth: z.number().int(),
  newAssetsThisMonth: z.number().int(),
  activeScans: z.number().int(),
  distribution: z.object({
    critical: z.number().int(),
    high: z.number().int(),
    medium: z.number().int(),
    low: z.number().int(),
    informational: z.number().int(),
  }),
  recentActivity: z.array(
    z.object({
      id: z.string(),
      type: z.string(),
      message: z.string(),
      timestamp: z.iso.datetime({ offset: true }),
    }),
  ),
});
export type DashboardStats = z.infer<typeof DashboardStatsSchema>;

// ─────────────────────────────────────────────────────────────
// Request / filter types
// ─────────────────────────────────────────────────────────────

export const PaginationParamsSchema = z.object({
  page: z.number().int().positive().default(1),
  pageSize: z.number().int().positive().max(100).default(20),
});
export type PaginationParams = z.infer<typeof PaginationParamsSchema>;

export const AssessmentListParamsSchema = PaginationParamsSchema.extend({
  status: AssessmentStatusSchema.optional(),
  sortBy: z.enum(['startedAt', 'reportId', 'status', 'findingsCount']).optional(),
  sortDir: z.enum(['asc', 'desc']).optional(),
  search: z.string().optional(),
});
export type AssessmentListParams = z.infer<typeof AssessmentListParamsSchema>;

export const FindingListParamsSchema = PaginationParamsSchema.extend({
  assessmentId: z.string().optional(),
  assetId: z.string().optional(),
  severity: SeveritySchema.optional(),
  status: FindingStatusSchema.optional(),
  verification: VerificationSchema.optional(),
  sortBy: z.enum(['detectedAt', 'date', 'severity', 'status', 'title', 'cvss', 'riskScore']).optional(),
  sortDir: z.enum(['asc', 'desc']).optional(),
  search: z.string().optional(),
});
export type FindingListParams = z.infer<typeof FindingListParamsSchema>;

export const AssetListParamsSchema = PaginationParamsSchema.extend({
  type: AssetTypeSchema.optional(),
  scope: AssetScopeSchema.optional(),
  status: AssetStatusSchema.optional(),
  search: z.string().optional(),
  sortBy: z.enum(['hostname', 'findingsCount', 'lastAssessedAt', 'riskScore']).optional(),
  sortDir: z.enum(['asc', 'desc']).optional(),
});
export type AssetListParams = z.infer<typeof AssetListParamsSchema>;

export const CreateAssessmentParamsSchema = z.object({
  targetUrl: z.url('Must be a valid URL (e.g. https://example.com)'),
  profile: ScanProfileSchema.default('standard'),
  authorized: z.boolean().default(true).optional(),
  notes: z.string().optional(),
  enableSSLCheck: z.boolean().default(true).optional(),
  enableSslCheck: z.boolean().default(true).optional(),
  enablePortScan: z.boolean().default(true).optional(),
  enableHeaderAnalysis: z.boolean().default(true).optional(),
});
export type CreateAssessmentParams = z.infer<typeof CreateAssessmentParamsSchema>;

export const UpdateFindingStatusParamsSchema = z.object({
  status: FindingStatusSchema,
  notes: z.string().optional(),
});
export type UpdateFindingStatusParams = z.infer<typeof UpdateFindingStatusParamsSchema>;

export const LoginParamsSchema = z.object({
  email: z.email('Enter a valid email address'),
  password: z.string().min(8, 'Password must be at least 8 characters'),
});
export type LoginParams = z.infer<typeof LoginParamsSchema>;

export const UpdateSettingsParamsSchema = SettingsSchema.omit({ userId: true }).partial();
export type UpdateSettingsParams = z.infer<typeof UpdateSettingsParamsSchema>;

// ─────────────────────────────────────────────────────────────
// API response envelopes
// ─────────────────────────────────────────────────────────────

export interface ApiEnvelope<T> {
  data: T;
  isMock: boolean;
  requestId?: string;
}

export interface PaginatedEnvelope<T> {
  data: T[];
  total: number;
  page: number;
  pageSize: number;
  hasNextPage: boolean;
  hasPrevPage: boolean;
  isMock: boolean;
  requestId?: string;
}

export function paginatedEnvelope<T>(
  allItems: T[],
  page: number,
  pageSize: number,
  isMock = true,
): PaginatedEnvelope<T> {
  const start = (page - 1) * pageSize;
  const data = allItems.slice(start, start + pageSize);
  return {
    data,
    total: allItems.length,
    page,
    pageSize,
    hasNextPage: start + pageSize < allItems.length,
    hasPrevPage: page > 1,
    isMock,
  };
}

// ─────────────────────────────────────────────────────────────
// Legacy aliases — keep pages that import from src/types working
// ─────────────────────────────────────────────────────────────

/** @deprecated Use Assessment from src/api/schemas instead */
export type LegacyAssessment = Assessment;
/** @deprecated Use Finding from src/api/schemas instead */
export type Vulnerability = Finding;
