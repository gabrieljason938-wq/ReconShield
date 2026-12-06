/**
 * src/api/hooks/useFindings.ts
 * Finding query and mutation hooks.
 */
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { api } from '@/api';
import type {
  Finding,
  FindingListParams,
  UpdateFindingStatusParams,
  PaginatedEnvelope,
} from '../schemas';

export const findingKeys = {
  all: ['findings'] as const,
  list: (params: Partial<FindingListParams> = {}) =>
    [...findingKeys.all, 'list', params] as const,
  detail: (id: string) => [...findingKeys.all, 'detail', id] as const,
  byAssessment: (assessmentId: string) =>
    [...findingKeys.all, 'byAssessment', assessmentId] as const,
};

export function useFindings(params: Partial<FindingListParams> = {}) {
  return useQuery({
    queryKey: findingKeys.list(params),
    queryFn: () => api.findings.list(params),
    staleTime: 60_000,
  });
}

/** Findings scoped to a single assessment */
export function useAssessmentFindings(
  assessmentId: string,
  params: Omit<Partial<FindingListParams>, 'assessmentId'> = {},
) {
  return useQuery({
    queryKey: findingKeys.byAssessment(assessmentId),
    queryFn: () => api.findings.list({ ...params, assessmentId }),
    staleTime: 30_000,
    enabled: !!assessmentId,
  });
}

export function useFinding(id: string) {
  return useQuery({
    queryKey: findingKeys.detail(id),
    queryFn: () => api.findings.get(id),
    staleTime: 60_000,
    enabled: !!id,
  });
}

export function useUpdateFindingStatus() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, params }: { id: string; params: UpdateFindingStatusParams }) =>
      api.findings.updateStatus(id, params),
    onSuccess: (data) => {
      // Update the detail cache immediately (optimistic-ish)
      qc.setQueryData(findingKeys.detail(data.data.id), data);
      // Invalidate all list queries so filter counts refresh
      qc.invalidateQueries({ queryKey: findingKeys.all });
    },
    onMutate: async ({ id, params }) => {
      // Optimistic update — flip status before server confirms
      await qc.cancelQueries({ queryKey: findingKeys.detail(id) });
      const prev = qc.getQueryData(findingKeys.detail(id));
      qc.setQueryData(findingKeys.detail(id), (old: { data: Finding } | undefined) => {
        if (!old) return old;
        return { ...old, data: { ...old.data, status: params.status } };
      });
      // Also patch list caches
      qc.setQueriesData<PaginatedEnvelope<Finding>>(
        { queryKey: ['findings', 'list'], exact: false },
        (old) => {
          if (!old || !Array.isArray(old.data)) return old;
          return {
            ...old,
            data: old.data.map((f) =>
              f.id === id ? { ...f, status: params.status } : f,
            ),
          };
        },
      );
      return { prev };
    },
    onError: (_err, { id }, ctx) => {
      if (ctx?.prev) qc.setQueryData(findingKeys.detail(id), ctx.prev);
    },
  });
}
