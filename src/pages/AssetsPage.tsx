import * as React from 'react';
import { useSearchParams, useNavigate, Link } from 'react-router-dom';
import {
  Download,
  Radar,
  Shield,
  FilterX,
  ChevronLeft,
  ChevronRight,
  Globe,
  Plus,
} from 'lucide-react';
import { useAssets } from '@/api/hooks/useAssets';
import {
  AssetMetrics,
  AssetToolbar,
  AssetTable,
  AssetMobileCard,
  AssetDetailPanel,
} from '@/features/assets';
import { DemoBadge } from '@/components/ui/Badge';
import { Skeleton } from '@/components/ui/Skeleton';
import { ErrorState } from '@/components/ui/ErrorState';
import { useToast } from '@/components/ui/Toast';
import { useAuth } from '@/features/auth';
import { normalizeUserRole, getUserRoleConfig } from '@/lib/enumMappings';
import type { Asset, AssetType, AssetScope, AssetStatus } from '@/api/schemas';

const PAGE_SIZE = 8;

export default function AssetsPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const navigate = useNavigate();
  const toast = useToast();
  const { user } = useAuth();
  const isViewer = normalizeUserRole(user?.role) === 'viewer';
  const roleConfig = getUserRoleConfig(user?.role);

  // URL search query parameters
  const searchQuery = searchParams.get('search') ?? '';
  const typeFilter = (searchParams.get('type') ?? 'all') as AssetType | 'all';
  const scopeFilter = (searchParams.get('scope') ?? 'all') as AssetScope | 'all';
  const statusFilter = (searchParams.get('status') ?? 'all') as AssetStatus | 'all';
  const sortBy = searchParams.get('sortBy') ?? 'findingsCount';
  const sortDir = (searchParams.get('sortDir') ?? 'desc') as 'asc' | 'desc';
  const page = Math.max(1, parseInt(searchParams.get('page') ?? '1', 10));
  const selectedParam = searchParams.get('selected');

  // Local state for debounced search and active UI
  const [localSearch, setLocalSearch] = React.useState(searchQuery);
  const [selectedAsset, setSelectedAsset] = React.useState<Asset | null>(null);
  const [isMobileModalOpen, setIsMobileModalOpen] = React.useState(false);
  const [expandedCardIds, setExpandedCardIds] = React.useState<string[]>([]);
  const [selectedRowIds, setSelectedRowIds] = React.useState<string[]>([]);

  // Sync local search when URL changes
  React.useEffect(() => {
    setLocalSearch(searchQuery);
  }, [searchQuery]);

  // Helper to update URL query params
  const updateParams = React.useCallback(
    (newParams: Record<string, string | null>) => {
      const updated = new URLSearchParams(searchParams);
      Object.entries(newParams).forEach(([key, val]) => {
        if (val === null || val === 'all' || val === '') {
          updated.delete(key);
        } else {
          updated.set(key, val);
        }
      });
      // Reset page to 1 when changing filters or search
      if (!('page' in newParams)) {
        updated.delete('page');
      }
      setSearchParams(updated, { replace: true });
    },
    [searchParams, setSearchParams],
  );

  // Debounced search sync
  React.useEffect(() => {
    const handler = setTimeout(() => {
      if (localSearch !== searchQuery) {
        updateParams({ search: localSearch.trim() || null });
      }
    }, 350);
    return () => clearTimeout(handler);
  }, [localSearch, searchQuery, updateParams]);

  // Fetch paginated assets
  const queryParams = React.useMemo(() => {
    return {
      page,
      pageSize: PAGE_SIZE,
      search: searchQuery || undefined,
      type: typeFilter !== 'all' ? typeFilter : undefined,
      scope: scopeFilter !== 'all' ? scopeFilter : undefined,
      status: statusFilter !== 'all' ? statusFilter : undefined,
      sortBy: sortBy as any,
      sortDir,
    };
  }, [page, searchQuery, typeFilter, scopeFilter, statusFilter, sortBy, sortDir]);

  const { data: assetsEnvelope, isLoading, isError, refetch } = useAssets(queryParams);

  const assets = assetsEnvelope?.data ?? [];
  const pagination = {
    page: assetsEnvelope?.page ?? 1,
    pageSize: assetsEnvelope?.pageSize ?? PAGE_SIZE,
    totalCount: assetsEnvelope?.total ?? assets.length,
    totalPages: Math.max(1, Math.ceil((assetsEnvelope?.total ?? assets.length) / (assetsEnvelope?.pageSize ?? PAGE_SIZE))),
    hasNextPage: assetsEnvelope?.hasNextPage ?? false,
    hasPrevPage: assetsEnvelope?.hasPrevPage ?? false,
  };
  const isMock = assetsEnvelope?.isMock ?? false;

  // Auto-select or restore asset from URL parameter or default first asset on desktop
  React.useEffect(() => {
    if (assets.length > 0) {
      if (selectedParam) {
        const found = assets.find((a) => a.id === selectedParam);
        if (found) {
          setSelectedAsset(found);
          return;
        }
      }
      // If nothing selected yet and on desktop, select first item
      if (!selectedAsset && window.innerWidth >= 1024) {
        setSelectedAsset(assets[0]);
      }
    }
  }, [assets, selectedParam, selectedAsset]);

  // Select asset handler
  const handleSelectAsset = (asset: Asset) => {
    setSelectedAsset(asset);
    updateParams({ selected: asset.id });
  };

  const handleCloseDetail = () => {
    setSelectedAsset(null);
    setIsMobileModalOpen(false);
    updateParams({ selected: null });
  };

  // Open detail on mobile
  const handleOpenMobileDetail = (asset: Asset) => {
    setSelectedAsset(asset);
    setIsMobileModalOpen(true);
    updateParams({ selected: asset.id });
  };

  // Toggle card expansion on mobile
  const handleToggleExpand = (id: string) => {
    setExpandedCardIds((prev) =>
      prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id],
    );
  };

  // Multi-select row handlers
  const handleToggleSelectId = (id: string) => {
    setSelectedRowIds((prev) =>
      prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id],
    );
  };

  const handleToggleSelectAll = () => {
    if (selectedRowIds.length === assets.length) {
      setSelectedRowIds([]);
    } else {
      setSelectedRowIds(assets.map((a) => a.id));
    }
  };

  // Reset all filters
  const handleResetAllFilters = () => {
    setLocalSearch('');
    updateParams({
      search: null,
      type: null,
      scope: null,
      status: null,
      page: null,
    });
  };

  // Export Inventory action
  const handleExport = () => {
    const csvContent =
      'data:text/csv;charset=utf-8,' +
      ['ID,Hostname,IP,Type,Service,Version,Scope,FindingsCount,RiskScore']
        .concat(
          assets.map(
            (a) =>
              `${a.id},${a.hostname},${a.ip ?? ''},${a.type},${a.service ?? ''},${
                a.version ?? 'Unknown'
              },${a.scope},${a.findingsCount},${a.riskScore ?? 0}`,
          ),
        )
        .join('\n');
    const encodedUri = encodeURI(csvContent);
    const link = document.createElement('a');
    link.setAttribute('href', encodedUri);
    link.setAttribute('download', `reconshield_inventory_${new Date().toISOString().slice(0, 10)}.csv`);
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    toast.addToast(`Exported ${assets.length} assets to CSV.`, 'success');
  };

  // Compute pagination range display
  const startItem = pagination.totalCount === 0 ? 0 : (pagination.page - 1) * pagination.pageSize + 1;
  const endItem = Math.min(pagination.page * pagination.pageSize, pagination.totalCount);

  return (
    <div className="flex flex-col gap-6 w-full">
      {/* Sub-Header Context Bar */}
      <div className="flex flex-wrap items-center justify-between gap-3 pb-3 border-b border-[#E5E7EB] text-xs">
        <div className="flex flex-wrap items-center gap-2">
          {isMock && <DemoBadge />}
          <span className="font-semibold text-[#131e18] flex items-center gap-1">
            <Shield size={14} className="text-[#6f7a71]" />
            Asset Catalog
          </span>
          <span className="text-[#bfc9c0] font-light">/</span>
          <span className="font-mono text-[#3f4942] bg-[#e4f1e7] px-2 py-0.5 rounded font-medium">
            {searchQuery ? `Search: "${searchQuery}"` : 'All Authorized Scopes'}
          </span>
          {user && (
            <>
              <span className="text-[#bfc9c0] font-light hidden sm:inline">/</span>
              <span className="text-[#6f7a71] hidden sm:inline">
                Auditor: <strong className="text-[#131e18] font-medium">{user.name}</strong> ({roleConfig.label})
              </span>
            </>
          )}
        </div>

        <div className="flex items-center gap-2">
          <span className="inline-flex items-center gap-1.5 text-xs text-[#1B5238] font-semibold bg-[#DDF4E5] px-2.5 py-1 rounded-md">
            <span className="relative flex h-2 w-2">
              <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-[#26734D] opacity-75" />
              <span className="relative inline-flex rounded-full h-2 w-2 bg-[#26734D]" />
            </span>
            Asset Map: Live
          </span>
        </div>
      </div>

      {/* Page Header & Actions */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2.5">
            <h1 className="text-2xl sm:text-3xl font-bold text-[#131e18] tracking-tight">
              Asset Inventory
            </h1>
            <span className="px-2.5 py-0.5 rounded-full bg-[#e4f1e7] font-mono text-xs font-semibold text-[#131e18]">
              {pagination.totalCount} Target Nodes
            </span>
          </div>
          <p className="text-sm text-[#6f7a71] mt-1 max-w-3xl">
            Catalog of web hosts, subdomains, and network services discovered within the authorized assessment scope.
          </p>
        </div>

        <div className="flex items-center gap-2.5 shrink-0">
          <button
            type="button"
            onClick={handleExport}
            className="inline-flex items-center gap-2 px-4 h-10 rounded-xl bg-white text-[#131e18] border border-[#E5E7EB] hover:bg-[#F8FAF8] text-xs font-bold transition-all shadow-2xs"
          >
            <Download size={16} className="text-[#6f7a71]" />
            <span>Export Inventory</span>
          </button>

          {!isViewer && (
            <Link
              to="/assessments/new"
              className="inline-flex items-center gap-2 px-4 h-10 rounded-xl bg-[#005a37] hover:bg-[#1B5238] text-white text-xs font-bold transition-all shadow-xs"
            >
              <Radar size={16} />
              <span>Run Asset Discovery</span>
            </Link>
          )}
        </div>
      </div>

      {/* Summary KPI Metric Cards (Desktop 4 Bento, Mobile 2x2 Bento) */}
      <AssetMetrics
        assets={assets}
        totalDiscovered={pagination.totalCount}
      />

      {/* Search & Filter Toolbar */}
      <AssetToolbar
        search={localSearch}
        onSearchChange={setLocalSearch}
        typeFilter={typeFilter}
        onTypeFilterChange={(val) => updateParams({ type: val === 'all' ? null : val })}
        scopeFilter={scopeFilter}
        onScopeFilterChange={(val) => updateParams({ scope: val === 'all' ? null : val })}
        statusFilter={statusFilter}
        onStatusFilterChange={(val) => updateParams({ status: val === 'all' ? null : val })}
        sortBy={sortBy}
        sortDir={sortDir}
        onSortChange={(by, dir) => updateParams({ sortBy: by, sortDir: dir })}
        onResetFilters={handleResetAllFilters}
        totalAssetsCount={pagination.totalCount}
      />

      {/* Main Content Area */}
      {isError ? (
        <ErrorState
          title="Could not load asset inventory"
          message="An error occurred while fetching network telemetry and asset records."
          onRetry={() => refetch()}
        />
      ) : isLoading ? (
        /* Loading Skeleton State */
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
          <div className="lg:col-span-12 bg-white rounded-2xl border border-[#E5E7EB] p-4 flex flex-col gap-3 shadow-xs">
            <div className="flex items-center justify-between pb-3 border-b border-[#E5E7EB]">
              <Skeleton className="h-4 w-40" />
              <Skeleton className="h-4 w-24" />
            </div>
            {Array.from({ length: 6 }).map((_, i) => (
              <div key={i} className="flex items-center justify-between py-3 border-b border-[#E5E7EB]">
                <div className="flex items-center gap-3">
                  <Skeleton className="w-8 h-8 rounded-lg" />
                  <div className="flex flex-col gap-1.5">
                    <Skeleton className="h-4 w-48" />
                    <Skeleton className="h-3 w-28" />
                  </div>
                </div>
                <Skeleton className="h-5 w-20 rounded-full" />
              </div>
            ))}
          </div>
        </div>
      ) : assets.length === 0 ? (
        /* Empty State */
        <div className="bg-white rounded-2xl p-10 border border-[#E5E7EB] shadow-xs flex flex-col items-center justify-center text-center">
          <div className="w-14 h-14 rounded-2xl bg-[#f0fdf2] flex items-center justify-center text-[#005a37] mb-4">
            <FilterX size={32} />
          </div>
          <h3 className="text-lg font-bold text-[#131e18]">No assets match your filter criteria</h3>
          <p className="text-xs text-[#6f7a71] mt-1.5 max-w-sm">
            No endpoints match the active filter configuration. Try broadening your search or resetting perimeter constraints.
          </p>
          <div className="mt-5 flex items-center gap-3">
            <button
              type="button"
              onClick={handleResetAllFilters}
              className="px-4 h-9 rounded-xl bg-white border border-[#E5E7EB] text-[#131e18] text-xs font-bold hover:bg-[#F8FAF8] transition-colors"
            >
              Reset All Filters
            </button>
            <Link
              to="/assessments/new"
              className="px-4 h-9 rounded-xl bg-[#005a37] text-white text-xs font-bold hover:bg-[#1B5238] transition-colors flex items-center gap-1.5"
            >
              <Plus size={15} />
              <span>Expand Target Scope</span>
            </Link>
          </div>
        </div>
      ) : (
        /* Split View: Table / Cards + Side Panel */
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
          {/* Main Table / Card Column */}
          <div className={selectedAsset ? 'lg:col-span-7 flex flex-col gap-4' : 'lg:col-span-12 flex flex-col gap-4'}>
            {/* Desktop Table View */}
            <div className="hidden md:block">
              <AssetTable
                assets={assets}
                selectedAssetId={selectedAsset?.id}
                onSelectAsset={handleSelectAsset}
                selectedIds={selectedRowIds}
                onToggleSelectId={handleToggleSelectId}
                onToggleSelectAll={handleToggleSelectAll}
              />
            </div>

            {/* Mobile Expandable Cards Stack */}
            <div className="md:hidden flex flex-col gap-3">
              {assets.map((asset) => (
                <AssetMobileCard
                  key={asset.id}
                  asset={asset}
                  isExpanded={expandedCardIds.includes(asset.id)}
                  onToggleExpand={() => handleToggleExpand(asset.id)}
                  onOpenDetail={handleOpenMobileDetail}
                />
              ))}
            </div>

            {/* Pagination Controls */}
            <div className="bg-white rounded-2xl border border-[#E5E7EB] p-3.5 flex flex-wrap items-center justify-between gap-3 text-xs shadow-2xs">
              <div className="text-[#6f7a71]">
                Showing <strong className="text-[#131e18] font-bold">{startItem}–{endItem}</strong> of{' '}
                <strong className="text-[#131e18] font-bold">{pagination.totalCount}</strong> assets
              </div>

              <div className="flex items-center gap-1">
                <button
                  type="button"
                  disabled={!pagination.hasPrevPage}
                  onClick={() => updateParams({ page: String(page - 1) })}
                  aria-label="Previous page"
                  className="p-1.5 rounded-lg border border-[#E5E7EB] text-[#131e18] hover:bg-[#F8FAF8] disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
                >
                  <ChevronLeft size={16} />
                </button>

                {Array.from({ length: pagination.totalPages }).map((_, idx) => {
                  const pageNum = idx + 1;
                  const isActive = pageNum === page;
                  return (
                    <button
                      key={pageNum}
                      type="button"
                      onClick={() => updateParams({ page: String(pageNum) })}
                      aria-current={isActive ? 'page' : undefined}
                      className={`w-8 h-8 rounded-lg text-xs font-bold transition-all ${
                        isActive
                          ? 'bg-[#005a37] text-white'
                          : 'bg-white hover:bg-[#F8FAF8] text-[#131e18]'
                      }`}
                    >
                      {pageNum}
                    </button>
                  );
                })}

                <button
                  type="button"
                  disabled={!pagination.hasNextPage}
                  onClick={() => updateParams({ page: String(page + 1) })}
                  aria-label="Next page"
                  className="p-1.5 rounded-lg border border-[#E5E7EB] text-[#131e18] hover:bg-[#F8FAF8] disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
                >
                  <ChevronRight size={16} />
                </button>
              </div>
            </div>
          </div>

          {/* Desktop Asset Detail Side Panel (Span 5 on lg) */}
          {selectedAsset && (
            <AssetDetailPanel
              asset={selectedAsset}
              onClose={handleCloseDetail}
              isMobileModal={false}
            />
          )}
        </div>
      )}

      {/* Mobile Full-Screen Sheet Modal */}
      {isMobileModalOpen && selectedAsset && (
        <AssetDetailPanel
          asset={selectedAsset}
          onClose={handleCloseDetail}
          isMobileModal={true}
        />
      )}
    </div>
  );
}
