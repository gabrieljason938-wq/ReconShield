import * as React from 'react';
import {
  CheckCircle,
  Lock,
  ChevronDown,
  ChevronUp,
  ArrowRight,
  RefreshCw,
  AlertTriangle,
  Globe,
  Copy,
  Check,
} from 'lucide-react';
import { getVersionDisplay, formatAssetType } from './AssetTable';
import { formatDate } from '@/lib/utils';
import type { Asset } from '@/api/schemas';

interface AssetMobileCardProps {
  asset: Asset;
  isExpanded: boolean;
  onToggleExpand: () => void;
  onOpenDetail: (asset: Asset) => void;
}

export function AssetMobileCard({
  asset,
  isExpanded,
  onToggleExpand,
  onOpenDetail,
}: AssetMobileCardProps) {
  const [copiedIp, setCopiedIp] = React.useState(false);
  const isRequiresAuth = asset.scope === 'requires_authorization';
  const versionDisplay = getVersionDisplay(asset.version);
  const cardId = `asset-card-details-${asset.id}`;

  const copyIp = (e: React.MouseEvent) => {
    e.stopPropagation();
    if (asset.ip) {
      navigator.clipboard.writeText(asset.ip);
      setCopiedIp(true);
      setTimeout(() => setCopiedIp(false), 2000);
    }
  };

  return (
    <div className="bg-white rounded-2xl shadow-xs border border-[#E5E7EB] transition-all overflow-hidden">
      {/* Card Header — Most important fields first */}
      <div
        onClick={onToggleExpand}
        className="p-4 cursor-pointer select-none bg-white hover:bg-[#F8FAF8] transition-colors"
      >
        <div className="flex items-start justify-between gap-3">
          <div className="min-w-0 flex-1">
            {/* Field 1 & 2: Scope & Findings Badges first */}
            <div className="flex items-center gap-1.5 flex-wrap mb-1.5">
              {isRequiresAuth ? (
                <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-[#FFFBEB] text-[#D97706] text-[11px] font-bold uppercase tracking-wider">
                  <Lock size={12} className="text-[#D97706]" />
                  <span>Requires Auth (Untested)</span>
                </span>
              ) : (
                <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-[#DDF4E5] text-[#1B5238] text-[11px] font-bold uppercase tracking-wider">
                  <CheckCircle size={12} className="text-[#26734D]" />
                  <span>In Scope</span>
                </span>
              )}

              {asset.findingsCount > 0 ? (
                <span className={`inline-flex items-center px-2 py-0.5 rounded-full text-[11px] font-semibold ${
                  (asset.riskScore ?? 0) >= 70
                    ? 'bg-[#FEE2E2] text-[#991B1B]'
                    : 'bg-[#FEF3C7] text-[#92400E]'
                }`}>
                  {asset.findingsCount} Findings
                </span>
              ) : (
                <span className="inline-flex items-center px-2 py-0.5 rounded-full bg-[#DDF4E5] text-[#1B5238] text-[11px] font-semibold">
                  0 Findings
                </span>
              )}
            </div>

            {/* Field 3: Hostname */}
            <h2 className="text-sm font-bold text-[#131e18] font-mono truncate">
              {asset.hostname}
            </h2>

            {/* Field 4: Type Description */}
            <p className="text-xs text-[#6f7a71] flex items-center gap-1 mt-0.5">
              <Globe size={13} className="text-[#6f7a71]" />
              <span>{formatAssetType(asset.type)}</span>
            </p>
          </div>

          {/* Accessible Disclosure Button */}
          <button
            type="button"
            aria-expanded={isExpanded}
            aria-controls={cardId}
            aria-label={
              isExpanded
                ? `Collapse details for ${asset.hostname}`
                : `Expand details for ${asset.hostname}`
            }
            onClick={(e) => {
              e.stopPropagation();
              onToggleExpand();
            }}
            className="w-11 h-11 -mr-2 -mt-1 flex items-center justify-center rounded-xl text-[#6f7a71] hover:text-[#131e18] hover:bg-[#e4f1e7] active:scale-95 transition-all"
          >
            {isExpanded ? (
              <ChevronUp size={22} className="text-[#005a37]" />
            ) : (
              <ChevronDown size={22} />
            )}
          </button>
        </div>
      </div>

      {/* Expanded Detailed Telemetry Panel */}
      {isExpanded && (
        <div
          id={cardId}
          className="p-4 pt-1 border-t border-[#E5E7EB] bg-[#F8FAF8] flex flex-col gap-3 animate-in fade-in duration-150"
        >
          {/* Network & Target Strip */}
          <div className="p-3 bg-white rounded-xl border border-[#E5E7EB] flex items-center justify-between">
            <div className="min-w-0">
              <div className="text-[11px] text-[#6f7a71] uppercase font-semibold">IP &amp; Ports</div>
              <div className="text-xs font-mono font-medium text-[#131e18] truncate mt-0.5">
                {asset.ip ?? 'No IPv4 mapped'}
                <span className="text-[#6f7a71] font-normal ml-1">
                  (Port {asset.ports && asset.ports.length > 0 ? asset.ports.join(', ') : '443'})
                </span>
              </div>
            </div>
            {asset.ip && (
              <button
                type="button"
                onClick={copyIp}
                aria-label="Copy IP address"
                className="h-9 w-9 flex items-center justify-center rounded-lg bg-[#f0fdf2] hover:bg-[#dfebe1] text-[#005a37] shadow-2xs transition-colors"
                title="Copy IP"
              >
                {copiedIp ? <Check size={16} className="text-[#26734D]" /> : <Copy size={16} />}
              </button>
            )}
          </div>

          {/* 2x2 Attribute Matrix Grid */}
          <div className="grid grid-cols-2 gap-2 text-left">
            {/* Detected Service */}
            <div className="p-2.5 rounded-xl bg-white border border-[#E5E7EB]">
              <span className="text-[10px] text-[#6f7a71] uppercase block font-semibold mb-0.5">
                Detected Service
              </span>
              <span className="text-xs text-[#131e18] font-medium leading-snug block truncate">
                {asset.service ?? 'Not identified'}
              </span>
            </div>

            {/* Version Info (Show 'Unknown' for unidentified) */}
            <div className="p-2.5 rounded-xl bg-white border border-[#E5E7EB]">
              <span className="text-[10px] text-[#6f7a71] uppercase block font-semibold mb-0.5">
                Version Info
              </span>
              <span className={`text-xs font-medium leading-snug block truncate ${
                versionDisplay === 'Unknown' ? 'text-[#6f7a71] italic' : 'text-[#131e18]'
              }`}>
                {versionDisplay}
              </span>
            </div>

            {/* Cloud / ASN */}
            <div className="p-2.5 rounded-xl bg-white border border-[#E5E7EB]">
              <span className="text-[10px] text-[#6f7a71] uppercase block font-semibold mb-0.5">
                Provider / ASN
              </span>
              <span className="text-xs text-[#131e18] font-medium leading-snug block truncate">
                {asset.asn ?? 'Edge Cloud / Host'}
              </span>
            </div>

            {/* Last Assessed */}
            <div className="p-2.5 rounded-xl bg-white border border-[#E5E7EB]">
              <span className="text-[10px] text-[#6f7a71] uppercase block font-semibold mb-0.5">
                Last Scanned
              </span>
              <span className="text-xs text-[#131e18] font-medium leading-snug block truncate">
                {asset.lastAssessedAt ? formatDate(asset.lastAssessedAt) : 'Never'}
              </span>
            </div>
          </div>

          {/* Alert Notification Box if findings exist */}
          {asset.findingsCount > 0 && (
            <div className="p-3 rounded-xl bg-[#FFF5F5] border border-[#FCA5A5] flex items-center justify-between text-xs">
              <div className="flex items-center gap-2">
                <AlertTriangle size={16} className="text-[#991B1B]" />
                <span className="font-semibold text-[#991B1B]">
                  {asset.findingsCount} Active {asset.findingsCount === 1 ? 'Finding' : 'Findings'}
                </span>
              </div>
              <span className="text-[11px] font-bold uppercase tracking-wider text-[#991B1B]">
                Risk Score {asset.riskScore ?? 45}
              </span>
            </div>
          )}

          {/* Action Strip */}
          <div className="pt-1 flex items-center gap-2">
            <button
              type="button"
              onClick={() => onOpenDetail(asset)}
              className="flex-1 h-11 px-4 rounded-xl bg-[#005a37] hover:bg-[#1B5238] text-white text-xs font-bold flex items-center justify-center gap-1.5 shadow-xs transition-colors"
            >
              <span>View Asset Details</span>
              <ArrowRight size={16} />
            </button>
            <button
              type="button"
              aria-label="Re-scan Asset"
              className="h-11 w-11 shrink-0 rounded-xl bg-white border border-[#E5E7EB] text-[#131e18] flex items-center justify-center hover:bg-[#e4f1e7] transition-colors"
              title="Re-scan Asset"
            >
              <RefreshCw size={17} />
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
