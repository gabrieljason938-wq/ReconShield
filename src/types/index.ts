/**
 * src/types/index.ts
 *
 * All domain types now live in src/api/schemas.ts (Zod-inferred).
 * This file re-exports everything so existing imports of '@/types'
 * continue to work without changes.
 */
export * from '../api/schemas';
export * from '../api/errors';
export * from '../lib/enumMappings';
export type * as ApiGenerated from './api.generated';

// ── Legacy shape aliases ───────────────────────────────────────
// These map the old type names/shapes that existing page components
// reference onto the new canonical types.

import type { Finding, PaginatedEnvelope } from '../api/schemas';

/** @deprecated imported as Vulnerability in some pages — use Finding */
export type Vulnerability = Finding;

/** @deprecated use PaginatedEnvelope<T> */
export type PaginatedResponse<T> = PaginatedEnvelope<T>;

/** @deprecated use ApiEnvelope<T> */
export interface ApiResponse<T> {
  data: T;
  isMock: boolean;
}

export type Status = import('../api/schemas').AssessmentStatus;
export type SeverityLevel = import('../api/schemas').Severity | 'info' | 'informational';

// ── Legacy form types (kept for react-hook-form schemas in pages) ──

import { z } from 'zod';
import { ScanProfileSchema } from '../api/schemas';

export const NewAssessmentFormSchema = z.object({
  target: z
    .string()
    .min(1, 'Target URL is required')
    .url('Must be a valid URL (e.g. https://example.com)'),
  scope: z.string().optional(),
  notes: z.string().optional(),
  scanDepth: ScanProfileSchema.default('standard'),
  enableSSLCheck: z.boolean().default(true),
  enablePortScan: z.boolean().default(true),
  enableHeaderAnalysis: z.boolean().default(true),
});
export type NewAssessmentForm = z.infer<typeof NewAssessmentFormSchema>;

export const LoginFormSchema = z.object({
  email: z
    .string()
    .min(1, 'Email is required')
    .email('Enter a valid email address'),
  password: z
    .string()
    .min(1, 'Password is required'),
  remember: z.boolean().default(true),
});
export type LoginForm = z.infer<typeof LoginFormSchema>;
