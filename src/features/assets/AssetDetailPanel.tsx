import * as React from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  X,
  Copy,
  Check,
  ExternalLink,
  RefreshCw,
  Share2,
  Network,
  Cpu,
  Bug,
  History,
  Trash2,
  ArrowRight,
  CheckCircle,
  Lock,
  AlertTriangle,
  Globe,
} from 'lucide-react';
import { useFindings } from '@/api/hooks/useFindings';
import { useAuth } from '@/features/auth';
import { normalizeUserRole } from '@/lib/enumMappings';
import { getVersionDisplay, formatAssetType } from './AssetTable';
import { formatDate } from '@/lib/utils';
import type { Asset, Finding } from '@/api/schemas';

interface AssetDetailPanelProps {
  asset: Asset | null;
  onClose: () => void;
  isMobileModal?: boolean;
}

export function AssetDetailPanel({
  asset,
  onClose,
  isMobileModal = false,
}: AssetDetailPanelProps) {
  const navigate = useNavigate();
  const { user } = useAuth();
  const isViewer = normalizeUserRole(user?.role) === 'viewer';
  const [copied, setCopied] = React.useState(false);

  // Query associated findings for this asset
  const { data: findingsEnvelope, isLoading: findingsLoading } = useFindings(
    asset ? { assetId: asset.id } : {},
  );

  if (!asset) return null;

  const findings: Finding[] = findingsEnvelope?.data ?? [];

  const isRequiresAuth = asset.scope === 'requires_authorization';
  const versionDisplay = getVersionDisplay(asset.version);

  const copyHostname = () => {
    navigator.clipboard.writeText(asset.hostname);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const handleRunProbe = () => {
    if (isViewer) return;
    navigate(`/assessments/new?target=https://${asset.hostname}`);
  };

  const content = (
    <div className="flex flex-col h-full bg-white">
      {/* Panel Header */}
      <div className="p-5 bg-[#F8FAF8] border-b border-[#E5E7EB] shrink-0">
        <div className="flex items-start justify-between gap-3">
          <div className="flex flex-col min-w-0">
            <div className="flex items-center gap-2 flex-wrap">
              <span className="text-base sm:text-lg font-bold text-[#131e18] font-mono truncate max-w-[260px] sm:max-w-xs">
                {asset.hostname}
              </span>
              <div className="flex items-center gap-1">
                <button
                  type="button"
                  onClick={copyHostname}
                  className="p-1 hover:bg-[#e4f1e7] rounded-md text-[#6f7a71] hover:text-[#131e18] transition-colors"
                  title="Copy Hostname"
                  aria-label="Copy Hostname"
                >
                  {copied ? <Check size={16} className="text-[#26734D]" /> : <Copy size={16} />}
                </button>
                <a
                  href={`https://${asset.hostname}`}
                  target="_blank"
                  rel="noreferrer"
                  className="p-1 hover:bg-[#e4f1e7] rounded-md text-[#6f7a71] hover:text-[#131e18] transition-colors"
                  title="Open in browser"
                  aria-label={`Open https://${asset.hostname} in new tab`}
                >
                  <ExternalLink size={16} />
                </a>
              </div>
            </div>

            <div className="flex items-center gap-2 mt-2 flex-wrap">
              <span className="px-2.5 py-0.5 rounded-full bg-[#e4f1e7] text-xs font-semibold text-[#131e18]">
                {formatAssetType(asset.type)}
              </span>

              {isRequiresAuth ? (
                <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-[#FFFBEB] text-[#D97706] text-xs font-semibold">
                  <Lock size={12} className="text-[#D97706]" />
                  <span>Requires Auth (Untested)</span>
                </span>
              ) : (
                <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-[#DDF4E5] text-[#1B5238] text-xs font-semibold">
                  <CheckCircle size={12} className="text-[#26734D]" />
                  <span>In Scope</span>
                </span>
              )}

              <span className="px-2 py-0.5 rounded-md bg-white border border-[#E5E7EB] text-xs font-mono text-[#6f7a71]">
                {asset.asn ? asset.asn.split(' ')[0] : 'Node'}
              </span>
            </div>
          </div>

          <button
            type="button"
            onClick={onClose}
            className="p-2 rounded-xl text-[#6f7a71] hover:bg-[#e4f1e7] hover:text-[#131e18] transition-colors shrink-0"
            title="Close Panel"
            aria-label="Close asset details"
          >
            <X size={20} />
          </button>
        </div>

        {/* Action Buttons */}
        <div className="mt-4 flex items-center gap-2">
          {!isViewer && (
            <button
              type="button"
              onClick={handleRunProbe}
              className="flex-1 inline-flex items-center justify-center gap-1.5 py-2 px-3 rounded-xl bg-[#005a37] hover:bg-[#1B5238] text-white text-xs font-bold transition-colors shadow-xs"
            >
              <RefreshCw size={15} />
              <span>Run Fresh Probe</span>
            </button>
          )}
          <button
            type="button"
            onClick={copyHostname}
            className="inline-flex items-center justify-center p-2 rounded-xl bg-white hover:bg-[#f0fdf2] border border-[#E5E7EB] text-[#6f7a71] hover:text-[#131e18] transition-colors"
            title="Copy Hostname"
            aria-label="Copy hostname specification"
          >
            <Share2 size={16} />
          </button>
        </div>
      </div>

      {/* Panel Scrollable Body */}
      <div className="p-5 flex-1 overflow-y-auto flex flex-col gap-6">
        {/* Untested Scope Notice */}
        {isRequiresAuth && (
          <div className="p-3 bg-[#FFFBEB] border border-[#FDE68A] rounded-xl text-xs text-[#92400E] flex items-start gap-2.5">
            <Lock size={15} className="shrink-0 mt-0.5 text-[#D97706]" />
            <div className="flex flex-col gap-0.5">
              <span className="font-bold">Untested Asset (Requires Authorization)</span>
              <span className="text-[#92400E]/90 leading-relaxed">
                Discovered via DNS enumeration but outside current authorized testing perimeter. ReconShield strictly prohibits probing unverified or out-of-scope targets.
              </span>
            </div>
          </div>
        )}

        {/* Section 1: Network Topology & Metadata */}
        <div>
          <div className="flex items-center justify-between pb-2 border-b border-[#E5E7EB]">
            <h3 className="text-sm font-bold text-[#131e18] flex items-center gap-1.5">
              <Network size={16} className="text-[#26734D]" />
              <span>Network Topology &amp; Metadata</span>
            </h3>
            <span className="text-[11px] font-mono text-[#6f7a71]">
              Node: AST-{asset.id.toUpperCase()}
            </span>
          </div>

          <dl className="mt-3 grid grid-cols-2 gap-x-4 gap-y-3 text-xs">
            <div>
              <dt className="text-[11px] uppercase font-semibold text-[#6f7a71]">Resolved IPv4</dt>
              <dd className="font-mono text-[#131e18] font-bold mt-0.5">
                {asset.ip ?? 'Dynamic CNAME'}
              </dd>
            </div>

            <div>
              <dt className="text-[11px] uppercase font-semibold text-[#6f7a71]">ASN Mapping</dt>
              <dd className="text-[#131e18] mt-0.5 truncate" title={asset.asn ?? 'Unassigned'}>
                {asset.asn ?? 'Unassigned'}
              </dd>
            </div>

            <div className="col-span-2">
              <dt className="text-[11px] uppercase font-semibold text-[#6f7a71]">Reverse DNS (PTR)</dt>
              <dd className="font-mono text-[#131e18] mt-0.5 break-all text-xs bg-[#f0fdf2]/50 p-2 rounded-lg border border-[#E5E7EB]">
                {asset.reverseDns ?? (asset.ip ? `${asset.ip}.in-addr.arpa` : 'No PTR record')}
              </dd>
            </div>

            <div>
              <dt className="text-[11px] uppercase font-semibold text-[#6f7a71]">First Discovered</dt>
              <dd className="text-[#131e18] mt-0.5">
                {asset.firstDiscoveredAt ? formatDate(asset.firstDiscoveredAt) : 'Pending'}
              </dd>
            </div>

            <div>
              <dt className="text-[11px] uppercase font-semibold text-[#6f7a71]">Last Assessed</dt>
              <dd className="text-[#131e18] mt-0.5">
                {asset.lastAssessedAt ? formatDate(asset.lastAssessedAt) : 'Not yet assessed'}
              </dd>
            </div>

            <div className="col-span-2 pt-1">
              <dt className="text-[11px] uppercase font-semibold text-[#6f7a71]">Scope Authorization</dt>
              <dd className="font-mono text-xs text-[#1B5238] bg-[#DDF4E5] px-2.5 py-1 rounded-lg inline-block mt-1 font-semibold">
                {asset.scopeToken ?? (asset.scope === 'in_scope' ? 'Authorized in Scope' : 'Authorization Required')}
              </dd>
            </div>
          </dl>
        </div>

        {/* Section 2: Detected Services & Ports */}
        <div>
          <div className="flex items-center justify-between pb-2 border-b border-[#E5E7EB]">
            <h3 className="text-sm font-bold text-[#131e18] flex items-center gap-1.5">
              <Cpu size={16} className="text-[#26734D]" />
              <span>Detected Services &amp; Ports ({asset.ports?.length ?? 2})</span>
            </h3>
            <span className="text-xs text-[#1B5238] font-bold">
              {asset.status === 'active' ? 'Active' : asset.status}
            </span>
          </div>

          <div className="mt-3 flex flex-col gap-2.5">
            {/* Primary Port 443 / HTTPS */}
            <div className="p-3 rounded-xl bg-white border border-[#E5E7EB] flex flex-col gap-1.5 shadow-2xs">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <span className={`w-2 h-2 rounded-full ${asset.findingsCount > 0 ? 'bg-[#ba1a1a]' : 'bg-[#26734D]'}`} />
                  <span className="font-mono font-bold text-[#131e18] text-xs">Port 443 / TCP</span>
                  <span className="px-1.5 py-0.5 rounded bg-[#e4f1e7] text-[10px] text-[#131e18] font-semibold">
                    {asset.service ?? 'HTTPS'}
                  </span>
                </div>
                <span className="text-[11px] font-semibold text-[#6f7a71]">
                  Version: <span className={versionDisplay === 'Unknown' ? 'italic font-normal' : 'font-bold text-[#131e18]'}>{versionDisplay}</span>
                </span>
              </div>
              <p className="text-[11px] text-[#6f7a71]">
                Protocols: TLS 1.3, TLS 1.2 • ALPN: h2, http/1.1 • Cipher: ECDHE-RSA-AES256-GCM-SHA384
              </p>
              {asset.technologies && asset.technologies.length > 0 && (
                <div className="flex items-center gap-1 flex-wrap mt-1">
                  {asset.technologies.map((tech) => (
                    <span key={tech} className="px-2 py-0.5 rounded bg-[#F8FAF8] border border-[#E5E7EB] text-[10px] font-mono text-[#6f7a71]">
                      {tech}
                    </span>
                  ))}
                </div>
              )}
            </div>

            {/* Secondary Port 80 / HTTP */}
            <div className="p-3 rounded-xl bg-white border border-[#E5E7EB] flex flex-col gap-1.5 shadow-2xs">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <span className="w-2 h-2 rounded-full bg-[#26734D]" />
                  <span className="font-mono font-bold text-[#131e18] text-xs">Port 80 / TCP</span>
                  <span className="px-1.5 py-0.5 rounded bg-[#e4f1e7] text-[10px] text-[#131e18] font-semibold">
                    HTTP
                  </span>
                </div>
                <span className="text-[11px] font-semibold text-[#1B5238]">Active (Redirect)</span>
              </div>
              <p className="text-[11px] text-[#6f7a71]">
                Response: 301 Moved Permanently • Redirect target: https://{asset.hostname}/
              </p>
            </div>
          </div>
        </div>

        {/* Section 3: Associated Findings */}
        <div>
          <div className="flex items-center justify-between pb-2 border-b border-[#E5E7EB]">
            <h3 className="text-sm font-bold text-[#131e18] flex items-center gap-1.5">
              <Bug size={16} className="text-[#991B1B]" />
              <span>Associated Findings ({findings.length > 0 ? findings.length : asset.findingsCount})</span>
            </h3>
            {asset.findingsCount > 0 && (
              <span className="inline-flex items-center gap-1 text-[11px] px-2 py-0.5 rounded-full bg-[#FEE2E2] text-[#991B1B] font-bold">
                {asset.findingsCount} Active
              </span>
            )}
          </div>

          <div className="mt-3 flex flex-col gap-3">
            {findings.length > 0 ? (
              findings.map((f) => (
                <div
                  key={f.id}
                  className="p-3.5 rounded-xl bg-[#FFF5F5] border border-[#FCA5A5] flex flex-col gap-2"
                >
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <span className="text-[11px] font-mono text-[#991B1B] font-bold">
                        {f.id.toUpperCase()} • {f.cve ?? 'CWE-298'}
                      </span>
                      <h4 className="text-xs font-bold text-[#131e18] mt-0.5">
                        {f.title}
                      </h4>
                    </div>
                    <span className="px-2 py-0.5 rounded bg-[#991B1B] text-white text-[10px] font-bold uppercase shrink-0">
                      CVSS {f.cvss ?? 7.5}
                    </span>
                  </div>

                  {f.impact && (
                    <p className="text-[11px] text-[#3f4942] line-clamp-2">
                      {f.impact}
                    </p>
                  )}

                  <div className="pt-2 flex items-center justify-between border-t border-[#FCA5A5]/40 text-xs">
                    <span className="text-[10px] font-mono text-[#6f7a71]">
                      Target: {f.endpoint ?? `${asset.hostname}:443`}
                    </span>
                    <Link
                      to={`/vulnerabilities/${f.id}`}
                      className="text-xs font-bold text-[#991B1B] hover:text-[#7F1D1D] inline-flex items-center gap-1 hover:underline"
                    >
                      <span>View Finding Details</span>
                      <ArrowRight size={14} />
                    </Link>
                  </div>
                </div>
              ))
            ) : findingsLoading ? (
              <div className="p-4 rounded-xl bg-[#F8FAF8] border border-[#E5E7EB] text-center text-xs text-[#6f7a71]">
                Loading associated findings...
              </div>
            ) : (
              <div className="p-4 rounded-xl bg-[#f0fdf2] border border-[#E5E7EB] text-center">
                <CheckCircle size={24} className="text-[#26734D] mx-auto mb-1" />
                <p className="text-xs font-bold text-[#131e18]">0 Vulnerabilities Discovered</p>
                <p className="text-[11px] text-[#6f7a71] mt-0.5">
                  No active exposure points recorded for this node.
                </p>
              </div>
            )}
          </div>
        </div>

        {/* Section 4: Assessment History */}
        <div>
          <div className="flex items-center justify-between pb-2 border-b border-[#E5E7EB]">
            <h3 className="text-sm font-bold text-[#131e18] flex items-center gap-1.5">
              <History size={16} className="text-[#6f7a71]" />
              <span>Assessment History</span>
            </h3>
            <span className="text-[11px] font-mono text-[#6f7a71]">Scan: RS-2026-0024</span>
          </div>

          <div className="mt-3 p-3 rounded-xl bg-[#F8FAF8] border border-[#E5E7EB] flex items-center justify-between">
            <div className="flex items-center gap-3">
              <div className="w-8 h-8 rounded-lg bg-[#DDF4E5] text-[#1B5238] flex items-center justify-center shrink-0">
                <CheckCircle size={16} />
              </div>
              <div>
                <div className="text-xs font-bold text-[#131e18]">Basic Website Security Check</div>
                <div className="text-[11px] text-[#6f7a71]">
                  Completed {asset.lastAssessedAt ? formatDate(asset.lastAssessedAt) : 'May 24, 2026 at 14:41 UTC'}
                </div>
              </div>
            </div>
            <Link
              to="/assessments/a-001"
              className="text-xs font-bold text-[#005a37] hover:underline inline-flex items-center gap-0.5"
            >
              <span>Scan Details</span>
              <ArrowRight size={14} />
            </Link>
          </div>
        </div>
      </div>

      {/* Sticky Bottom Footer */}
      <div className="p-4 bg-[#F8FAF8] border-t border-[#E5E7EB] flex items-center justify-between text-xs shrink-0">
        <span className="text-[#6f7a71]">Node tracked since May 2026</span>
        <button
          type="button"
          onClick={() => {
            if (confirm(`Decommission asset node "${asset.hostname}" from authorized inventory?`)) {
              onClose();
            }
          }}
          className="text-xs font-semibold text-[#6f7a71] hover:text-[#ba1a1a] transition-colors flex items-center gap-1"
        >
          <Trash2 size={15} />
          <span>Decommission Node</span>
        </button>
      </div>
    </div>
  );

  // If mobile modal, wrap in fixed full-screen modal
  if (isMobileModal) {
    return (
      <div
        role="dialog"
        aria-modal="true"
        aria-label={`Asset details for ${asset.hostname}`}
        className="fixed inset-0 z-50 bg-black/50 backdrop-blur-xs flex flex-col justify-end lg:hidden animate-in fade-in duration-200"
      >
        <div
          className="bg-white w-full h-[92vh] rounded-t-3xl overflow-hidden flex flex-col shadow-2xl animate-in slide-in-from-bottom duration-200"
          onClick={(e) => e.stopPropagation()}
        >
          {content}
        </div>
      </div>
    );
  }

  // Desktop side panel container (Span 5 on lg)
  return (
    <div className="hidden lg:flex lg:col-span-5 bg-white rounded-2xl border border-[#E5E7EB] shadow-md flex-col overflow-hidden sticky top-20 max-h-[calc(100vh-100px)]">
      {content}
    </div>
  );
}
