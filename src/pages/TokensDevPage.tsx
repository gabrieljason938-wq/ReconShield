import { useState } from 'react';
import { Link } from 'react-router-dom';
import {
  XCircle,
  ShieldAlert,
  AlertTriangle,
  Info,
  CheckCircle2,
  Clock,
  Loader2,
  Ban,
  ArrowRight,
  Copy,
  Check,
  Shield,
  Search,
  Lock,
  Layers,
  Palette,
  Type,
  Maximize2,
  Sliders,
  CheckSquare,
} from 'lucide-react';
import { SeverityBadge, StatusBadge, DemoBadge, TargetBadge } from '../components/ui/Badge';
import type { Severity, Status } from '../types';

export default function TokensDevPage() {
  const [copiedToken, setCopiedToken] = useState<string | null>(null);
  const [severityMode, setSeverityMode] = useState<'wcag' | 'stitch-raw'>('wcag');

  const copyToClipboard = (text: string, label: string) => {
    navigator.clipboard.writeText(text);
    setCopiedToken(label);
    setTimeout(() => setCopiedToken(null), 2000);
  };

  const brandSwatches = [
    { name: 'Forest Green', hex: '#1B5238', role: 'Deep brand anchoring, high-level headers, high-emphasis focal elements', contrastOnWhite: '9.09:1', varName: '--color-brand-forest' },
    { name: 'Action Green', hex: '#26734D', role: 'Primary calls-to-action, active indicators, verified pass states', contrastOnWhite: '5.77:1', varName: '--color-brand-action' },
    { name: 'Sage Accent', hex: '#4E9F76', role: 'Secondary controls, decorative accents, mid-tier progress indicators', contrastOnWhite: '3.21:1', varName: '--color-brand-sage' },
    { name: 'Soft Mint', hex: '#DDF4E5', role: 'Active selections, focused states, and safe status backdrops', contrastOnWhite: '1.24:1 (fill)', varName: '--color-brand-soft-mint' },
    { name: 'Pale Mint', hex: '#EDF8F0', role: 'Subtle hover highlights and ambient badge fills', contrastOnWhite: '1.08:1 (fill)', varName: '--color-brand-pale-mint' },
  ];

  const neutralSwatches = [
    { name: 'App Canvas', hex: '#F4F5F7', role: 'Neutral, low-strain cool background preventing glare', varName: '--color-neutral-canvas' },
    { name: 'Card Surface', hex: '#FFFFFF', role: 'High-clarity elevated workspace containers', varName: '--color-neutral-card' },
    { name: 'Muted Surface', hex: '#F8FAF8', role: 'Table header bands, disabled rows, and secondary filter ribbons', varName: '--color-neutral-muted' },
    { name: 'Primary Text', hex: '#17211B', role: 'Deep charcoal-green delivering maximum legibility', varName: '--color-neutral-text-primary' },
    { name: 'Secondary Text', hex: '#69756D', role: 'Grounded slate for metadata, captions, and structural keys', varName: '--color-neutral-text-secondary' },
    { name: 'Base Border', hex: '#E5E7EB', role: 'Subtle grey contour line demarcating container structure', varName: '--color-neutral-border' },
  ];

  const severityComparison = [
    {
      level: 'Critical',
      stitch: { fg: '#991B1B', bg: '#FEE2E2', ratio: '6.80:1', passesAA: true },
      calibrated: { fg: '#991B1B', bg: '#FEE2E2', ratio: '6.80:1', note: 'Preserved Stitch original' },
      screenDeviation: { fg: '#93000A', bg: '#FFDAD6', ratio: '7.85:1', source: 'MD3 Error Container' },
      cvss: '7.4 - 10.0',
      icon: XCircle,
    },
    {
      level: 'High',
      stitch: { fg: '#DC2626', bg: '#FEE2E2', ratio: '3.95:1', passesAA: false },
      calibrated: { fg: '#CF1919', bg: '#FEE2E2', ratio: '4.52:1', note: 'Minimally darkened for AA normal text' },
      screenDeviation: { fg: '#BA1A1A', bg: '#FFDAD6', ratio: '6.03:1', source: 'MD3 Error Dim' },
      cvss: '6.0 - 7.3',
      icon: ShieldAlert,
    },
    {
      level: 'Medium',
      stitch: { fg: '#D97706', bg: '#FEF3C7', ratio: '2.86:1', passesAA: false },
      calibrated: { fg: '#B45309', bg: '#FEF3C7', ratio: '4.50:1', note: 'Minimally darkened (Stitch fails large & normal AA)' },
      screenDeviation: { fg: '#131E18', bg: '#D9E6DC', ratio: '11.8:1', source: 'MD3 Surface Container Highest' },
      cvss: '4.0 - 5.9',
      icon: AlertTriangle,
    },
    {
      level: 'Low',
      stitch: { fg: '#2563EB', bg: '#DBEAFE', ratio: '4.24:1', passesAA: false },
      calibrated: { fg: '#205EE6', bg: '#DBEAFE', ratio: '4.52:1', note: 'Minimally darkened for AA normal text' },
      screenDeviation: { fg: '#33694D', bg: '#EAF7ED', ratio: '5.82:1', source: 'MD3 Secondary Container Low' },
      cvss: '0.1 - 3.9',
      icon: Info,
    },
    {
      level: 'Informational',
      stitch: { fg: '#64748B', bg: '#F1F5F9', ratio: '4.34:1', passesAA: false },
      calibrated: { fg: '#617188', bg: '#F1F5F9', ratio: '4.54:1', note: 'Minimally darkened for AA normal text' },
      screenDeviation: { fg: '#6F7A71', bg: '#DFEBE1', ratio: '4.84:1', source: 'MD3 Surface Container High' },
      cvss: 'Telemetry / Audit',
      icon: Info,
    },
    {
      level: 'Passed / Secure',
      stitch: { fg: '#26734D', bg: '#DDF4E5', ratio: '4.98:1', passesAA: true },
      calibrated: { fg: '#26734D', bg: '#DDF4E5', ratio: '4.98:1', note: 'Preserved Stitch original' },
      screenDeviation: { fg: '#386D51', bg: '#B3EDC9', ratio: '4.71:1', source: 'MD3 Secondary Container' },
      cvss: 'Verified Safe',
      icon: CheckCircle2,
    },
  ];

  const typeScale = [
    { token: 'display', name: 'Display', size: '3rem (48px)', line: '3.5rem (56px)', track: '-0.03em', weight: '700', sample: '76/100 CVSS Score' },
    { token: 'headline-lg', name: 'Headline Large', size: '2rem (32px)', line: '2.5rem (40px)', track: '-0.025em', weight: '600', sample: 'Security Overview Dashboard' },
    { token: 'headline-md', name: 'Headline Medium', size: '1.5rem (24px)', line: '2rem (32px)', track: '-0.02em', weight: '600', sample: 'Vulnerability Telemetry Matrix' },
    { token: 'headline-sm', name: 'Headline Small', size: '1.25rem (20px)', line: '1.75rem (28px)', track: '-0.015em', weight: '600', sample: 'Active Target Assessments' },
    { token: 'title-lg', name: 'Title Large', size: '1.125rem (18px)', line: '1.625rem (26px)', track: '-0.01em', weight: '600', sample: 'TLS 1.3 Cipher Suite Inspection' },
    { token: 'title-md', name: 'Title Medium', size: '1rem (16px)', line: '1.5rem (24px)', track: '-0.005em', weight: '600', sample: 'Endpoint Vulnerability Findings' },
    { token: 'body-lg', name: 'Body Large', size: '1.125rem (18px)', line: '1.75rem (28px)', track: '0em', weight: '400', sample: 'Detailed remediation actions and security impact advisories for executive review.' },
    { token: 'body-md', name: 'Body Medium', size: '0.9375rem (15px)', line: '1.5rem (24px)', track: '0em', weight: '400', sample: 'Regular body copy calibrated with comfortable 1.5x leading for dense scan reading without visual fatigue.' },
    { token: 'body-sm', name: 'Body Small', size: '0.8125rem (13px)', line: '1.25rem (20px)', track: '0.005em', weight: '400', sample: 'Secondary metadata, table descriptions, and audit telemetry.' },
    { token: 'label-lg', name: 'Label Large', size: '0.875rem (14px)', line: '1.25rem (20px)', track: '0.01em', weight: '500', sample: 'Run Comprehensive Diagnostic' },
    { token: 'label-md', name: 'Label Medium', size: '0.75rem (12px)', line: '1rem (16px)', track: '0.03em', weight: '600', sample: 'ASSESSMENT SCOPE: PRODUCTION' },
    { token: 'label-sm', name: 'Label Small', size: '0.6875rem (11px)', line: '0.875rem (14px)', track: '0.05em', weight: '600', sample: 'CRITICAL (CVSS 7.4+)' },
  ];

  const elevationLevels = [
    { level: 'Level 0', name: 'Base Canvas', shadow: 'none', bg: '#F4F5F7', border: 'none', use: 'Application background canvas' },
    { level: 'Level 1', name: 'Card & Module Resting', shadow: '0 1px 3px rgba(23, 33, 27, 0.04), 0 1px 2px rgba(23, 33, 27, 0.02)', bg: '#FFFFFF', border: '1px solid #E5E7EB', use: 'Telemetry cards, data tables, module containers' },
    { level: 'Level 2', name: 'Active Cards & Dropdowns', shadow: '0 4px 6px -1px rgba(23, 33, 27, 0.06), 0 2px 4px -2px rgba(23, 33, 27, 0.04)', bg: '#FFFFFF', border: '1px solid #E5E7EB', use: 'Hover states, open dropdowns, active selections' },
    { level: 'Level 3', name: 'Modals & Threat Drawers', shadow: '0 20px 25px -5px rgba(23, 33, 27, 0.08), 0 8px 10px -6px rgba(23, 33, 27, 0.04)', bg: '#FFFFFF', border: '1px solid #E5E7EB', use: 'Vulnerability inspection sheet, confirmation dialogs' },
    { level: 'Level 4', name: 'Toasts & Floating Anchors', shadow: '0 25px 50px -12px rgba(23, 33, 27, 0.15)', bg: '#FFFFFF', border: '1px solid #E5E7EB', use: 'System notifications, sticky emergency actions' },
  ];

  return (
    <div className="min-h-screen bg-[#F4F5F7] text-[#17211B] py-8 px-4 sm:px-6 lg:px-8">
      <div className="max-w-7xl mx-auto flex flex-col gap-10">

        {/* ── Top Header & Spec Summary Banner ── */}
        <header className="bg-white rounded-[16px] p-6 sm:p-8 border border-[#E5E7EB] shadow-[0_1px_3px_rgba(23,33,27,0.04)] flex flex-col gap-6">
          <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
            <div className="flex flex-col gap-2">
              <div className="flex items-center gap-3 flex-wrap">
                <div className="w-10 h-10 rounded-lg bg-[#1B5238] flex items-center justify-center text-white font-mono font-bold text-sm shadow-sm">
                  RS
                </div>
                <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-[#17211B]">
                  ReconShield <span className="font-normal text-[#4E9F76]">— Design Token Visual Board</span>
                </h1>
                <span className="px-2.5 py-0.5 rounded-full text-xs font-mono font-semibold bg-[#DDF4E5] text-[#1B5238] border border-[#B3EDC9]">
                  /dev/tokens
                </span>
              </div>
              <p className="text-sm sm:text-base text-[#69756D] max-w-3xl">
                Extracted from the Stitch Design System and fetched screens. Covers color palette, WCAG 2.2 AA contrast audit, type scale, 16px card radius, shadows, spacing, and breakpoints.
              </p>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-[#EDF8F0] text-[#1B5238] border border-[#DDF4E5] text-xs font-semibold">
                <span className="w-2 h-2 rounded-full bg-[#26734D] animate-pulse" />
                WCAG 2.2 AA Calibrated
              </span>
              <span className="px-3 py-1 rounded-full bg-[#F4F5F7] text-[#17211B] text-xs font-mono font-semibold border border-[#E5E7EB]">
                16px Card Radius
              </span>
              <span className="px-3 py-1 rounded-full bg-[#F4F5F7] text-[#17211B] text-xs font-mono font-semibold border border-[#E5E7EB]">
                Breakpoints: 640 / 768 / 1024 / 1280
              </span>
              <Link
                to="/dev/components"
                className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-[#1B5238] text-white text-xs font-semibold hover:bg-[#26734D] transition-colors"
              >
                <span>Component Library</span>
                <ArrowRight size={12} />
              </Link>
            </div>
          </div>

          {/* Jump Navigation Bar */}
          <nav className="flex items-center gap-2 overflow-x-auto pt-3 border-t border-[#E5E7EB] text-xs font-medium scrollbar-none">
            <span className="text-[#69756D] uppercase font-semibold tracking-wider pr-2 shrink-0">Sections:</span>
            <a href="#section-colors" className="px-3 py-1.5 rounded-lg bg-[#F4F5F7] hover:bg-[#EDF8F0] hover:text-[#1B5238] text-[#17211B] transition-colors shrink-0">1. Colors & Swatches</a>
            <a href="#section-severity" className="px-3 py-1.5 rounded-lg bg-[#F4F5F7] hover:bg-[#EDF8F0] hover:text-[#1B5238] text-[#17211B] transition-colors shrink-0">2. Severity Matrix (6 Pairs)</a>
            <a href="#section-typography" className="px-3 py-1.5 rounded-lg bg-[#F4F5F7] hover:bg-[#EDF8F0] hover:text-[#1B5238] text-[#17211B] transition-colors shrink-0">3. Type Scale</a>
            <a href="#section-badges" className="px-3 py-1.5 rounded-lg bg-[#F4F5F7] hover:bg-[#EDF8F0] hover:text-[#1B5238] text-[#17211B] transition-colors shrink-0">4. Badges & Components</a>
            <a href="#section-elevation" className="px-3 py-1.5 rounded-lg bg-[#F4F5F7] hover:bg-[#EDF8F0] hover:text-[#1B5238] text-[#17211B] transition-colors shrink-0">5. Elevation & 16px Radius</a>
            <a href="#section-deviations" className="px-3 py-1.5 rounded-lg bg-[#F4F5F7] hover:bg-[#EDF8F0] hover:text-[#1B5238] text-[#17211B] transition-colors shrink-0">6. Screen Deviations Report</a>
          </nav>
        </header>

        {/* ── SECTION 1: Brand Colors & Neutrals ── */}
        <section id="section-colors" className="flex flex-col gap-6">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Palette className="w-5 h-5 text-[#26734D]" />
              <h2 className="text-xl font-bold tracking-tight text-[#17211B]">1. Color Palette & Swatches</h2>
            </div>
            <span className="text-xs font-mono text-[#69756D]">Stitch Core Tokens</span>
          </div>

          {/* Brand Greens */}
          <div className="bg-white rounded-[16px] p-6 border border-[#E5E7EB] shadow-[0_1px_3px_rgba(23,33,27,0.04)] flex flex-col gap-4">
            <div className="flex items-center justify-between">
              <div>
                <h3 className="text-base font-semibold text-[#17211B]">Botanical Brand Greens</h3>
                <p className="text-xs text-[#69756D]">Engineered for deep institutional trust, crisp clarity, and non-fatiguing security monitoring.</p>
              </div>
              <span className="text-xs font-mono text-[#4E9F76] font-semibold">5 Tiers</span>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
              {brandSwatches.map((swatch) => (
                <div
                  key={swatch.name}
                  onClick={() => copyToClipboard(swatch.hex, swatch.name)}
                  className="group relative flex flex-col p-3 rounded-xl border border-[#E5E7EB] hover:border-[#4E9F76] hover:shadow-md transition-all cursor-pointer bg-white"
                >
                  <div
                    className="h-20 rounded-lg flex items-end p-2.5 shadow-inner"
                    style={{ backgroundColor: swatch.hex }}
                  >
                    <span
                      className="font-mono text-xs font-bold px-2 py-0.5 rounded shadow-sm"
                      style={{
                        backgroundColor: swatch.hex === '#DDF4E5' || swatch.hex === '#EDF8F0' ? '#17211B' : '#FFFFFF',
                        color: swatch.hex === '#DDF4E5' || swatch.hex === '#EDF8F0' ? '#FFFFFF' : '#17211B',
                      }}
                    >
                      {swatch.hex}
                    </span>
                  </div>

                  <div className="mt-3 flex flex-col gap-1">
                    <div className="flex items-center justify-between">
                      <span className="font-semibold text-sm text-[#17211B]">{swatch.name}</span>
                      {copiedToken === swatch.name ? (
                        <Check className="w-3.5 h-3.5 text-[#26734D]" />
                      ) : (
                        <Copy className="w-3.5 h-3.5 text-[#69756D] opacity-0 group-hover:opacity-100 transition-opacity" />
                      )}
                    </div>
                    <span className="text-[11px] text-[#69756D] line-clamp-2">{swatch.role}</span>
                    <div className="mt-1 flex items-center justify-between pt-2 border-t border-[#E5E7EB] text-[10px] text-[#69756D]">
                      <span>Contrast on #FFF:</span>
                      <span className="font-mono font-semibold text-[#17211B]">{swatch.contrastOnWhite}</span>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Neutrals & Surfaces */}
          <div className="bg-white rounded-[16px] p-6 border border-[#E5E7EB] shadow-[0_1px_3px_rgba(23,33,27,0.04)] flex flex-col gap-4">
            <div className="flex items-center justify-between">
              <div>
                <h3 className="text-base font-semibold text-[#17211B]">Neutrals & Container Architecture</h3>
                <p className="text-xs text-[#69756D]">Grounded charcoal greens, subtle grey contours, and crisp elevated surfaces.</p>
              </div>
              <span className="text-xs font-mono text-[#69756D]">6 Primitives</span>
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
              {neutralSwatches.map((item) => (
                <div
                  key={item.name}
                  onClick={() => copyToClipboard(item.hex, item.name)}
                  className="group flex flex-col p-2.5 rounded-xl border border-[#E5E7EB] hover:border-[#4E9F76] transition-all cursor-pointer bg-white"
                >
                  <div
                    className="h-12 rounded-lg flex items-end p-2 border border-[#E5E7EB]/50"
                    style={{ backgroundColor: item.hex }}
                  >
                    <span
                      className="font-mono text-[10px] font-bold px-1 rounded"
                      style={{
                        backgroundColor: item.hex === '#17211B' || item.hex === '#69756D' ? '#FFFFFF' : '#17211B',
                        color: item.hex === '#17211B' || item.hex === '#69756D' ? '#17211B' : '#FFFFFF',
                      }}
                    >
                      {item.hex}
                    </span>
                  </div>
                  <div className="mt-2 flex flex-col">
                    <span className="font-semibold text-xs text-[#17211B] truncate">{item.name}</span>
                    <span className="text-[10px] text-[#69756D] line-clamp-1">{item.role}</span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* ── SECTION 2: Six Severity Pairs & Contrast Verification ── */}
        <section id="section-severity" className="flex flex-col gap-6">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div className="flex items-center gap-2">
              <Shield className="w-5 h-5 text-[#26734D]" />
              <h2 className="text-xl font-bold tracking-tight text-[#17211B]">
                2. Six Severity Pairs: Foreground + Background Matrix
              </h2>
            </div>

            {/* Mode Toggle: Calibrated vs Stitch Raw */}
            <div className="flex items-center gap-2 bg-[#F4F5F7] p-1 rounded-lg border border-[#E5E7EB]">
              <button
                onClick={() => setSeverityMode('wcag')}
                className={`px-3 py-1 rounded text-xs font-semibold transition-all ${
                  severityMode === 'wcag'
                    ? 'bg-white text-[#1B5238] shadow-sm'
                    : 'text-[#69756D] hover:text-[#17211B]'
                }`}
              >
                WCAG AA Calibrated (Proposed)
              </button>
              <button
                onClick={() => setSeverityMode('stitch-raw')}
                className={`px-3 py-1 rounded text-xs font-semibold transition-all ${
                  severityMode === 'stitch-raw'
                    ? 'bg-white text-[#1B5238] shadow-sm'
                    : 'text-[#69756D] hover:text-[#17211B]'
                }`}
              >
                Stitch Spec Original
              </button>
            </div>
          </div>

          <div className="bg-white rounded-[16px] p-6 border border-[#E5E7EB] shadow-[0_1px_3px_rgba(23,33,27,0.04)] flex flex-col gap-6">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 pb-4 border-b border-[#E5E7EB]">
              <div>
                <h3 className="text-base font-semibold text-[#17211B]">
                  WCAG 2.2 AA Contrast Compliance Breakdown
                </h3>
                <p className="text-xs text-[#69756D]">
                  Rule: Normal text (&lt; 24px) requires ≥ 4.5:1 contrast. Where Stitch original fell short, minimally darker foregrounds were calibrated to satisfy AA standard while maintaining hue fidelity.
                </p>
              </div>
              <span className="text-xs font-mono font-semibold text-[#26734D] bg-[#DDF4E5] px-2.5 py-1 rounded-full border border-[#B3EDC9] shrink-0">
                All 6 pairs pass ≥ 4.5:1
              </span>
            </div>

            {/* Severity Matrix Cards */}
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
              {severityComparison.map((item) => {
                const isCalibrated = severityMode === 'wcag';
                const activeFg = isCalibrated ? item.calibrated.fg : item.stitch.fg;
                const activeBg = isCalibrated ? item.calibrated.bg : item.stitch.bg;
                const activeRatio = isCalibrated ? item.calibrated.ratio : item.stitch.ratio;
                const passes = isCalibrated ? true : item.stitch.passesAA;
                const IconComponent = item.icon;

                return (
                  <div
                    key={item.level}
                    className="p-4 rounded-xl border border-[#E5E7EB] bg-[#F8FAF8] flex flex-col gap-3 justify-between"
                  >
                    <div className="flex items-center justify-between">
                      <span className="font-bold text-sm text-[#17211B] flex items-center gap-1.5">
                        <IconComponent className="w-4 h-4 text-[#69756D]" />
                        {item.level}
                      </span>
                      <span className="text-[11px] font-mono text-[#69756D]">CVSS {item.cvss}</span>
                    </div>

                    {/* Rendered Badge Swatch */}
                    <div
                      className="p-3.5 rounded-lg border flex items-center justify-between"
                      style={{
                        backgroundColor: activeBg,
                        color: activeFg,
                        borderColor: activeFg + '33',
                      }}
                    >
                      <div className="flex items-center gap-2 font-bold text-xs uppercase tracking-wider">
                        <IconComponent className="w-4 h-4" />
                        <span>{item.level} Badge</span>
                      </div>
                      <span className="font-mono text-xs font-bold px-2 py-0.5 rounded bg-white/70 shadow-xs">
                        {activeRatio}
                      </span>
                    </div>

                    {/* Detailed Contrast Metric */}
                    <div className="flex flex-col gap-1 text-[11px] pt-2 border-t border-[#E5E7EB]">
                      <div className="flex items-center justify-between">
                        <span className="text-[#69756D]">Active Foreground:</span>
                        <span className="font-mono font-semibold text-[#17211B]">{activeFg}</span>
                      </div>
                      <div className="flex items-center justify-between">
                        <span className="text-[#69756D]">Active Background:</span>
                        <span className="font-mono font-semibold text-[#17211B]">{activeBg}</span>
                      </div>
                      <div className="flex items-center justify-between">
                        <span className="text-[#69756D]">Stitch Original:</span>
                        <span className="font-mono text-[#69756D]">{item.stitch.fg} on {item.stitch.bg} ({item.stitch.ratio})</span>
                      </div>
                      <div className="flex items-center justify-between mt-1">
                        <span className="text-[#69756D]">WCAG AA Status:</span>
                        <span
                          className={`font-semibold px-2 py-0.5 rounded text-[10px] ${
                            passes
                              ? 'bg-[#DDF4E5] text-[#1B5238]'
                              : 'bg-[#FEE2E2] text-[#991B1B]'
                          }`}
                        >
                          {passes ? 'PASS (≥ 4.5:1)' : 'FAIL (< 4.5:1)'}
                        </span>
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        </section>

        {/* ── SECTION 3: Font Family & Type Scale ── */}
        <section id="section-typography" className="flex flex-col gap-6">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Type className="w-5 h-5 text-[#26734D]" />
              <h2 className="text-xl font-bold tracking-tight text-[#17211B]">3. Font Family & Type Scale (Inter + Tabular Figures)</h2>
            </div>
            <span className="text-xs font-mono text-[#69756D]">OpenType 'tnum' Enabled</span>
          </div>

          <div className="bg-white rounded-[16px] p-6 border border-[#E5E7EB] shadow-[0_1px_3px_rgba(23,33,27,0.04)] flex flex-col gap-6">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 pb-4 border-b border-[#E5E7EB]">
              <div>
                <h3 className="text-base font-semibold text-[#17211B]">Inter Sans & Monospace Figures</h3>
                <p className="text-xs text-[#69756D]">
                  Display and header roles use tighter tracking (-0.02em to -0.03em); small labels use expanded uppercase tracking (+0.03em to +0.05em).
                </p>
              </div>
              <span className="text-xs font-mono text-[#69756D]">12 Scale Steps</span>
            </div>

            <div className="flex flex-col divide-y divide-[#E5E7EB]">
              {typeScale.map((t) => (
                <div key={t.token} className="py-4 flex flex-col lg:flex-row lg:items-center justify-between gap-4">
                  <div className="flex flex-col w-full lg:max-w-xs">
                    <div className="flex items-center gap-2">
                      <span className="font-semibold text-sm text-[#17211B]">{t.name}</span>
                      <code className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-[#F4F5F7] text-[#69756D]">
                        .{t.token}
                      </code>
                    </div>
                    <span className="text-xs text-[#69756D] font-mono mt-0.5">
                      {t.size} / {t.line} • {t.weight} • {t.track}
                    </span>
                  </div>

                  <div className="flex-1 overflow-hidden">
                    <p
                      className="text-[#17211B] truncate"
                      style={{
                        fontSize: t.size.split(' ')[0],
                        lineHeight: t.line.split(' ')[0],
                        letterSpacing: t.track,
                        fontWeight: t.weight,
                      }}
                    >
                      {t.sample}
                    </p>
                  </div>
                </div>
              ))}
            </div>

            {/* Monospace Code Telemetry specimen */}
            <div className="mt-4 p-4 rounded-xl bg-[#17211B] text-[#DDF4E5] font-mono text-xs flex flex-col gap-2">
              <span className="text-[10px] text-[#A6F3C4] uppercase font-bold tracking-wider">Monospace Telemetry Output (ui-monospace)</span>
              <p className="text-white/90">GET /api/v2/assessments/RS-2026-0024/telemetry HTTP/2.0</p>
              <p className="text-[#8AD7A9]">Host: staging.demo.example.com | Port: 443 | TLS: TLSv1.3_ECDHE_RSA_WITH_AES_256_GCM_SHA384</p>
              <p className="text-white/60">SHA-256 Fingerprint: 4f83b1659a2c3d4e5f60718293a4b5c6d7e8f90123456789abcdef0123456789</p>
            </div>
          </div>
        </section>

        {/* ── SECTION 4: Badges & Interactive Component Samples ── */}
        <section id="section-badges" className="flex flex-col gap-6">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Sliders className="w-5 h-5 text-[#26734D]" />
              <h2 className="text-xl font-bold tracking-tight text-[#17211B]">4. Badge Samples & Component Specimens</h2>
            </div>
            <span className="text-xs font-mono text-[#69756D]">Live Interactive Primitives</span>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">

            {/* Badges Matrix */}
            <div className="bg-white rounded-[16px] p-6 border border-[#E5E7EB] shadow-[0_1px_3px_rgba(23,33,27,0.04)] flex flex-col gap-6">
              <div>
                <h3 className="text-base font-semibold text-[#17211B]">Severity Badges (Both Sizes)</h3>
                <p className="text-xs text-[#69756D]">Mandatory icon + label pairing. Never conveys risk state by color alone.</p>
              </div>

              {/* Standard size (md) */}
              <div className="flex flex-col gap-2">
                <span className="text-xs font-medium text-[#69756D] uppercase tracking-wider">Standard Size (md - 11px)</span>
                <div className="flex flex-wrap gap-2.5">
                  {(['critical', 'high', 'medium', 'low', 'info', 'passed'] as Severity[]).map((s) => (
                    <SeverityBadge key={s} severity={s} size="md" />
                  ))}
                </div>
              </div>

              {/* Compact size (sm) */}
              <div className="flex flex-col gap-2">
                <span className="text-xs font-medium text-[#69756D] uppercase tracking-wider">Dense Size (sm - 10px)</span>
                <div className="flex flex-wrap gap-2">
                  {(['critical', 'high', 'medium', 'low', 'info', 'passed'] as Severity[]).map((s) => (
                    <SeverityBadge key={s} severity={s} size="sm" />
                  ))}
                </div>
              </div>

              {/* Status Badges */}
              <div className="flex flex-col gap-2 pt-4 border-t border-[#E5E7EB]">
                <span className="text-xs font-medium text-[#69756D] uppercase tracking-wider">Lifecycle Status Badges</span>
                <div className="flex flex-wrap gap-2.5">
                  {(['completed', 'in_progress', 'pending', 'failed', 'cancelled'] as Status[]).map((st) => (
                    <StatusBadge key={st} status={st} size="md" />
                  ))}
                </div>
              </div>

              {/* Auxiliary Badges */}
              <div className="flex flex-col gap-2 pt-4 border-t border-[#E5E7EB]">
                <span className="text-xs font-medium text-[#69756D] uppercase tracking-wider">Auxiliary Indicators</span>
                <div className="flex items-center gap-3 flex-wrap">
                  <DemoBadge />
                  <TargetBadge reportId="RS-2026-0024" />
                  <TargetBadge target="https://api.demo.example.com" />
                </div>
              </div>
            </div>

            {/* Buttons & Input Controls specimen */}
            <div className="bg-white rounded-[16px] p-6 border border-[#E5E7EB] shadow-[0_1px_3px_rgba(23,33,27,0.04)] flex flex-col gap-6 justify-between">
              <div>
                <h3 className="text-base font-semibold text-[#17211B]">Interactive Actions & Inputs</h3>
                <p className="text-xs text-[#69756D]">8px control radius, 2px focus ring with Soft Mint tint, crisp hairline borders.</p>
              </div>

              {/* Buttons */}
              <div className="flex flex-col gap-2">
                <span className="text-xs font-medium text-[#69756D] uppercase tracking-wider">Button Tiers</span>
                <div className="flex flex-wrap gap-3">
                  <button className="h-10 px-4 rounded-lg bg-[#26734D] hover:bg-[#1B5238] text-white text-xs font-semibold transition-colors flex items-center gap-2 shadow-sm focus-visible:ring-2 focus-visible:ring-[#26734D]">
                    <Shield className="w-4 h-4" />
                    <span>Primary Action</span>
                  </button>
                  <button className="h-10 px-4 rounded-lg bg-white border border-[#E5E7EB] hover:bg-[#F8FAF8] hover:border-[#69756D] text-[#17211B] text-xs font-semibold transition-colors flex items-center gap-2">
                    <span>Secondary Action</span>
                  </button>
                  <button className="h-10 px-4 rounded-lg bg-[#991B1B] hover:bg-[#7F1D1D] text-white text-xs font-semibold transition-colors flex items-center gap-2">
                    <XCircle className="w-4 h-4" />
                    <span>Destructive</span>
                  </button>
                  <button className="h-10 px-3 rounded-lg text-[#26734D] hover:bg-[#EDF8F0] text-xs font-semibold transition-colors">
                    Ghost Action
                  </button>
                </div>
              </div>

              {/* Form Input Sample */}
              <div className="flex flex-col gap-3 pt-4 border-t border-[#E5E7EB]">
                <span className="text-xs font-medium text-[#69756D] uppercase tracking-wider">Form Input with Focus Ring</span>
                <div className="relative flex items-center">
                  <Lock className="w-4 h-4 text-[#69756D] absolute left-3" />
                  <input
                    type="text"
                    defaultValue="https://api.demo.example.com"
                    className="w-full h-10 pl-9 pr-4 rounded-lg bg-[#F4F5F7] border border-[#E5E7EB] text-xs text-[#17211B] font-mono focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#26734D] transition-all"
                  />
                </div>
              </div>

              {/* Checkbox & Radio Specimen */}
              <div className="flex items-center gap-6 pt-4 border-t border-[#E5E7EB]">
                <label className="flex items-center gap-2 cursor-pointer select-none text-xs text-[#17211B]">
                  <span className="w-4 h-4 rounded bg-[#26734D] text-white flex items-center justify-center">
                    <Check className="w-3 h-3 stroke-[3]" />
                  </span>
                  <span>Auto-remediate TLS Weakness</span>
                </label>

                <label className="flex items-center gap-2 cursor-pointer select-none text-xs text-[#17211B]">
                  <span className="w-4 h-4 rounded-full border-2 border-[#26734D] flex items-center justify-center">
                    <span className="w-2 h-2 rounded-full bg-[#26734D]" />
                  </span>
                  <span>Continuous L4-L7 Audit</span>
                </label>
              </div>
            </div>

          </div>
        </section>

        {/* ── SECTION 5: 16px Card Radius & Elevation Hierarchy ── */}
        <section id="section-elevation" className="flex flex-col gap-6">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Layers className="w-5 h-5 text-[#26734D]" />
              <h2 className="text-xl font-bold tracking-tight text-[#17211B]">5. 16px Card Radius, Borders & Elevation Shadows</h2>
            </div>
            <span className="text-xs font-mono text-[#69756D]">Tactile Layering System</span>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
            {elevationLevels.map((lvl) => (
              <div
                key={lvl.level}
                className="p-5 rounded-[16px] flex flex-col justify-between min-h-[160px] transition-all"
                style={{
                  backgroundColor: lvl.bg,
                  boxShadow: lvl.shadow,
                  border: lvl.border,
                }}
              >
                <div className="flex flex-col gap-1">
                  <span className="text-xs font-bold text-[#17211B]">{lvl.level}</span>
                  <span className="text-xs font-semibold text-[#4E9F76]">{lvl.name}</span>
                </div>
                <div className="flex flex-col gap-1 mt-4">
                  <span className="text-[10px] text-[#69756D] line-clamp-2">{lvl.use}</span>
                  <span className="text-[9px] font-mono text-[#69756D] pt-2 border-t border-[#E5E7EB]">
                    16px Radius • 1px Border
                  </span>
                </div>
              </div>
            ))}
          </div>

          {/* Breakpoint & Grid Strip */}
          <div className="bg-white rounded-[16px] p-6 border border-[#E5E7EB] shadow-[0_1px_3px_rgba(23,33,27,0.04)] flex flex-col gap-4">
            <div className="flex items-center justify-between">
              <div>
                <h3 className="text-base font-semibold text-[#17211B]">Breakpoints & Viewport Grid Rhythm</h3>
                <p className="text-xs text-[#69756D]">sm (640px), md (768px), lg (1024px), xl (1280px)</p>
              </div>
              <span className="text-xs font-mono text-[#26734D] font-semibold">Fluid 12-Column Layout</span>
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
              <div className="p-3 rounded-xl bg-[#F8FAF8] border border-[#E5E7EB] flex flex-col">
                <span className="text-xs font-bold text-[#17211B]">sm: 640px</span>
                <span className="text-[11px] text-[#69756D]">4 columns, 1rem margins</span>
              </div>
              <div className="p-3 rounded-xl bg-[#F8FAF8] border border-[#E5E7EB] flex flex-col">
                <span className="text-xs font-bold text-[#17211B]">md: 768px</span>
                <span className="text-[11px] text-[#69756D]">8 columns, 1.25rem gutters</span>
              </div>
              <div className="p-3 rounded-xl bg-[#F8FAF8] border border-[#E5E7EB] flex flex-col">
                <span className="text-xs font-bold text-[#17211B]">lg: 1024px</span>
                <span className="text-[11px] text-[#69756D]">12 columns, fixed 248px sidebar</span>
              </div>
              <div className="p-3 rounded-xl bg-[#F8FAF8] border border-[#E5E7EB] flex flex-col">
                <span className="text-xs font-bold text-[#17211B]">xl: 1280px</span>
                <span className="text-[11px] text-[#69756D]">1600px max canvas, 2.5rem margins</span>
              </div>
            </div>
          </div>
        </section>

        {/* ── SECTION 6: Stitch vs Generated Screens Deviation Report ── */}
        <section id="section-deviations" className="flex flex-col gap-6 pb-12">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <CheckSquare className="w-5 h-5 text-[#26734D]" />
              <h2 className="text-xl font-bold tracking-tight text-[#17211B]">6. Screen Differences & WCAG Compliance Report</h2>
            </div>
            <span className="text-xs font-mono text-[#69756D]">Diagnostic Audit</span>
          </div>

          <div className="bg-white rounded-[16px] p-6 border border-[#E5E7EB] shadow-[0_1px_3px_rgba(23,33,27,0.04)] overflow-x-auto">
            <table className="w-full text-left text-xs min-w-[720px]">
              <thead>
                <tr className="border-b border-[#E5E7EB] text-[#69756D] uppercase text-[10px] tracking-wider">
                  <th className="py-3 px-3">Token Category</th>
                  <th className="py-3 px-3">Stitch Spec Value</th>
                  <th className="py-3 px-3">Generated Screen Value</th>
                  <th className="py-3 px-3">WCAG AA Contrast</th>
                  <th className="py-3 px-3">Implemented Decision</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E5E7EB]">
                <tr>
                  <td className="py-3 px-3 font-semibold text-[#17211B]">Primary Brand Green</td>
                  <td className="py-3 px-3 font-mono text-[#1B5238]">#1B5238</td>
                  <td className="py-3 px-3 font-mono text-[#69756D]">#005A37 (MD3 Primary)</td>
                  <td className="py-3 px-3 text-[#1B5238] font-semibold">9.09:1 on #FFF (PASS)</td>
                  <td className="py-3 px-3 font-medium text-[#1B5238]">Use Stitch #1B5238 (Brand Forest)</td>
                </tr>
                <tr>
                  <td className="py-3 px-3 font-semibold text-[#17211B]">Action Accent Green</td>
                  <td className="py-3 px-3 font-mono text-[#26734D]">#26734D</td>
                  <td className="py-3 px-3 font-mono text-[#69756D]">#26734D (Primary Container)</td>
                  <td className="py-3 px-3 text-[#1B5238] font-semibold">5.77:1 on #FFF (PASS)</td>
                  <td className="py-3 px-3 font-medium text-[#1B5238]">Matches Stitch #26734D</td>
                </tr>
                <tr>
                  <td className="py-3 px-3 font-semibold text-[#17211B]">Secondary Sage</td>
                  <td className="py-3 px-3 font-mono text-[#4E9F76]">#4E9F76</td>
                  <td className="py-3 px-3 font-mono text-[#69756D]">#33694D (MD3 Secondary)</td>
                  <td className="py-3 px-3 text-[#B45309] font-semibold">3.21:1 on #FFF (Large text OK)</td>
                  <td className="py-3 px-3 font-medium text-[#1B5238]">Use Stitch #4E9F76 for accents & controls</td>
                </tr>
                <tr>
                  <td className="py-3 px-3 font-semibold text-[#17211B]">Soft Mint Surface</td>
                  <td className="py-3 px-3 font-mono text-[#DDF4E5]">#DDF4E5</td>
                  <td className="py-3 px-3 font-mono text-[#69756D]">#B3EDC9 (Secondary Container)</td>
                  <td className="py-3 px-3 text-[#1B5238] font-semibold">4.98:1 with #26734D (PASS)</td>
                  <td className="py-3 px-3 font-medium text-[#1B5238]">Use Stitch #DDF4E5 for safe backdrops</td>
                </tr>
                <tr>
                  <td className="py-3 px-3 font-semibold text-[#17211B]">High Severity FG</td>
                  <td className="py-3 px-3 font-mono text-[#DC2626]">#DC2626</td>
                  <td className="py-3 px-3 font-mono text-[#69756D]">#BA1A1A / #991B1B</td>
                  <td className="py-3 px-3 text-[#991B1B] font-semibold">3.95:1 on #FEE2E2 (FAILS AA)</td>
                  <td className="py-3 px-3 font-medium text-[#B45309]">Propose minimally darker #CF1919 (4.52:1)</td>
                </tr>
                <tr>
                  <td className="py-3 px-3 font-semibold text-[#17211B]">Medium Severity FG</td>
                  <td className="py-3 px-3 font-mono text-[#D97706]">#D97706</td>
                  <td className="py-3 px-3 font-mono text-[#69756D]">#131E18 / #92400E</td>
                  <td className="py-3 px-3 text-[#991B1B] font-semibold">2.86:1 on #FEF3C7 (FAILS AA)</td>
                  <td className="py-3 px-3 font-medium text-[#B45309]">Propose minimally darker #B45309 (4.50:1)</td>
                </tr>
                <tr>
                  <td className="py-3 px-3 font-semibold text-[#17211B]">Low Severity FG</td>
                  <td className="py-3 px-3 font-mono text-[#2563EB]">#2563EB</td>
                  <td className="py-3 px-3 font-mono text-[#69756D]">#33694D / #1D4ED8</td>
                  <td className="py-3 px-3 text-[#991B1B] font-semibold">4.24:1 on #DBEAFE (FAILS AA)</td>
                  <td className="py-3 px-3 font-medium text-[#B45309]">Propose minimally darker #205EE6 (4.52:1)</td>
                </tr>
                <tr>
                  <td className="py-3 px-3 font-semibold text-[#17211B]">Info Severity FG</td>
                  <td className="py-3 px-3 font-mono text-[#64748B]">#64748B</td>
                  <td className="py-3 px-3 font-mono text-[#69756D]">#6F7A71 / #3F4942</td>
                  <td className="py-3 px-3 text-[#991B1B] font-semibold">4.34:1 on #F1F5F9 (FAILS AA)</td>
                  <td className="py-3 px-3 font-medium text-[#B45309]">Propose minimally darker #617188 (4.54:1)</td>
                </tr>
                <tr>
                  <td className="py-3 px-3 font-semibold text-[#17211B]">Card Geometry</td>
                  <td className="py-3 px-3 font-mono text-[#17211B]">16px (rounded-card / 1rem)</td>
                  <td className="py-3 px-3 font-mono text-[#69756D]">rounded-lg (8px) / rounded-2xl</td>
                  <td className="py-3 px-3 text-[#1B5238] font-semibold">Structural (N/A)</td>
                  <td className="py-3 px-3 font-medium text-[#1B5238]">Enforced 16px radius for cards</td>
                </tr>
              </tbody>
            </table>
          </div>
        </section>

      </div>
    </div>
  );
}
