/**
 * src/lib/enumMappings.ts
 *
 * Single Source of Truth for mapping between backend enums and frontend display values.
 * Guarantees that labels, badge colors, icons, and display text never drift between
 * backend database representations (CRITICAL/HIGH/MEDIUM/LOW/INFO, QUEUED/RUNNING/etc.)
 * and frontend UI presentation layers.
 */

import * as React from 'react';
import {
  XCircle,
  ShieldAlert,
  AlertTriangle,
  Info,
  CheckCircle2,
  Loader2,
  Clock,
  Ban,
  ShieldCheck,
  UserCheck,
  Eye,
} from 'lucide-react';

// =============================================================================
// 1. Severity Enum & Visual Config
// =============================================================================

export type BackendSeverity =
  | 'CRITICAL'
  | 'HIGH'
  | 'MEDIUM'
  | 'LOW'
  | 'INFO'
  | 'INFORMATIONAL'
  | 'PASSED';

export type FrontendSeverity =
  | 'critical'
  | 'high'
  | 'medium'
  | 'low'
  | 'informational'
  | 'passed';

export interface SeverityVisualConfig {
  key: FrontendSeverity;
  label: string;
  Icon: React.ElementType;
  className: string;
  badgeClass: string;
}

export const SEVERITY_CONFIG_MAP: Record<FrontendSeverity, SeverityVisualConfig> = {
  critical: {
    key: 'critical',
    label: 'Critical',
    Icon: XCircle,
    className: 'bg-[#FEE2E2] text-[#991B1B] border-[#FECACA]',
    badgeClass: 'bg-[#FEE2E2] text-[#991B1B] border-[#FECACA]',
  },
  high: {
    key: 'high',
    label: 'High',
    Icon: ShieldAlert,
    className: 'bg-[#FEE2E2] text-[#CF1919] border-[#FECACA]',
    badgeClass: 'bg-[#FEE2E2] text-[#CF1919] border-[#FECACA]',
  },
  medium: {
    key: 'medium',
    label: 'Medium',
    Icon: AlertTriangle,
    className: 'bg-[#FEF3C7] text-[#B45309] border-[#FDE68A]',
    badgeClass: 'bg-[#FEF3C7] text-[#B45309] border-[#FDE68A]',
  },
  low: {
    key: 'low',
    label: 'Low',
    Icon: Info,
    className: 'bg-[#DBEAFE] text-[#205EE6] border-[#BFDBFE]',
    badgeClass: 'bg-[#DBEAFE] text-[#205EE6] border-[#BFDBFE]',
  },
  informational: {
    key: 'informational',
    label: 'Informational',
    Icon: Info,
    className: 'bg-[#F1F5F9] text-[#617188] border-[#E2E8F0]',
    badgeClass: 'bg-[#F1F5F9] text-[#617188] border-[#E2E8F0]',
  },
  passed: {
    key: 'passed',
    label: 'Passed',
    Icon: CheckCircle2,
    className: 'bg-[#DDF4E5] text-[#26734D] border-[#B3EDC9]',
    badgeClass: 'bg-[#DDF4E5] text-[#26734D] border-[#B3EDC9]',
  },
};

/** Normalize any raw backend or frontend severity string to canonical FrontendSeverity */
export function normalizeSeverity(raw?: string | null): FrontendSeverity {
  if (!raw) return 'informational';
  const clean = raw.trim().toLowerCase();
  if (clean === 'critical') return 'critical';
  if (clean === 'high') return 'high';
  if (clean === 'medium') return 'medium';
  if (clean === 'low') return 'low';
  if (clean === 'passed') return 'passed';
  if (clean === 'info' || clean === 'informational') return 'informational';
  return 'informational';
}

/** Get full visual config for any severity representation */
export function getSeverityConfig(raw?: string | null): SeverityVisualConfig {
  const norm = normalizeSeverity(raw);
  return SEVERITY_CONFIG_MAP[norm] || SEVERITY_CONFIG_MAP.informational;
}

// =============================================================================
// 2. Assessment & Job Status Enum & Visual Config
// =============================================================================

export type BackendAssessmentStatus =
  | 'DRAFT'
  | 'QUEUED'
  | 'RUNNING'
  | 'COMPLETED'
  | 'FAILED'
  | 'CANCELLED';

export type FrontendAssessmentStatus =
  | 'completed'
  | 'running'
  | 'queued'
  | 'failed'
  | 'cancelled'
  | 'draft';

export interface StatusVisualConfig {
  key: FrontendAssessmentStatus;
  label: string;
  Icon: React.ElementType;
  className: string;
  badgeClass: string;
  animated?: boolean;
}

