/**
 * src/api/hooks/useAssets.ts
 */
import { useQuery } from '@tanstack/react-query';
import { api } from '../index';
import type { AssetListParams } from '../schemas';

export const assetKeys = {
  all: ['assets'] as const,
  list: (params: Partial<AssetListParams> = {}) =>
    [...assetKeys.all, 'list', params] as const,
  detail: (id: string) => [...assetKeys.all, 'detail', id] as const,
};

export function useAssets(params: Partial<AssetListParams> = {}) {
  return useQuery({
    queryKey: assetKeys.list(params),
    queryFn: () => api.assets.list(params),
    staleTime: 60_000,
  });
}

export function useAsset(id: string) {
  return useQuery({
    queryKey: assetKeys.detail(id),
    queryFn: () => api.assets.get(id),
    staleTime: 60_000,
    enabled: !!id,
  });
}
