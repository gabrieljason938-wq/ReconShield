import * as React from 'react';
import {
  Globe,
  Server,
  Code,
  Mail,
  Cloud,
  Key,
  Database,
  CheckCircle,
  Lock,
  ChevronRight,
  ShieldAlert,
} from 'lucide-react';
import { Tooltip } from '@/components/ui/Tooltip';
import type { Asset, AssetType } from '@/api/schemas';

interface AssetTableProps {
  assets: Asset[];
  selectedAssetId?: string;
  onSelectAsset: (asset: Asset) => void;
  selectedIds: string[];
  onToggleSelectId: (id: string) => void;
  onToggleSelectAll: () => void;
}

export function getVersionDisplay(version?: string | null): string {
  if (!version || version.trim() === '' || version.toLowerCase() === 'unknown') {
    return 'Unknown';
  }
  return version;
}

export function getAssetIcon(type: AssetType, hostname: string) {
  if (hostname.includes('mail')) return <Mail size={18} className="text-[#6f7a71]" />;
  if (hostname.includes('vpn') || hostname.includes('auth')) return <Key size={18} className="text-[#6f7a71]" />;
  if (hostname.includes('cdn')) return <Cloud size={18} className="text-[#6f7a71]" />;
  if (hostname.includes('db') || hostname.includes('database')) return <Database size={18} className="text-[#6f7a71]" />;
  if (type === 'api_endpoint') return <Code size={18} className="text-[#6f7a71]" />;
  if (type === 'ip') return <Server size={18} className="text-[#6f7a71]" />;
  if (type === 'domain') return <Globe size={18} className="text-[#6f7a71]" />;
  return <Server size={18} className="text-[#26734D]" />;
}

export function formatAssetType(type: AssetType): string {
  switch (type) {
    case 'domain':
      return 'Primary Domain';
    case 'subdomain':
      return 'Subdomain';
    case 'api_endpoint':
      return 'REST API';
    case 'ip':
      return 'IP Address';
    case 'url':
      return 'URL';
    case 'cloud_resource':
      return 'Cloud Resource';
    default:
      return type;
  }
}