export const STATUS_CONFIG_MAP: Record<FrontendAssessmentStatus, StatusVisualConfig> = {
  completed: {
    key: 'completed',
    label: 'Completed',
    Icon: CheckCircle2,
    className: 'bg-[#B3EDC9] text-[#1B5238] border-[#86EFAC]',
    badgeClass: 'bg-[#B3EDC9] text-[#1B5238] border-[#86EFAC]',
  },
  running: {
    key: 'running',
    label: 'Running',
    Icon: Loader2,
    className: 'bg-[#26734D] text-white border-[#1B5238] shadow-xs',
    badgeClass: 'bg-[#26734D] text-white border-[#1B5238] shadow-xs',
    animated: true,
  },
  queued: {
    key: 'queued',
    label: 'Queued',
    Icon: Clock,
    className: 'bg-[#DFEBE1] text-[#3F4942] border-[#BFC9C0]',
    badgeClass: 'bg-[#DFEBE1] text-[#3F4942] border-[#BFC9C0]',
  },
  failed: {
    key: 'failed',
    label: 'Failed',
    Icon: XCircle,
    className: 'bg-[#FFDAD6] text-[#93000A] border-[#FFB4AB]',
    badgeClass: 'bg-[#FFDAD6] text-[#93000A] border-[#FFB4AB]',
  },
  draft: {
    key: 'draft',
    label: 'Draft',
    Icon: Clock,
    className: 'bg-[#DFEBE1] text-[#3F4942] border-[#BFC9C0]',
    badgeClass: 'bg-[#DFEBE1] text-[#3F4942] border-[#BFC9C0]',
  },
  cancelled: {
    key: 'cancelled',
    label: 'Cancelled',
    Icon: Ban,
    className: 'bg-[#FEF3C7] text-[#92400E] border-[#FDE68A]',
    badgeClass: 'bg-[#FEF3C7] text-[#92400E] border-[#FDE68A]',
  },
};

/** Normalize any raw backend or frontend assessment status */
export function normalizeAssessmentStatus(raw?: string | null): FrontendAssessmentStatus {
  if (!raw) return 'queued';
  const clean = raw.trim().toLowerCase();
  if (clean === 'completed') return 'completed';
  if (clean === 'running' || clean === 'in_progress' || clean === 'scanning') return 'running';
  if (clean === 'failed' || clean === 'error') return 'failed';
  if (clean === 'cancelled' || clean === 'canceled' || clean === 'aborted') return 'cancelled';
  if (clean === 'draft') return 'draft';
  if (clean === 'queued' || clean === 'pending') return 'queued';
  return 'queued';
}

/** Get full visual config for any assessment status representation */
export function getStatusConfig(raw?: string | null): StatusVisualConfig {
  const norm = normalizeAssessmentStatus(raw);
  return STATUS_CONFIG_MAP[norm] || STATUS_CONFIG_MAP.queued;
}

// =============================================================================
// 3. Finding Remediation Status Enum & Visual Config
// =============================================================================

export type BackendFindingStatus =
  | 'OPEN'
  | 'ACKNOWLEDGED'
  | 'IN_PROGRESS'
  | 'RESOLVED'
  | 'ACCEPTED_RISK'
  | 'FALSE_POSITIVE';

export type FrontendFindingStatus =
  | 'open'
  | 'in_review'
  | 'in_progress'
  | 'resolved'
  | 'accepted'
  | 'false_positive';

export interface FindingStatusVisualConfig {
  key: FrontendFindingStatus;
  label: string;
  className: string;
  badgeClass: string;
}

export const FINDING_STATUS_CONFIG_MAP: Record<FrontendFindingStatus, FindingStatusVisualConfig> = {
  open: {
    key: 'open',
    label: 'Open',
    className: 'bg-[#FEE2E2] text-[#991B1B] border-[#FECACA]',
    badgeClass: 'bg-[#FEE2E2] text-[#991B1B] border-[#FECACA]',
  },
  in_review: {
    key: 'in_review',
    label: 'In Review',
    className: 'bg-[#FEF3C7] text-[#B45309] border-[#FDE68A]',
    badgeClass: 'bg-[#FEF3C7] text-[#B45309] border-[#FDE68A]',
  },
  in_progress: {
    key: 'in_progress',
    label: 'In Progress',
    className: 'bg-[#DBEAFE] text-[#205EE6] border-[#BFDBFE]',
    badgeClass: 'bg-[#DBEAFE] text-[#205EE6] border-[#BFDBFE]',
  },
  resolved: {
    key: 'resolved',
    label: 'Resolved',
    className: 'bg-[#DDF4E5] text-[#26734D] border-[#B3EDC9]',
    badgeClass: 'bg-[#DDF4E5] text-[#26734D] border-[#B3EDC9]',
  },
  accepted: {
    key: 'accepted',
    label: 'Risk Accepted',
    className: 'bg-[#F1F5F9] text-[#617188] border-[#E2E8F0]',
    badgeClass: 'bg-[#F1F5F9] text-[#617188] border-[#E2E8F0]',
  },
  false_positive: {
    key: 'false_positive',
    label: 'False Positive',
    className: 'bg-[#F1F5F9] text-[#617188] border-[#E2E8F0]',
    badgeClass: 'bg-[#F1F5F9] text-[#617188] border-[#E2E8F0]',
  },
};

