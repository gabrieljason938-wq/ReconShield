/**
 * src/api/hooks/useSettings.ts
 */
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { api } from '../index';
import type { Settings, UpdateSettingsParams, ApiEnvelope } from '../schemas';

export const settingsKeys = {
  all: ['settings'] as const,
};

export function useSettings() {
  return useQuery({
    queryKey: settingsKeys.all,
    queryFn: () => api.settings.get(),
    staleTime: 5 * 60_000,
  });
}

export function useUpdateSettings() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (params: UpdateSettingsParams) => api.settings.update(params),
    onMutate: async (params) => {
      await qc.cancelQueries({ queryKey: settingsKeys.all });
      const prev = qc.getQueryData<ApiEnvelope<Settings>>(settingsKeys.all);
      qc.setQueryData<ApiEnvelope<Settings>>(settingsKeys.all, (old) => {
        if (!old) return old;
        return { ...old, data: { ...old.data, ...params } };
      });
      return { prev };
    },
    onError: (_err, _vars, ctx) => {
      if (ctx?.prev) qc.setQueryData(settingsKeys.all, ctx.prev);
    },
    onSettled: () => {
      qc.invalidateQueries({ queryKey: settingsKeys.all });
    },
  });
}