export function AssetTable({
  assets,
  selectedAssetId,
  onSelectAsset,
  selectedIds,
  onToggleSelectId,
  onToggleSelectAll,
}: AssetTableProps) {
  const allSelected = assets.length > 0 && selectedIds.length === assets.length;

  return (
    <div className="bg-white rounded-2xl border border-[#E5E7EB] shadow-xs overflow-hidden flex flex-col">
      {/* Table Top Meta Bar */}
      <div className="px-4 py-3 bg-[#F8FAF8] border-b border-[#E5E7EB] flex items-center justify-between text-xs">
        <div className="flex items-center gap-2">
          <input
            type="checkbox"
            checked={allSelected}
            onChange={onToggleSelectAll}
            aria-label="Select all assets on this page"
            className="rounded border-[#E5E7EB] text-[#005a37] focus:ring-[#005a37] w-4 h-4 cursor-pointer"
          />
          <span className="font-semibold text-[#131e18]">
            {selectedIds.length} of {assets.length} selected
          </span>
        </div>
        <div className="flex items-center gap-2">
          <span className="text-[#6f7a71]">Click any row to inspect diagnostics</span>
        </div>
      </div>

      {/* Table Content */}
      <div className="overflow-x-auto">
        <table className="w-full text-left border-collapse" aria-label="Asset inventory table">
          <thead>
            <tr className="bg-[#F8FAF8] border-b border-[#E5E7EB] text-[#6f7a71] text-[11px] uppercase tracking-wider font-semibold">
              <th scope="col" className="py-3 px-4 w-10">
                <span className="sr-only">Select</span>
              </th>
              <th scope="col" className="py-3 px-4">Hostname / FQDN</th>
              <th scope="col" className="py-3 px-3">IP Address</th>
              <th scope="col" className="py-3 px-3">Type</th>
              <th scope="col" className="py-3 px-3">Service &amp; Port</th>
              <th scope="col" className="py-3 px-3">Findings</th>
              <th scope="col" className="py-3 px-3">Scope</th>
              <th scope="col" className="py-3 pr-4 text-right">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#E5E7EB] text-xs text-[#131e18]">
            {assets.map((asset) => {
              const isSelected = asset.id === selectedAssetId;
              const isChecked = selectedIds.includes(asset.id);
              const versionDisplay = getVersionDisplay(asset.version);
              const isRequiresAuth = asset.scope === 'requires_authorization';

              return (
                <tr
                  key={asset.id}
                  onClick={() => onSelectAsset(asset)}
                  className={`transition-colors cursor-pointer ${
                    isSelected
                      ? 'bg-[#EDF8F0] border-l-4 border-l-[#26734D]'
                      : 'hover:bg-[#F8FAF8]'
                  }`}
                >
                  {/* Checkbox */}
                  <td
                    className="py-3.5 px-4"
                    onClick={(e) => {
                      e.stopPropagation();
                      onToggleSelectId(asset.id);
                    }}
                  >
                    <input
                      type="checkbox"
                      checked={isChecked}
                      onChange={() => onToggleSelectId(asset.id)}
                      aria-label={`Select asset ${asset.hostname}`}
                      className="rounded border-[#E5E7EB] text-[#005a37] focus:ring-[#005a37] w-4 h-4 cursor-pointer"
                    />
                  </td>

                  {/* Hostname / Service */}
                  <td className="py-3.5 px-4">
                    <div className="flex items-center gap-2.5">
                      <div className="shrink-0">{getAssetIcon(asset.type, asset.hostname)}</div>
                      <div className="flex flex-col min-w-0">
                        <span className="font-semibold text-[#131e18] font-mono truncate max-w-[220px]">
                          {asset.hostname}
                        </span>
                        <span className="text-[11px] text-[#6f7a71]">
                          {asset.service ? `${asset.service} ${versionDisplay}` : `Version: ${versionDisplay}`}
                        </span>
                      </div>
                    </div>
                  </td>

                  {/* IP Address */}
                  <td className="py-3.5 px-3 font-mono text-[#6f7a71]">
                    {asset.ip ?? '—'}
                  </td>

                  {/* Type */}
                  <td className="py-3.5 px-3">
                    <span className="px-2 py-0.5 rounded-md bg-[#e4f1e7] text-[#131e18] font-semibold text-[11px]">
                      {formatAssetType(asset.type)}
                    </span>
                  </td>

                  {/* Service & Port */}
                  <td className="py-3.5 px-3">
                    <div className="flex items-center gap-1 font-mono text-xs">
                      <span className="text-[#26734D] font-semibold">
                        {asset.service ?? 'TCP'}
                      </span>
                      <span className="text-[#6f7a71]">
                        {asset.ports && asset.ports.length > 0 ? asset.ports.join(', ') : '443'}
                      </span>
                    </div>
                  </td>

                  {/* Findings */}
                  <td className="py-3.5 px-3">
                    {asset.findingsCount > 0 ? (
                      <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-bold ${
                        (asset.riskScore ?? 0) >= 70
                          ? 'bg-[#FEE2E2] text-[#991B1B]'
                          : 'bg-[#FEF3C7] text-[#92400E]'
                      }`}>
                        <span
                          className={`w-1.5 h-1.5 rounded-full ${
                            (asset.riskScore ?? 0) >= 70 ? 'bg-[#991B1B]' : 'bg-[#92400E]'
                          }`}
                        />
                        {asset.findingsCount} {asset.findingsCount === 1 ? 'Finding' : 'Findings'}
                      </span>
                    ) : (
                      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-[#DDF4E5] text-[#1B5238] text-[11px] font-semibold">
                        0 Findings
                      </span>
                    )}
                  </td>

                  {/* Scope Indicator Column with Tooltip */}
                  <td className="py-3.5 px-3">
                    {isRequiresAuth ? (
                      <Tooltip
                        content="Out of current assessment mandate — requires signed SOW. Asset remains completely untested."
                        position="top"
                      >
                        <span
                          tabIndex={0}
                          className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-[#FFFBEB] text-[#D97706] text-[11px] font-semibold cursor-help focus:outline-none focus:ring-2 focus:ring-[#D97706]"
                          aria-label="Requires authorization: Out of current assessment mandate — requires signed SOW. Untested."
                        >
                          <Lock size={13} className="text-[#D97706]" />
                          <span>Requires Auth (Untested)</span>
                        </span>
                      </Tooltip>
                    ) : (
                      <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-[#DDF4E5] text-[#1B5238] text-[11px] font-semibold">
                        <CheckCircle size={13} className="text-[#26734D]" />
                        <span>In Scope</span>
                      </span>
                    )}
                  </td>

                  {/* Action */}
                  <td className="py-3.5 pr-4 text-right">
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        onSelectAsset(asset);
                      }}
                      aria-label={`Inspect ${asset.hostname}`}
                      className={`p-1 rounded-md transition-colors ${
                        isSelected
                          ? 'bg-[#26734D] text-white'
                          : 'text-[#6f7a71] hover:text-[#131e18] hover:bg-[#e4f1e7]'
                      }`}
                    >
                      <ChevronRight size={18} />
                    </button>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