/** Normalize any raw backend or frontend finding status */
export function normalizeFindingStatus(raw?: string | null): FrontendFindingStatus {
  if (!raw) return 'open';
  const clean = raw.trim().toLowerCase();
  if (clean === 'open') return 'open';
  if (clean === 'acknowledged' || clean === 'in_review') return 'in_review';
  if (clean === 'in_progress') return 'in_progress';
  if (clean === 'resolved' || clean === 'remediated') return 'resolved';
  if (clean === 'accepted_risk' || clean === 'accepted') return 'accepted';
  if (clean === 'false_positive') return 'false_positive';
  return 'open';
}

/** Get full visual config for any finding status */
export function getFindingStatusConfig(raw?: string | null): FindingStatusVisualConfig {
  const norm = normalizeFindingStatus(raw);
  return FINDING_STATUS_CONFIG_MAP[norm] || FINDING_STATUS_CONFIG_MAP.open;
}

// =============================================================================
// 4. User Role Enum & Visual Config
// =============================================================================

export type BackendRoleName = 'ADMIN' | 'ASSESSOR' | 'VIEWER';
export type FrontendUserRole = 'admin' | 'security_assessor' | 'viewer';

export interface UserRoleVisualConfig {
  key: FrontendUserRole;
  label: string;
  description: string;
  Icon: React.ElementType;
}

export const USER_ROLE_CONFIG_MAP: Record<FrontendUserRole, UserRoleVisualConfig> = {
  admin: {
    key: 'admin',
    label: 'Administrator',
    description: 'Full administrative control, scope management, user provisioning, and audit logs.',
    Icon: ShieldCheck,
  },
  security_assessor: {
    key: 'security_assessor',
    label: 'Security Assessor',
    description: 'Authorized ethical penetration testing, scan initiation, and vulnerability triage.',
    Icon: UserCheck,
  },
  viewer: {
    key: 'viewer',
    label: 'Auditor Viewer',
    description: 'Read-only access to posture scorecards, compliance certificates, and finalized reports.',
    Icon: Eye,
  },
};

/** Normalize any role string into canonical frontend UserRole */
export function normalizeUserRole(raw?: string | null): FrontendUserRole {
  if (!raw) return 'viewer';
  const clean = raw.trim().toLowerCase();
  if (clean === 'admin') return 'admin';
  if (clean === 'assessor' || clean === 'security_assessor' || clean === 'security assessor') {
    return 'security_assessor';
  }
  if (clean === 'viewer' || clean === 'report_consumer') return 'viewer';
  return 'viewer';
}

/** Get full role visual configuration */
export function getUserRoleConfig(raw?: string | null): UserRoleVisualConfig {
  const norm = normalizeUserRole(raw);
  return USER_ROLE_CONFIG_MAP[norm] || USER_ROLE_CONFIG_MAP.viewer;
}

// =============================================================================
// 5. Asset Type Enum & Display Labels
// =============================================================================

export type BackendAssetType = 'DOMAIN' | 'SUBDOMAIN' | 'HOST' | 'SERVICE';
export type FrontendAssetType = 'domain' | 'subdomain' | 'ip' | 'api_endpoint' | 'url' | 'cloud_resource';

export function getAssetTypeLabel(raw?: string | null): string {
  if (!raw) return 'Asset';
  const clean = raw.trim().toUpperCase();
  if (clean === 'DOMAIN') return 'Root Domain';
  if (clean === 'SUBDOMAIN') return 'Subdomain';
  if (clean === 'HOST' || clean === 'IP') return 'Host / IP Address';
  if (clean === 'SERVICE' || clean === 'API_ENDPOINT') return 'Network Service';
  return raw;
}

