/**
 * src/api/hooks/useAuth.ts
 * Auth-related Query / Mutation hooks
 */
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '../index';
import type { LoginParams } from '../schemas';

export const authKeys = {
  me: ['auth', 'me'] as const,
};

/** Fetch the current authenticated user */
export function useCurrentUser() {
  return useQuery({
    queryKey: authKeys.me,
    queryFn: () => api.auth.me(),
    staleTime: 5 * 60_000, // 5 min
    retry: false,
  });
}

/** Login mutation — on success invalidates the 'me' query */
export function useLogin() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (params: LoginParams) => api.auth.login(params),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: authKeys.me });
    },
  });
}

/** Logout mutation — clears entire query cache on success */
export function useLogout() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => api.auth.logout(),
    onSuccess: () => {
      qc.clear();
    },
  });
}
