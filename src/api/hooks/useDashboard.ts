import { useQuery } from '@tanstack/react-query';
import { api } from '../index';

export const dashboardKeys = {
  all: ['dashboard'] as const,
  summary: () => [...dashboardKeys.all, 'summary'] as const,
  severityDistribution: () => [...dashboardKeys.all, 'severityDistribution'] as const,
  recentAssessments: (limit?: number) => [...dashboardKeys.all, 'recentAssessments', limit] as const,
  remediationProgress: () => [...dashboardKeys.all, 'remediationProgress'] as const,
  stats: () => [...dashboardKeys.all, 'stats'] as const,
};

export function useDashboardSummary() {
  return useQuery({
    queryKey: dashboardKeys.summary(),
    queryFn: () => api.dashboard.getSummary(),
    staleTime: 30_000,
    refetchInterval: 30_000,
  });
}

export function useSeverityDistribution() {
  return useQuery({
    queryKey: dashboardKeys.severityDistribution(),
    queryFn: () => api.dashboard.getSeverityDistribution(),
    staleTime: 30_000,
    refetchInterval: 30_000,
  });
}

export function useRecentAssessments(limit = 5) {
  return useQuery({
    queryKey: dashboardKeys.recentAssessments(limit),
    queryFn: () => api.dashboard.getRecentAssessments(limit),
    staleTime: 15_000,
    refetchInterval: 15_000,
  });
}

export function useRemediationProgress() {
  return useQuery({
    queryKey: dashboardKeys.remediationProgress(),
    queryFn: () => api.dashboard.getRemediationProgress(),
    staleTime: 30_000,
    refetchInterval: 30_000,
  });
}

export function useDashboardStats() {
  return useQuery({
    queryKey: dashboardKeys.stats(),
    queryFn: () => api.dashboard.getStats(),
    staleTime: 30_000,
    refetchInterval: 30_000,
  });
}
