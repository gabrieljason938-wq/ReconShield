/**
 * src/api/hooks/useAssessments.ts
 * Assessment query and mutation hooks.
 *
 * Polling strategy:
 *   • Running assessments poll every 4 s (step updates are frequent)
 *   • List view polls every 8 s to reflect status changes
 *   • Completed / failed assessments are static — no polling
 */
import {
  useQuery,
  useMutation,
  useQueryClient,
  type UseQueryOptions,
} from '@tanstack/react-query';
import { api } from '../index';
import type {
  Assessment,
  AssessmentListParams,
  CreateAssessmentParams,
  PaginatedEnvelope,
  ApiEnvelope,
} from '../schemas';

// ─── cache keys ───────────────────────────────────────────────

export const assessmentKeys = {
  all: ['assessments'] as const,
  list: (params: Partial<AssessmentListParams> = {}) =>
    [...assessmentKeys.all, 'list', params] as const,
  detail: (id: string) => [...assessmentKeys.all, 'detail', id] as const,
};

// ─── list ─────────────────────────────────────────────────────

export function useAssessments(
  params: Partial<AssessmentListParams> = {},
  options?: Partial<UseQueryOptions<PaginatedEnvelope<Assessment>>>,
) {
  return useQuery({
    queryKey: assessmentKeys.list(params),
    queryFn: () => api.assessments.list(params),
    staleTime: 30_000,
    refetchInterval: 8_000, // Refresh list every 8 s so running status updates surface
    ...options,
  });
}

// ─── single ───────────────────────────────────────────────────

export function useAssessment(
  id: string,
  options?: Partial<UseQueryOptions<ApiEnvelope<Assessment>>>,
) {
  return useQuery({
    queryKey: assessmentKeys.detail(id),
    queryFn: () => api.assessments.get(id),
    staleTime: 10_000,
    enabled: !!id,
    ...options,
  });
}

/**
 * useAssessment with automatic 4-second polling while the assessment
 * is in a running or queued state.
 */
export function useLiveAssessment(id: string) {
  return useQuery<ApiEnvelope<Assessment>>({
    queryKey: assessmentKeys.detail(id),
    queryFn: () => api.assessments.get(id),
    staleTime: 0,
    refetchInterval: (query) => {
      const status = query.state.data?.data?.status;
      if (status === 'running' || status === 'queued') return 4_000;
      return false; // stop polling once terminal
    },
  });
}

// ─── mutations ────────────────────────────────────────────────

export function useCreateAssessment() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (params: CreateAssessmentParams) => api.assessments.create(params),
    onSuccess: (data) => {
      // Optimistically insert into the list cache
      qc.setQueryData<PaginatedEnvelope<Assessment>>(
        assessmentKeys.list(),
        (old) =>
          old
            ? { ...old, data: [data.data, ...old.data], total: old.total + 1 }
            : undefined,
      );
      // Seed the detail cache
      qc.setQueryData(assessmentKeys.detail(data.data.id), data);
      // Ensure list invalidates so fresh data is fetched
      qc.invalidateQueries({ queryKey: assessmentKeys.all });
    },
  });
}

export function useStartAssessment() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => api.assessments.start(id),
    onSuccess: (data) => {
      qc.setQueryData(assessmentKeys.detail(data.data.id), data);
      qc.invalidateQueries({ queryKey: assessmentKeys.all });
    },
  });
}

export function useCancelAssessment() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => api.assessments.cancel(id),
    onSuccess: (data) => {
      qc.setQueryData(assessmentKeys.detail(data.data.id), data);
      qc.invalidateQueries({ queryKey: assessmentKeys.all });
    },
  });
}
