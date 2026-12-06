import * as React from 'react';
import { Layers, Globe, Server, Terminal, TrendingUp, AlertTriangle } from 'lucide-react';
import type { Asset } from '@/api/schemas';

interface AssetMetricsProps {
  assets: Asset[];
  totalDiscovered?: number;
}

export function AssetMetrics({ assets, totalDiscovered }: AssetMetricsProps) {
  const totalCount = totalDiscovered ?? assets.length;
  const domainCount = React.useMemo(() => {
    return assets.filter((a) => a.type === 'domain' || a.type === 'subdomain').length;
  }, [assets]);

  const hostsCount = React.useMemo(() => {
    return new Set(assets.map((a) => a.ip).filter(Boolean)).size;
  }, [assets]);

  const servicesCount = React.useMemo(() => {
    return assets.reduce((sum, a) => sum + (a.ports?.length ?? (a.service ? 1 : 0)), 0);
  }, [assets]);

  const totalFindings = React.useMemo(() => {
    return assets.reduce((sum, a) => sum + (a.findingsCount ?? 0), 0);
  }, [assets]);

  return (
    <div>
      {/* Desktop 4-column Bento Cards (md:grid) */}
      <div className="hidden md:grid grid-cols-2 xl:grid-cols-4 gap-4">
        {/* Total Assets */}
        <div className="bg-white rounded-2xl p-6 border border-[#E5E7EB] shadow-xs flex flex-col justify-between relative overflow-hidden group hover:shadow-sm transition-shadow">
          <div className="flex items-start justify-between">
            <div>
              <span className="text-xs uppercase tracking-wider text-[#6f7a71] font-semibold">
                Total Assets
              </span>
              <div className="text-4xl font-bold text-[#131e18] mt-1 tracking-tight">
                {totalCount}
              </div>
            </div>
            <div className="w-11 h-11 rounded-xl bg-[#e4f1e7] flex items-center justify-center text-[#005a37] shrink-0">
              <Layers size={22} />
            </div>
          </div>
          <div className="mt-4 flex items-center justify-between pt-3 border-t border-[#E5E7EB]">
            <span className="text-xs text-[#6f7a71] truncate">Discovered inventory items</span>
            <span className="inline-flex items-center gap-1 text-xs font-semibold px-2 py-0.5 rounded-full bg-[#DDF4E5] text-[#1B5238] shrink-0">
              <TrendingUp size={12} />
              {totalCount > 0 ? `${totalCount} active` : '0 discovered'}
            </span>
          </div>
        </div>

        {/* Domains & Subdomains */}
        <div className="bg-white rounded-2xl p-6 border border-[#E5E7EB] shadow-xs flex flex-col justify-between relative overflow-hidden group hover:shadow-sm transition-shadow">
          <div className="flex items-start justify-between">
            <div>
              <span className="text-xs uppercase tracking-wider text-[#6f7a71] font-semibold">
                Domains &amp; Subdomains
              </span>
              <div className="text-4xl font-bold text-[#131e18] mt-1 tracking-tight">
                {domainCount}
              </div>
            </div>
            <div className="w-11 h-11 rounded-xl bg-[#e4f1e7] flex items-center justify-center text-[#005a37] shrink-0">
              <Globe size={22} />
            </div>
          </div>
          <div className="mt-4 flex items-center justify-between pt-3 border-t border-[#E5E7EB]">
            <span className="text-xs text-[#6f7a71] truncate">DNS hostnames mapped</span>
            <span className="font-mono text-xs text-[#6f7a71]">{domainCount} hostnames</span>
          </div>
        </div>

        {/* Hosts Identified */}
        <div className="bg-white rounded-2xl p-6 border border-[#E5E7EB] shadow-xs flex flex-col justify-between relative overflow-hidden group hover:shadow-sm transition-shadow">
          <div className="flex items-start justify-between">
            <div>
              <span className="text-xs uppercase tracking-wider text-[#6f7a71] font-semibold">
                Hosts Identified
              </span>
              <div className="text-4xl font-bold text-[#131e18] mt-1 tracking-tight">
                {hostsCount}
              </div>
            </div>
            <div className="w-11 h-11 rounded-xl bg-[#e4f1e7] flex items-center justify-center text-[#005a37] shrink-0">
              <Server size={22} />
            </div>
          </div>
          <div className="mt-4 flex items-center justify-between pt-3 border-t border-[#E5E7EB]">
            <span className="text-xs text-[#6f7a71] truncate">Unique IPv4 / IPv6 nodes</span>
            <span className="text-xs font-semibold text-[#1B5238] flex items-center gap-1.5">
              <span className="w-1.5 h-1.5 rounded-full bg-[#26734D]" />
              100% Resolved
            </span>
          </div>
        </div>

        {/* Services Detected */}
        <div className="bg-white rounded-2xl p-6 border border-[#E5E7EB] shadow-xs flex flex-col justify-between relative overflow-hidden group hover:shadow-sm transition-shadow">
          <div className="flex items-start justify-between">
            <div>
              <span className="text-xs uppercase tracking-wider text-[#6f7a71] font-semibold">
                Services Detected
              </span>
              <div className="text-4xl font-bold text-[#131e18] mt-1 tracking-tight">
                {servicesCount}
              </div>
            </div>
            <div className="w-11 h-11 rounded-xl bg-[#e4f1e7] flex items-center justify-center text-[#005a37] shrink-0">
              <Terminal size={22} />
            </div>
          </div>
          <div className="mt-4 flex items-center justify-between pt-3 border-t border-[#E5E7EB]">
            <span className="text-xs text-[#6f7a71] truncate">Active open port listeners</span>
            {totalFindings > 0 ? (
              <span className="font-mono text-xs text-[#991B1B] font-semibold flex items-center gap-1">
                <AlertTriangle size={13} className="text-[#991B1B]" />
                {totalFindings} Findings
              </span>
            ) : (
              <span className="text-xs font-semibold text-[#1B5238]">Perimeter Secure</span>
            )}
          </div>
        </div>
      </div>

      {/* Mobile 2x2 Bento Grid (md:hidden) */}
      <div className="grid grid-cols-2 gap-3 md:hidden">
        {/* Total Assets (Dark Green Accent) */}
        <div className="bg-[#005a37] text-white rounded-2xl p-4 shadow-xs flex flex-col justify-between min-h-[104px]">
          <div className="flex items-center justify-between">
            <span className="text-xs uppercase tracking-wider text-[#a8f5c6] font-semibold">
              Total Assets
            </span>
            <Layers size={18} className="text-[#a8f5c6]" />
          </div>
          <div className="flex items-baseline gap-2 mt-2">
            <span className="text-3xl font-bold leading-none">{totalCount}</span>
            <span className="text-[11px] text-[#a8f5c6] font-medium">100% indexed</span>
          </div>
        </div>

        {/* Domains & Subdomains */}
        <div className="bg-white text-[#131e18] rounded-2xl p-4 border border-[#E5E7EB] shadow-xs flex flex-col justify-between min-h-[104px]">
          <div className="flex items-center justify-between">
            <span className="text-xs uppercase tracking-wider text-[#6f7a71] font-semibold">
              Domains
            </span>
            <Globe size={18} className="text-[#005a37]" />
          </div>
          <div className="flex items-baseline gap-2 mt-2">
            <span className="text-2xl font-bold">{domainCount}</span>
            <span className="text-[11px] text-[#6f7a71]">Apex &amp; subs</span>
          </div>
        </div>

        {/* Hosts Identified */}
        <div className="bg-white text-[#131e18] rounded-2xl p-4 border border-[#E5E7EB] shadow-xs flex flex-col justify-between min-h-[104px]">
          <div className="flex items-center justify-between">
            <span className="text-xs uppercase tracking-wider text-[#6f7a71] font-semibold">
              Hosts
            </span>
            <Server size={18} className="text-[#005a37]" />
          </div>
          <div className="flex items-baseline gap-2 mt-2">
            <span className="text-2xl font-bold">{hostsCount}</span>
            <span className="text-[11px] text-[#6f7a71]">IPv4 nodes</span>
          </div>
        </div>

        {/* Services Detected */}
        <div className="bg-white text-[#131e18] rounded-2xl p-4 border border-[#E5E7EB] shadow-xs flex flex-col justify-between min-h-[104px]">
          <div className="flex items-center justify-between">
            <span className="text-xs uppercase tracking-wider text-[#6f7a71] font-semibold">
              Services
            </span>
            <Terminal size={18} className="text-[#005a37]" />
          </div>
          <div className="flex items-baseline gap-2 mt-2">
            <span className="text-2xl font-bold">{servicesCount}</span>
            <span className="text-[11px] text-[#6f7a71]">Ports open</span>
          </div>
        </div>
      </div>
    </div>
  );
}
