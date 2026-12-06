/**
 * src/api/hooks/useNotifications.ts
 */
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { api } from '../index';
import type { Notification, PaginatedEnvelope } from '../schemas';

export const notificationKeys = {
  all: ['notifications'] as const,
  list: (page = 1, pageSize = 20) =>
    [...notificationKeys.all, 'list', page, pageSize] as const,
};

export function useNotifications(page = 1, pageSize = 20) {
  return useQuery({
    queryKey: notificationKeys.list(page, pageSize),
    queryFn: () => api.notifications.list({ page, pageSize }),
    staleTime: 30_000,
    refetchInterval: 30_000, // poll for new notifications
  });
}

export function useMarkNotificationRead() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => api.notifications.markRead(id),
    onMutate: async (id: string) => {
      // Optimistic: flip isRead in all cached lists
      qc.setQueriesData<PaginatedEnvelope<Notification>>(
        { queryKey: notificationKeys.all, exact: false },
        (old) => {
          if (!old) return old;
          return {
            ...old,
            data: old.data.map((n) => (n.id === id ? { ...n, isRead: true } : n)),
          };
        },
      );
    },
    onSettled: () => {
      qc.invalidateQueries({ queryKey: notificationKeys.all });
    },
  });
}

export function useMarkAllNotificationsRead() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => api.notifications.markAllRead(),
    onMutate: async () => {
      qc.setQueriesData<PaginatedEnvelope<Notification>>(
        { queryKey: notificationKeys.all, exact: false },
        (old) => {
          if (!old) return old;
          return { ...old, data: old.data.map((n) => ({ ...n, isRead: true })) };
        },
      );
    },
    onSettled: () => {
      qc.invalidateQueries({ queryKey: notificationKeys.all });
    },
  });
}

/** Derived: count of unread notifications from all cached pages */
export function useUnreadNotificationCount(): number {
  const qc = useQueryClient();
  const cached = qc.getQueriesData<PaginatedEnvelope<Notification>>({
    queryKey: notificationKeys.all,
  });
  const seen = new Set<string>();
  let count = 0;
  for (const [, data] of cached) {
    if (!data) continue;
    for (const n of data.data) {
      if (!n.isRead && !seen.has(n.id)) {
        seen.add(n.id);
        count++;
      }
    }
  }
  return count;
}
