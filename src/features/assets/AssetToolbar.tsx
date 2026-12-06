import * as React from 'react';
import { Search, X, ArrowUpDown } from 'lucide-react';
import type { AssetType, AssetScope, AssetStatus } from '@/api/schemas';

interface AssetToolbarProps {
  search: string;
  onSearchChange: (val: string) => void;
  typeFilter: AssetType | 'all';
  onTypeFilterChange: (val: AssetType | 'all') => void;
  scopeFilter: AssetScope | 'all';
  onScopeFilterChange: (val: AssetScope | 'all') => void;
  statusFilter: AssetStatus | 'all';
  onStatusFilterChange: (val: AssetStatus | 'all') => void;
  sortBy: string;
  sortDir: 'asc' | 'desc';
  onSortChange: (sortBy: string, sortDir: 'asc' | 'desc') => void;
  onResetFilters: () => void;
  totalAssetsCount?: number;
  inScopeCount?: number;
  requiresAuthCount?: number;
}

export function AssetToolbar({
  search,
  onSearchChange,
  typeFilter,
  onTypeFilterChange,
  scopeFilter,
  onScopeFilterChange,
  statusFilter,
  onStatusFilterChange,
  sortBy,
  sortDir,
  onSortChange,
  onResetFilters,
  totalAssetsCount = 0,
  inScopeCount,
  requiresAuthCount,
}: AssetToolbarProps) {
  const hasActiveFilters =
    Boolean(search) ||
    typeFilter !== 'all' ||
    scopeFilter !== 'all' ||
    statusFilter !== 'all';

  return (
    <div className="bg-white rounded-2xl p-4 border border-[#E5E7EB] shadow-xs flex flex-col gap-3">
      {/* Search & Main Controls Row */}
      <div className="flex flex-col lg:flex-row gap-3 items-stretch lg:items-center justify-between">
        {/* Search Field */}
        <div className="relative flex-1 max-w-xl">
          <Search
            size={18}
            className="absolute left-3.5 top-1/2 -translate-y-1/2 text-[#6f7a71] pointer-events-none"
            aria-hidden="true"
          />
          <input
            type="search"
            value={search}
            onChange={(e) => onSearchChange(e.target.value)}
            placeholder="Search by hostname, IP, or service (e.g. demo.example.com, 443)..."
            aria-label="Search assets by hostname, IP or service"
            className="w-full h-10 pl-10 pr-12 bg-[#f0fdf2]/40 rounded-xl border border-[#E5E7EB] text-[#131e18] placeholder:text-[#6f7a71] text-sm focus:outline-none focus:ring-2 focus:ring-[#005a37] focus:border-transparent transition-all"
          />
          {search ? (
            <button
              type="button"
              onClick={() => onSearchChange('')}
              aria-label="Clear search query"
              className="absolute right-3 top-1/2 -translate-y-1/2 text-[#6f7a71] hover:text-[#131e18] p-1 rounded-md"
            >
              <X size={15} />
            </button>
          ) : (
            <div className="absolute right-3 top-1/2 -translate-y-1/2 px-1.5 py-0.5 rounded bg-[#e4f1e7] text-[#6f7a71] text-[11px] font-mono pointer-events-none hidden sm:block">
              ⌘F
            </div>
          )}
        </div>

        {/* Dropdown Filters */}
        <div className="flex flex-wrap items-center gap-2">
          {/* Asset Type */}
          <div className="relative">
            <select
              value={typeFilter}
              onChange={(e) => onTypeFilterChange(e.target.value as AssetType | 'all')}
              aria-label="Filter by asset type"
              className="h-10 px-3 bg-white hover:bg-[#f0fdf2] border border-[#E5E7EB] rounded-xl text-xs font-semibold text-[#131e18] focus:outline-none focus:ring-2 focus:ring-[#005a37] cursor-pointer"
            >
              <option value="all">Type: All Types</option>
              <option value="domain">Domain</option>
              <option value="subdomain">Subdomain</option>
              <option value="ip">IP Address</option>
              <option value="api_endpoint">REST API</option>
              <option value="url">URL</option>
              <option value="cloud_resource">Cloud Resource</option>
            </select>
          </div>

          {/* Scope */}
          <div className="relative">
            <select
              value={scopeFilter}
              onChange={(e) => onScopeFilterChange(e.target.value as AssetScope | 'all')}
              aria-label="Filter by scope"
              className="h-10 px-3 bg-white hover:bg-[#f0fdf2] border border-[#E5E7EB] rounded-xl text-xs font-semibold text-[#131e18] focus:outline-none focus:ring-2 focus:ring-[#005a37] cursor-pointer"
            >
              <option value="all">Scope: All Scopes</option>
              <option value="in_scope">In Scope</option>
              <option value="requires_authorization">Requires Auth</option>
            </select>
          </div>

          {/* Status */}
          <div className="relative">
            <select
              value={statusFilter}
              onChange={(e) => onStatusFilterChange(e.target.value as AssetStatus | 'all')}
              aria-label="Filter by status"
              className="h-10 px-3 bg-white hover:bg-[#f0fdf2] border border-[#E5E7EB] rounded-xl text-xs font-semibold text-[#131e18] focus:outline-none focus:ring-2 focus:ring-[#005a37] cursor-pointer"
            >
              <option value="all">Status: All Statuses</option>
              <option value="active">Active</option>
              <option value="inactive">Inactive</option>
              <option value="unknown">Unknown</option>
            </select>
          </div>

          <div className="h-6 w-px bg-[#E5E7EB] mx-1 hidden sm:block" />

          {/* Sort Selection */}
          <div className="relative">
            <select
              value={`${sortBy}:${sortDir}`}
              onChange={(e) => {
                const [by, dir] = e.target.value.split(':');
                onSortChange(by, dir as 'asc' | 'desc');
              }}
              aria-label="Sort assets"
              className="h-10 px-3 bg-white hover:bg-[#f0fdf2] border border-[#E5E7EB] rounded-xl text-xs font-semibold text-[#131e18] focus:outline-none focus:ring-2 focus:ring-[#005a37] cursor-pointer"
            >
              <option value="findingsCount:desc">Findings Count (High to Low)</option>
              <option value="findingsCount:asc">Findings Count (Low to High)</option>
              <option value="riskScore:desc">Risk Score (High to Low)</option>
              <option value="riskScore:asc">Risk Score (Low to High)</option>
              <option value="hostname:asc">Hostname (A-Z)</option>
              <option value="hostname:desc">Hostname (Z-A)</option>
              <option value="lastAssessedAt:desc">Last Scanned (Recent first)</option>
            </select>
          </div>
        </div>
      </div>

      {/* Horizontally Scrollable Quick Filter Chips */}
      <div className="flex items-center gap-1.5 overflow-x-auto py-1 -mx-2 px-2 no-scrollbar">
        <button
          type="button"
          onClick={() => {
            onScopeFilterChange('all');
            onTypeFilterChange('all');
          }}
          className={`shrink-0 h-8 px-3 rounded-full text-xs font-semibold transition-all flex items-center shadow-xs ${
            scopeFilter === 'all' && typeFilter === 'all'
              ? 'bg-[#005a37] text-white'
              : 'bg-[#f0fdf2] text-[#131e18] hover:bg-[#dfebe1]'
          }`}
        >
          All ({totalAssetsCount})
        </button>

        <button
          type="button"
          onClick={() => onScopeFilterChange('in_scope')}
          className={`shrink-0 h-8 px-3 rounded-full text-xs font-semibold transition-all flex items-center shadow-xs ${
            scopeFilter === 'in_scope'
              ? 'bg-[#005a37] text-white'
              : 'bg-white border border-[#E5E7EB] text-[#131e18] hover:bg-[#f0fdf2]'
          }`}
        >
          In Scope ({inScopeCount})
        </button>

        <button
          type="button"
          onClick={() => onScopeFilterChange('requires_authorization')}
          className={`shrink-0 h-8 px-3 rounded-full text-xs font-semibold transition-all flex items-center shadow-xs ${
            scopeFilter === 'requires_authorization'
              ? 'bg-[#005a37] text-white'
              : 'bg-white border border-[#E5E7EB] text-[#131e18] hover:bg-[#f0fdf2]'
          }`}
        >
          Needs Auth ({requiresAuthCount})
        </button>

        <button
          type="button"
          onClick={() => onTypeFilterChange('domain')}
          className={`shrink-0 h-8 px-3 rounded-full text-xs font-semibold transition-all flex items-center shadow-xs ${
            typeFilter === 'domain'
              ? 'bg-[#005a37] text-white'
              : 'bg-white border border-[#E5E7EB] text-[#131e18] hover:bg-[#f0fdf2]'
          }`}
        >
          Apex Domains
        </button>

        <button
          type="button"
          onClick={() => onTypeFilterChange('subdomain')}
          className={`shrink-0 h-8 px-3 rounded-full text-xs font-semibold transition-all flex items-center shadow-xs ${
            typeFilter === 'subdomain'
              ? 'bg-[#005a37] text-white'
              : 'bg-white border border-[#E5E7EB] text-[#131e18] hover:bg-[#f0fdf2]'
          }`}
        >
          Subdomains
        </button>

        <button
          type="button"
          onClick={() => onTypeFilterChange('api_endpoint')}
          className={`shrink-0 h-8 px-3 rounded-full text-xs font-semibold transition-all flex items-center shadow-xs ${
            typeFilter === 'api_endpoint'
              ? 'bg-[#005a37] text-white'
              : 'bg-white border border-[#E5E7EB] text-[#131e18] hover:bg-[#f0fdf2]'
          }`}
        >
          API Endpoints
        </button>
      </div>

      {/* Active Filter Chips Bar */}
      {hasActiveFilters && (
        <div className="flex flex-wrap items-center gap-2 pt-2 border-t border-[#E5E7EB]">
          <span className="text-[11px] text-[#6f7a71] uppercase tracking-wider font-semibold mr-1">
            Active filters:
          </span>

          {search && (
            <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md bg-[#e4f1e7] text-xs text-[#131e18] font-medium border border-[#E5E7EB]">
              <span className="font-semibold text-[#005a37]">Query:</span> &quot;{search}&quot;
              <button
                type="button"
                onClick={() => onSearchChange('')}
                className="hover:text-[#ba1a1a] transition-colors p-0.5 rounded"
                aria-label="Remove search filter"
              >
                <X size={12} />
              </button>
            </span>
          )}

          {scopeFilter !== 'all' && (
            <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md bg-[#e4f1e7] text-xs text-[#131e18] font-medium border border-[#E5E7EB]">
              <span className="font-semibold text-[#005a37]">Scope:</span>{' '}
              {scopeFilter === 'in_scope' ? 'In Scope' : 'Requires Auth'}
              <button
                type="button"
                onClick={() => onScopeFilterChange('all')}
                className="hover:text-[#ba1a1a] transition-colors p-0.5 rounded"
                aria-label="Remove scope filter"
              >
                <X size={12} />
              </button>
            </span>
          )}

          {typeFilter !== 'all' && (
            <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md bg-[#e4f1e7] text-xs text-[#131e18] font-medium border border-[#E5E7EB]">
              <span className="font-semibold text-[#005a37]">Type:</span> {typeFilter}
              <button
                type="button"
                onClick={() => onTypeFilterChange('all')}
                className="hover:text-[#ba1a1a] transition-colors p-0.5 rounded"
                aria-label="Remove type filter"
              >
                <X size={12} />
              </button>
            </span>
          )}

          {statusFilter !== 'all' && (
            <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md bg-[#e4f1e7] text-xs text-[#131e18] font-medium border border-[#E5E7EB]">
              <span className="font-semibold text-[#005a37]">Status:</span> {statusFilter}
              <button
                type="button"
                onClick={() => onStatusFilterChange('all')}
                className="hover:text-[#ba1a1a] transition-colors p-0.5 rounded"
                aria-label="Remove status filter"
              >
                <X size={12} />
              </button>
            </span>
          )}

          <button
            type="button"
            onClick={onResetFilters}
            className="text-xs font-semibold text-[#005a37] hover:text-[#1B5238] hover:underline ml-2"
          >
            Reset filters
          </button>
        </div>
      )}
    </div>
  );
}
