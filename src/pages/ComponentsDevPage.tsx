import * as React from 'react';
import { Link } from 'react-router-dom';
import {
  Shield,
  Search,
  ArrowRight,
  Sliders,
  AlertTriangle,
  Trash2,
  ExternalLink,
  ChevronRight,
  RotateCcw,
} from 'lucide-react';
import {
  Button,
  TextField,
  UrlField,
  PasswordField,
  SearchField,
  Select,
  Checkbox,
  RadioCardGroup,
  RadioCard,
  Tabs,
  TabList,
  TabTrigger,
  TabContent,
  FilterChip,
  SeverityBadge,
  StatusBadge,
  VerificationBadge,
  MetricCard,
  Card,
  CardHeader,
  CardTitle,
  CardDescription,
  CardContent,
  CardFooter,
  DataTable,
  type ColumnDef,
  Pagination,
  ProgressBar,
  Stepper,
  type StepItem,
  Tooltip,
  Dialog,
  ConfirmDialog,
  Toast,
  ToastRegion,
  useToast,
  SkeletonText,
  SkeletonCircle,
  SkeletonCard,
  EmptyState,
  ErrorState,
  BottomSheet,
  CodeBlock,
  DemoBadge,
  TargetBadge,
} from '../components/ui';

interface SampleHostFinding {
  id: string;
  host: string;
  ip: string;
  severity: 'critical' | 'high' | 'medium' | 'low';
  service: string;
  port: string;
  lastScanned: string;
}

const SAMPLE_FINDINGS: SampleHostFinding[] = [
  {
    id: '1',
    host: 'staging.demo.example.com',
    ip: '192.0.2.144 (US-EAST AWS)',
    severity: 'high',
    service: 'Envoy Proxy / 1.24.1',
    port: '443 / TCP (TLS)',
    lastScanned: '12 mins ago',
  },
  {
    id: '2',
    host: 'auth.demo.example.com',
    ip: '192.0.2.145 (US-EAST AWS)',
    severity: 'critical',
    service: 'Node.js / Express 4.18',
    port: '8443 / TCP',
    lastScanned: '24 mins ago',
  },
  {
    id: '3',
    host: 'api.demo.example.com',
    ip: '192.0.2.146 (US-EAST AWS)',
    severity: 'medium',
    service: 'Nginx / 1.22.0',
    port: '80 / TCP',
    lastScanned: '1 hour ago',
  },
  {
    id: '4',
    host: 'cdn.demo.example.com',
    ip: '192.0.2.147 (Cloudflare)',
    severity: 'low',
    service: 'Cloudflare Edge',
    port: '443 / TCP (TLS)',
    lastScanned: '2 hours ago',
  },
];

export default function ComponentsDevPage() {
  // Interactive state demos
  const [targetUrl, setTargetUrl] = React.useState('api.demo.example.com');
  const [passwordValue, setPasswordValue] = React.useState('rs_sec_token_9921471x');
  const [searchQuery, setSearchQuery] = React.useState('OpenSSL 3.0.7');
  const [scanStrategy, setScanStrategy] = React.useState('aggressive');
  const [checkboxState1, setCheckboxState1] = React.useState(true);
  const [checkboxState2, setCheckboxState2] = React.useState(false);
  const [radioDepth, setRadioDepth] = React.useState('authenticated');
  const [activeChip, setActiveChip] = React.useState<string>('all');
  const [currentPage, setCurrentPage] = React.useState(1);
  const [selectedTableKeys, setSelectedTableKeys] = React.useState<Set<string | number>>(
    new Set(['1']),
  );
  const [tableSortCol, setTableSortCol] = React.useState<string | null>('host');
  const [tableSortDir, setTableSortDir] = React.useState<'asc' | 'desc' | null>('asc');

  // Modal & Sheet states
  const [isDialogOpen, setIsDialogOpen] = React.useState(false);
  const [isConfirmOpen, setIsConfirmOpen] = React.useState(false);
  const [isSheetOpen, setIsSheetOpen] = React.useState(false);

  // Toast system hook
  const { toasts, addToast, dismissToast } = useToast();

  const handleTableSort = (key: string, direction: 'asc' | 'desc' | null) => {
    setTableSortCol(key);
    setTableSortDir(direction);
  };

  const tableColumns: ColumnDef<SampleHostFinding>[] = [
    {
      key: 'host',
      header: 'Target Hostname',
      sortable: true,
      cell: (item) => (
        <div className="flex flex-col">
          <span className="font-mono text-sm font-bold text-[#17211B]">{item.host}</span>
          <span className="font-mono text-[11px] text-[#69756D]">{item.ip}</span>
        </div>
      ),
    },
    {
      key: 'severity',
      header: 'Severity Tier',
      cell: (item) => <SeverityBadge severity={item.severity} size="sm" />,
    },
    {
      key: 'service',
      header: 'Service Detected',
      sortable: true,
      cell: (item) => <span className="font-medium text-xs text-[#17211B]">{item.service}</span>,
    },
    {
      key: 'port',
      header: 'Port / Protocol',
      cell: (item) => (
        <span className="font-mono text-[11px] px-2 py-0.5 rounded bg-[#F4F5F7] text-[#33694D] border border-[#E5E7EB]">
          {item.port}
        </span>
      ),
    },
    {
      key: 'lastScanned',
      header: 'Last Scanned',
      cell: (item) => <span className="font-mono text-xs text-[#69756D]">{item.lastScanned}</span>,
    },
    {
      key: 'actions',
      header: 'Action',
      headerClassName: 'text-right',
      cell: (item) => (
        <div className="flex items-center justify-end gap-1.5">
          <Button
            variant="outline"
            size="sm"
            onClick={() =>
              addToast({
                title: 'Viewing Findings',
                message: `Inspecting findings for ${item.host}`,
                variant: 'info',
              })
            }
          >
            Inspect
          </Button>
        </div>
      ),
    },
  ];

  const stepperItems: StepItem[] = [
    {
      id: 'step-1',
      label: 'Target Enumeration & Subdomains',
      description: 'Discovered 18 active DNS endpoints',
      status: 'completed',
    },
    {
      id: 'step-2',
      label: 'Port & Protocol Fingerprinting',
      description: 'L4 SYN packet scan complete on ports 1-65535',
      status: 'completed',
    },
    {
      id: 'step-3',
      label: 'Active Vulnerability Probing (In Flight)',
      description: 'Executing CVE-2023-4863 and OWASP probes',
      status: 'in_progress',
    },
    {
      id: 'step-4',
      label: 'Threat Posture Analysis',
      description: 'Awaiting telemetry telemetry aggregation',
      status: 'pending',
    },
    {
      id: 'step-5',
      label: 'Exploit Proof-of-Concept Verification',
      description: 'Target rate-limited payload injection',
      status: 'failed',
    },
    {
      id: 'step-6',
      label: 'Executive Audit Certification',
      description: 'Skipped per user configuration flags',
      status: 'skipped',
    },
  ];

  const sampleEvidence = `GET /assets/render?format=webp&source=lossless HTTP/1.1
Host: staging.demo.example.com
User-Agent: ReconShield-Probe/2.4 (Security Audit Engine)
Accept: image/webp,*/*
X-ReconShield-Scan-ID: RS-2026-0024

HTTP/1.1 500 Internal Server Error
Date: Tue, 20 Oct 2026 11:20:04 GMT
Server: Envoy Proxy / 1.24.1
X-Envoy-Expected-Quirk: CVE-2023-4863
Content-Type: text/plain; charset=utf-8
Content-Length: 72

SIGSEGV: Memory bounds violation in libwebp VP8LReadHeader at 0x7ffd914a2b`;

  return (
    <div className="min-h-screen bg-[#F4F5F7] text-[#17211B] antialiased">
      {/* Toast Region */}
      <ToastRegion toasts={toasts} onDismiss={dismissToast} />

      {/* Main Container */}
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-10">
        {/* ==========================================
            HEADER & ANCHOR NAVIGATION BAR
            ========================================== */}
        <header className="bg-white rounded-2xl p-6 sm:p-8 border border-[#E5E7EB] shadow-xs flex flex-col gap-6 text-left">
          <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
            <div className="flex flex-col gap-1.5">
              <div className="flex items-center gap-2.5">
                <span className="inline-flex items-center justify-center w-8 h-8 rounded-lg bg-[#1B5238] text-white font-mono text-xs font-bold shadow-xs">
                  RS
                </span>
                <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-[#17211B]">
                  ReconShield{' '}
                  <span className="text-[#4E9F76] font-normal">
                    — Component Library &amp; UI System Specification
                  </span>
                </h1>
              </div>
              <p className="text-xs sm:text-sm text-[#69756D] max-w-3xl leading-relaxed">
                Production-grade, typed, accessible UI components in{' '}
                <code className="px-1.5 py-0.5 rounded bg-[#F4F5F7] font-mono text-xs text-[#26734D] border border-[#E5E7EB]">
                  src/components/ui
                </code>
                . WCAG 2.2 AA compliant telemetry layouts, complete keyboard navigation, and
                visible focus indicators.
              </p>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <span className="inline-flex items-center px-3 py-1 rounded-full bg-[#F4F5F7] text-[#17211B] font-mono font-semibold text-xs border border-[#E5E7EB]">
                v2.4 Spec
              </span>
              <span className="inline-flex items-center px-3 py-1 rounded-full bg-[#F4F5F7] text-[#17211B] font-mono font-semibold text-xs border border-[#E5E7EB]">
                1440px Grid
              </span>
              <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-[#B3EDC9] text-[#1B5238] font-mono text-xs font-semibold">
                <span className="w-1.5 h-1.5 rounded-full bg-[#26734D] animate-pulse" />
                demo.example.com (RS-2026-0024)
              </span>
              <Link
                to="/dev/tokens"
                className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-[#1B5238] text-white text-xs font-semibold hover:bg-[#26734D] transition-colors"
              >
                <span>Design Tokens</span>
                <ExternalLink size={12} />
              </Link>
            </div>
          </div>

          {/* Quick Jump Sub-Navigation */}
          <div className="flex items-center gap-2 overflow-x-auto pt-2 border-t border-[#E5E7EB] text-xs">
            <span className="font-semibold uppercase tracking-wider text-[#69756D] shrink-0 pr-2">
              Quick Jump:
            </span>
            <a
              className="px-3 py-1.5 rounded-lg bg-[#F4F5F7] hover:bg-[#E4F1E7] text-[#17211B] font-medium transition-colors shrink-0"
              href="#section-buttons"
            >
              1. Buttons
            </a>
            <a
              className="px-3 py-1.5 rounded-lg bg-[#F4F5F7] hover:bg-[#E4F1E7] text-[#17211B] font-medium transition-colors shrink-0"
              href="#section-forms"
            >
              2. Form Inputs
            </a>
            <a
              className="px-3 py-1.5 rounded-lg bg-[#F4F5F7] hover:bg-[#E4F1E7] text-[#17211B] font-medium transition-colors shrink-0"
              href="#section-selectors"
            >
              3. Selectors &amp; Tabs
            </a>
            <a
              className="px-3 py-1.5 rounded-lg bg-[#F4F5F7] hover:bg-[#E4F1E7] text-[#17211B] font-medium transition-colors shrink-0"
              href="#section-badges"
            >
              4. Badges &amp; Status
            </a>
            <a
              className="px-3 py-1.5 rounded-lg bg-[#F4F5F7] hover:bg-[#E4F1E7] text-[#17211B] font-medium transition-colors shrink-0"
              href="#section-metrics"
            >
              5. Metric Cards
            </a>
            <a
              className="px-3 py-1.5 rounded-lg bg-[#F4F5F7] hover:bg-[#E4F1E7] text-[#17211B] font-medium transition-colors shrink-0"
              href="#section-datatable"
            >
              6. DataTable &amp; Pagination
            </a>
            <a
              className="px-3 py-1.5 rounded-lg bg-[#F4F5F7] hover:bg-[#E4F1E7] text-[#17211B] font-medium transition-colors shrink-0"
              href="#section-stepper"
            >
              7. Stepper &amp; Progress
            </a>
            <a
              className="px-3 py-1.5 rounded-lg bg-[#F4F5F7] hover:bg-[#E4F1E7] text-[#17211B] font-medium transition-colors shrink-0"
              href="#section-feedback"
            >
              8. Feedback &amp; Modals
            </a>
            <a
              className="px-3 py-1.5 rounded-lg bg-[#F4F5F7] hover:bg-[#E4F1E7] text-[#17211B] font-medium transition-colors shrink-0"
              href="#section-evidence"
            >
              9. Monospace Evidence
            </a>
          </div>
        </header>

        {/* ==========================================
            SECTION 1 — BUTTONS & ACTION ELEMENTS
            ========================================== */}
        <section id="section-buttons" className="space-y-4 text-left">
          <div className="flex items-baseline justify-between border-b border-[#E5E7EB] pb-2">
            <div>
              <span className="font-mono text-xs text-[#4E9F76] uppercase tracking-widest font-bold">
                01 // Interactive Primitives
              </span>
              <h2 className="text-xl font-bold text-[#17211B]">Buttons &amp; Action Elements</h2>
            </div>
            <span className="font-mono text-xs text-[#69756D]">
              Height: 40px (Desk) / 48px (Touch)
            </span>
          </div>

          <div className="bg-white rounded-2xl p-6 border border-[#E5E7EB] shadow-xs space-y-6">
            {/* Buttons State Matrix Table */}
            <div className="overflow-x-auto">
              <table className="w-full text-left min-w-[760px] border-collapse">
                <thead>
                  <tr className="bg-[#F8FAF8] border-b border-[#E5E7EB] text-[#69756D] font-mono text-[11px] uppercase">
                    <th className="py-3 px-4 rounded-l-xl">Variant Tier</th>
                    <th className="py-3 px-4">Default</th>
                    <th className="py-3 px-4">With Left Icon</th>
                    <th className="py-3 px-4">With Right Icon</th>
                    <th className="py-3 px-4">Loading Telemetry</th>
                    <th className="py-3 px-4 rounded-r-xl">Disabled</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#E5E7EB] text-sm">
                  {/* Primary Tier */}
                  <tr>
                    <td className="py-4 px-4 font-semibold text-[#17211B]">
                      <div className="flex flex-col">
                        <span>Primary</span>
                        <span className="font-mono text-xs font-normal text-[#69756D]">
                          #26734D Action
                        </span>
                      </div>
                    </td>
                    <td className="py-4 px-4">
                      <Button variant="primary">Run Scan</Button>
                    </td>
                    <td className="py-4 px-4">
                      <Button variant="primary" leftIcon={<Shield size={16} />}>
                        Run Scan
                      </Button>
                    </td>
                    <td className="py-4 px-4">
                      <Button variant="primary" rightIcon={<ArrowRight size={16} />}>
                        Continue
                      </Button>
                    </td>
                    <td className="py-4 px-4">
                      <Button variant="primary" loading loadingText="Scanning...">
                        Run Scan
                      </Button>
                    </td>
                    <td className="py-4 px-4">
                      <Button variant="primary" disabled>
                        Run Scan
                      </Button>
                    </td>
                  </tr>

                  {/* Secondary Tier */}
                  <tr>
                    <td className="py-4 px-4 font-semibold text-[#17211B]">
                      <div className="flex flex-col">
                        <span>Secondary</span>
                        <span className="font-mono text-xs font-normal text-[#69756D]">
                          Surface Inset
                        </span>
                      </div>
                    </td>
                    <td className="py-4 px-4">
                      <Button variant="secondary">Export PDF</Button>
                    </td>
                    <td className="py-4 px-4">
                      <Button variant="secondary" leftIcon={<RotateCcw size={15} />}>
                        Reset Filter
                      </Button>
                    </td>
                    <td className="py-4 px-4">
                      <Button variant="secondary" rightIcon={<ChevronRight size={15} />}>
                        Details
                      </Button>
                    </td>
                    <td className="py-4 px-4">
                      <Button variant="secondary" loading loadingText="Exporting...">
                        Export PDF
                      </Button>
                    </td>
                    <td className="py-4 px-4">
                      <Button variant="secondary" disabled>
                        Export PDF
                      </Button>
                    </td>
                  </tr>

                  {/* Destructive Tier */}
                  <tr>
                    <td className="py-4 px-4 font-semibold text-[#17211B]">
                      <div className="flex flex-col">
                        <span>Destructive</span>
                        <span className="font-mono text-xs font-normal text-[#69756D]">
                          Critical Revocation
                        </span>
                      </div>
                    </td>
                    <td className="py-4 px-4">
                      <Button variant="destructive">Purge Node</Button>
                    </td>
                    <td className="py-4 px-4">
                      <Button variant="destructive" leftIcon={<Trash2 size={16} />}>
                        Delete Scan
                      </Button>
                    </td>
                    <td className="py-4 px-4">
                      <Button variant="destructive" rightIcon={<AlertTriangle size={15} />}>
                        Revoke Token
                      </Button>
                    </td>
                    <td className="py-4 px-4">
                      <Button variant="destructive" loading loadingText="Revoking...">
                        Purge Node
                      </Button>
                    </td>
                    <td className="py-4 px-4">
                      <Button variant="destructive" disabled>
                        Purge Node
                      </Button>
                    </td>
                  </tr>

                  {/* Outline Tier */}
                  <tr>
                    <td className="py-4 px-4 font-semibold text-[#17211B]">
                      <div className="flex flex-col">
                        <span>Outline</span>
                        <span className="font-mono text-xs font-normal text-[#69756D]">
                          White Border
                        </span>
                      </div>
                    </td>
                    <td className="py-4 px-4">
                      <Button variant="outline">Dismiss</Button>
                    </td>
                    <td className="py-4 px-4">
                      <Button variant="outline" leftIcon={<ExternalLink size={15} />}>
                        View Report
                      </Button>
                    </td>
                    <td className="py-4 px-4">
                      <Button variant="outline" rightIcon={<ChevronRight size={15} />}>
                        Next
                      </Button>
                    </td>
                    <td className="py-4 px-4">
                      <Button variant="outline" loading>
                        Loading
                      </Button>
                    </td>
                    <td className="py-4 px-4">
                      <Button variant="outline" disabled>
                        Dismiss
                      </Button>
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>

            {/* Sizing Tiers Demonstration */}
            <div className="pt-4 border-t border-[#E5E7EB] flex flex-wrap items-center justify-between gap-4">
              <div className="flex flex-wrap items-center gap-3">
                <Button size="lg" variant="primary">
                  48px Mobile Touch (lg)
                </Button>
                <Button size="md" variant="primary">
                  40px Desktop Default (md)
                </Button>
                <Button size="sm" variant="primary">
                  32px Compact (sm)
                </Button>
                <Button size="icon" variant="outline" aria-label="Settings button">
                  <Sliders size={18} />
                </Button>
              </div>
              <span className="text-xs text-[#69756D]">
                Standardized 8px padding increments &amp; accessible focus rings
              </span>
            </div>
          </div>
        </section>

        {/* ==========================================
            SECTION 2 — FORM CONTROLS & INPUTS
            ========================================== */}
        <section id="section-forms" className="space-y-4 text-left">
          <div className="flex items-baseline justify-between border-b border-[#E5E7EB] pb-2">
            <div>
              <span className="font-mono text-xs text-[#4E9F76] uppercase tracking-widest font-bold">
                02 // Data Intake
              </span>
              <h2 className="text-xl font-bold text-[#17211B]">Form Controls &amp; Input Fields</h2>
            </div>
            <span className="font-mono text-xs text-[#69756D]">Typed &amp; Accessible</span>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            {/* Standard TextField */}
            <div className="bg-white rounded-2xl p-6 border border-[#E5E7EB] shadow-xs flex flex-col justify-between space-y-4">
              <TextField
                label="Assessment Scope Tag"
                placeholder="e.g. RS-PROD-EAST-NODE"
                defaultValue="RS-PROD-EAST-NODE"
                helperText="Active input node with 2px emerald focus ring"
              />
              <TextField
                label="Port Restriction (Error State)"
                defaultValue="999999"
                error="Port must be an integer between 1 and 65535"
              />
              <TextField
                label="Disabled Control"
                defaultValue="Immutable Configuration Key"
                disabled
                helperText="Field is locked by organization policy"
              />
            </div>

            {/* UrlField & PasswordField */}
            <div className="bg-white rounded-2xl p-6 border border-[#E5E7EB] shadow-xs flex flex-col justify-between space-y-4">
              <UrlField
                label="Target Endpoint (UrlField)"
                value={targetUrl}
                onChange={(val) => setTargetUrl(val)}
                helperText="Full domain target with TLS routing & lock indicator"
              />
              <PasswordField
                label="API Access Token (PasswordField)"
                value={passwordValue}
                onChange={(e) => setPasswordValue(e.target.value)}
                helperText="Click eye icon or press space to toggle visibility"
              />
              <UrlField
                label="Target Endpoint (Error State)"
                defaultValue="ftp://invalid.internal"
                error="Only https:// secure endpoints permitted"
              />
            </div>

            {/* SearchField & Select */}
            <div className="bg-white rounded-2xl p-6 border border-[#E5E7EB] shadow-xs flex flex-col justify-between space-y-4">
              <div className="flex flex-col gap-1.5">
                <label className="font-semibold text-xs text-[#17211B]">
                  Search CVE Vulnerability Feed (SearchField)
                </label>
                <SearchField
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  onClear={() => setSearchQuery('')}
                  placeholder="Search CVEs, endpoints, hosts..."
                />
                <span className="text-xs text-[#69756D]">Type query or clear via X button</span>
              </div>

              <Select
                label="Scan Profile Strategy (Select)"
                value={scanStrategy}
                onChange={(e) => setScanStrategy(e.target.value)}
                helperText="Defines probe concurrency & packet throttle"
                options={[
                  { value: 'aggressive', label: 'Full Aggressive Penetration Probe (L4-L7)' },
                  { value: 'passive', label: 'Passive DNS & Header Enumeration Only' },
                  { value: 'owasp', label: 'OWASP Top 10 Surface Audit' },
                ]}
              />

              <Select
                label="Scan Depth Profile (Error State)"
                error="Selected profile requires enterprise license tier"
                options={[{ value: 'deep', label: 'Deep Multi-Region Red Team' }]}
              />
            </div>
          </div>
        </section>

        {/* ==========================================
            SECTION 3 — SELECTORS, CHECKBOXES & TABS
            ========================================== */}
        <section id="section-selectors" className="space-y-4 text-left">
          <div className="flex items-baseline justify-between border-b border-[#E5E7EB] pb-2">
            <div>
              <span className="font-mono text-xs text-[#4E9F76] uppercase tracking-widest font-bold">
                03 // Multi-Option Selectors
              </span>
              <h2 className="text-xl font-bold text-[#17211B]">
                Checkboxes, Radio Cards, Tabs &amp; Filter Chips
              </h2>
            </div>
            <span className="font-mono text-xs text-[#69756D]">Keyboard Navigable</span>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            {/* Checkbox Controls */}
            <div className="bg-white rounded-2xl p-6 border border-[#E5E7EB] shadow-xs space-y-4">
              <h3 className="text-base font-bold text-[#17211B]">Checkbox Primitives</h3>
              <div className="flex flex-col gap-3.5">
                <Checkbox
                  label="Auto-generate PDF Compliance Report"
                  helperText="Checked / Active state"
                  checked={checkboxState1}
                  onChange={(e) => setCheckboxState1(e.target.checked)}
                />
                <Checkbox
                  label="Notify Security Operations via Webhook"
                  helperText="Unchecked state"
                  checked={checkboxState2}
                  onChange={(e) => setCheckboxState2(e.target.checked)}
                />
                <Checkbox
                  label="Partial Node Synchronization"
                  helperText="Indeterminate state (mixed selection)"
                  indeterminate={true}
                  checked={false}
                  onChange={() => {}}
                />
                <Checkbox
                  label="Live Network Sniffing (Requires Root)"
                  helperText="Disabled / Insufficient Permissions"
                  disabled
                  checked={false}
                />
              </div>
            </div>

            {/* Radio Cards */}
            <div className="bg-white rounded-2xl p-6 border border-[#E5E7EB] shadow-xs space-y-4">
              <h3 className="text-base font-bold text-[#17211B]">RadioCard Groups</h3>
              <RadioCardGroup
                label="Audit Depth Preset"
                value={radioDepth}
                onChange={setRadioDepth}
              >
                <RadioCard
                  value="authenticated"
                  title="Authenticated Internal Scan"
                  description="Full token & privilege escalation testing"
                  tag="SELECTED"
                />
                <RadioCard
                  value="external"
                  title="External Perimeter Probe"
                  description="Public IP & exposed port telemetry"
                  tag="STANDBY"
                />
                <RadioCard
                  value="redteam"
                  title="Red Team Exploit Payload"
                  description="Requires privileged clearance"
                  disabled
                  tag="LOCKED"
                />
              </RadioCardGroup>
            </div>

            {/* Tabs & Filter Chips */}
            <div className="bg-white rounded-2xl p-6 border border-[#E5E7EB] shadow-xs space-y-5">
              <div>
                <h3 className="text-base font-bold text-[#17211B] mb-2">Tabs Component</h3>
                <Tabs defaultValue="findings" variant="pill">
                  <TabList aria-label="Demo tabs">
                    <TabTrigger value="findings" badge="14">
                      Findings
                    </TabTrigger>
                    <TabTrigger value="assets" badge="18">
                      Assets
                    </TabTrigger>
                    <TabTrigger value="history">History</TabTrigger>
                  </TabList>
                  <TabContent value="findings">
                    <p className="text-xs text-[#69756D] leading-relaxed">
                      Showing 14 active CVE vulnerability alerts on primary domain.
                    </p>
                  </TabContent>
                  <TabContent value="assets">
                    <p className="text-xs text-[#69756D] leading-relaxed">
                      18 indexed network assets across AWS us-east and Cloudflare edge.
                    </p>
                  </TabContent>
                  <TabContent value="history">
                    <p className="text-xs text-[#69756D] leading-relaxed">
                      Audit history: Last full scan ran 12 minutes ago with exit code 0.
                    </p>
                  </TabContent>
                </Tabs>
              </div>

              <div className="pt-3 border-t border-[#E5E7EB] space-y-2">
                <span className="text-xs font-semibold uppercase tracking-wider text-[#69756D]">
                  Filter Chips with Count Badges
                </span>
                <div className="flex flex-wrap gap-2">
                  <FilterChip
                    active={activeChip === 'all'}
                    count={18}
                    onClick={() => setActiveChip('all')}
                  >
                    All Targets
                  </FilterChip>
                  <FilterChip
                    active={activeChip === 'critical'}
                    count={2}
                    onClick={() => setActiveChip('critical')}
                  >
                    Critical
                  </FilterChip>
                  <FilterChip
                    active={activeChip === 'remediated'}
                    count={9}
                    onClick={() => setActiveChip('remediated')}
                    onRemove={() =>
                      addToast({
                        title: 'Filter Removed',
                        message: 'Cleared Remediated filter chip',
                        variant: 'info',
                      })
                    }
                  >
                    Remediated
                  </FilterChip>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* ==========================================
            SECTION 4 — BADGES & STATUS INDICATORS
            ========================================== */}
        <section id="section-badges" className="space-y-4 text-left">
          <div className="flex items-baseline justify-between border-b border-[#E5E7EB] pb-2">
            <div>
              <span className="font-mono text-xs text-[#4E9F76] uppercase tracking-widest font-bold">
                04 // Risk Stratification
              </span>
              <h2 className="text-xl font-bold text-[#17211B]">
                Badges, Severity Pills &amp; Status Tags
              </h2>
            </div>
            <span className="font-mono text-xs text-[#69756D]">WCAG 2.2 AA Contrast Calibrated</span>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
            {/* Severity Badges Card */}
            <div className="bg-white rounded-2xl p-6 border border-[#E5E7EB] shadow-xs space-y-3.5">
              <div>
                <h3 className="text-base font-bold text-[#17211B]">
                  SeverityBadge (Icon + Label)
                </h3>
                <p className="text-xs text-[#69756D]">
                  Rule: Severity is never conveyed by color alone
                </p>
              </div>

              <div className="flex flex-col gap-2">
                <div className="flex items-center justify-between p-2 rounded-lg bg-[#F4F5F7]">
                  <SeverityBadge severity="critical" />
                  <span className="font-mono text-xs text-[#991B1B]">#991B1B (6.8:1)</span>
                </div>
                <div className="flex items-center justify-between p-2 rounded-lg bg-[#F4F5F7]">
                  <SeverityBadge severity="high" />
                  <span className="font-mono text-xs text-[#CF1919]">#CF1919 (4.5:1)</span>
                </div>
                <div className="flex items-center justify-between p-2 rounded-lg bg-[#F4F5F7]">
                  <SeverityBadge severity="medium" />
                  <span className="font-mono text-xs text-[#B45309]">#B45309 (4.5:1)</span>
                </div>
                <div className="flex items-center justify-between p-2 rounded-lg bg-[#F4F5F7]">
                  <SeverityBadge severity="low" />
                  <span className="font-mono text-xs text-[#205EE6]">#205EE6 (4.5:1)</span>
                </div>
                <div className="flex items-center justify-between p-2 rounded-lg bg-[#F4F5F7]">
                  <SeverityBadge severity="informational" />
                  <span className="font-mono text-xs text-[#617188]">#617188 (4.5:1)</span>
                </div>
                <div className="flex items-center justify-between p-2 rounded-lg bg-[#F4F5F7]">
                  <SeverityBadge severity="passed" />
                  <span className="font-mono text-xs text-[#26734D]">#26734D (5.0:1)</span>
                </div>
              </div>
            </div>

            {/* Status Badges Card */}
            <div className="bg-white rounded-2xl p-6 border border-[#E5E7EB] shadow-xs space-y-3.5">
              <div>
                <h3 className="text-base font-bold text-[#17211B]">
                  StatusBadge (Engine Telemetry)
                </h3>
                <p className="text-xs text-[#69756D]">
                  Completed, Running (Animated), Failed, Queued
                </p>
              </div>

              <div className="flex flex-col gap-2.5">
                <div className="flex items-center justify-between p-2.5 rounded-lg bg-[#F4F5F7]">
                  <StatusBadge status="completed" />
                  <span className="font-mono text-xs text-[#26734D] font-bold">100% DONE</span>
                </div>
                <div className="flex items-center justify-between p-2.5 rounded-lg bg-[#F4F5F7]">
                  <StatusBadge status="running" />
                  <span className="font-mono text-xs text-[#26734D] font-bold">62% ACTIVE</span>
                </div>
                <div className="flex items-center justify-between p-2.5 rounded-lg bg-[#F4F5F7]">
                  <StatusBadge status="failed" />
                  <span className="font-mono text-xs text-[#93000A] font-bold">ERR_TIMEOUT</span>
                </div>
                <div className="flex items-center justify-between p-2.5 rounded-lg bg-[#F4F5F7]">
                  <StatusBadge status="queued" />
                  <span className="font-mono text-xs text-[#69756D]">DISPATCH POS #2</span>
                </div>
              </div>
            </div>

            {/* VerificationBadges Card */}
            <div className="bg-white rounded-2xl p-6 border border-[#E5E7EB] shadow-xs space-y-3.5">
              <div>
                <h3 className="text-base font-bold text-[#17211B]">
                  VerificationBadge &amp; Utility
                </h3>
                <p className="text-xs text-[#69756D]">
                  Confirmed, Potential match, Unverified states
                </p>
              </div>

              <div className="flex flex-col gap-2.5">
                <div className="flex items-center justify-between p-2.5 rounded-lg bg-[#F4F5F7]">
                  <VerificationBadge status="confirmed" label="CONFIRMED EXPLOITABLE" />
                  <span className="text-xs text-[#BA1A1A] font-bold">PoC Ready</span>
                </div>
                <div className="flex items-center justify-between p-2.5 rounded-lg bg-[#F4F5F7]">
                  <VerificationBadge status="potential" label="POTENTIAL MATCH" />
                  <span className="text-xs text-[#69756D]">Heuristic</span>
                </div>
                <div className="flex items-center justify-between p-2.5 rounded-lg bg-[#F4F5F7]">
                  <VerificationBadge status="unverified" label="UNVERIFIED SIGNATURE" />
                  <span className="text-xs text-[#69756D]">Triage</span>
                </div>
                <div className="flex items-center justify-between p-2.5 rounded-lg bg-[#F4F5F7]">
                  <VerificationBadge status="in_scope" label="IN AUDIT SCOPE" />
                  <span className="text-xs text-[#26734D] font-bold">Explicit</span>
                </div>
                <div className="flex items-center justify-between p-2.5 rounded-lg bg-[#F4F5F7]">
                  <DemoBadge />
                  <TargetBadge target="https://api.demo.example.com" />
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* ==========================================
            SECTION 5 — METRIC & TELEMETRY CARDS
            ========================================== */}
        <section id="section-metrics" className="space-y-4 text-left">
          <div className="flex items-baseline justify-between border-b border-[#E5E7EB] pb-2">
            <div>
              <span className="font-mono text-xs text-[#4E9F76] uppercase tracking-widest font-bold">
                05 // Composite Telemetry
              </span>
              <h2 className="text-xl font-bold text-[#17211B]">Metric Cards &amp; Container Architecture</h2>
            </div>
            <span className="font-mono text-xs text-[#69756D]">Deep-Green &amp; White Variants</span>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
            {/* Deep-Green Variant Card (Cols 1-5) */}
            <div className="lg:col-span-5">
              <MetricCard
                variant="deep-green"
                title="Target Posture Index"
                subtitle="Overall Security Score"
                value="76 / 100"
                progress={76}
                trend={{ value: '+4.2 pts', positive: true, label: 'vs last scan' }}
                badge={
                  <span className="inline-flex items-center gap-1 px-3 py-1 rounded-full bg-[#26734D] text-white font-mono text-xs font-bold shadow-inner">
                    <span className="w-1.5 h-1.5 rounded-full bg-[#A6F3C4]" />
                    MODERATE RISK
                  </span>
                }
                footer={
                  <div className="flex items-center justify-between font-mono text-xs text-[#A6F3C4]">
                    <span>Critical: 0</span>
                    <span>High Findings: 2</span>
                    <span>Surface Health: Good</span>
                  </div>
                }
              />
            </div>

            {/* White Variant Card (Cols 6-12) */}
            <div className="lg:col-span-7">
              <MetricCard
                variant="white"
                title="Perimeter Inventory"
                subtitle="Active web endpoints, load balancers and DB relays"
                value="18 Discovered Assets"
                icon={<Shield size={20} />}
                trend={{ value: '+3 new', positive: true, label: 'this week' }}
                badge={
                  <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-md bg-[#B3EDC9] text-[#1B5238] font-mono text-xs font-bold">
                    100% INDEXED
                  </span>
                }
                footer={
                  <div className="flex flex-wrap items-center justify-between gap-3 text-xs">
                    <div className="flex items-center gap-3">
                      <span className="flex items-center gap-1.5 font-medium">
                        <span className="w-2.5 h-2.5 rounded-full bg-[#1B5238]" /> 12 Web Endpoints
                      </span>
                      <span className="flex items-center gap-1.5 font-medium">
                        <span className="w-2.5 h-2.5 rounded-full bg-[#4E9F76]" /> 4 DB Relays
                      </span>
                      <span className="flex items-center gap-1.5 font-medium">
                        <span className="w-2.5 h-2.5 rounded-full bg-[#69756D]" /> 2 Load Balancers
                      </span>
                    </div>
                    <Button
                      variant="ghost"
                      size="sm"
                      rightIcon={<ArrowRight size={14} />}
                      onClick={() =>
                        addToast({
                          title: 'Inventory Action',
                          message: 'Navigating to full inventory ledger',
                          variant: 'info',
                        })
                      }
                    >
                      Inventory Log
                    </Button>
                  </div>
                }
              >
                {/* Visual sparkline bars */}
                <div className="my-2 flex items-end gap-2 h-14 pt-2">
                  <div className="flex-1 bg-[#F4F5F7] rounded-t h-[40%] hover:bg-[#26734D] transition-colors" />
                  <div className="flex-1 bg-[#F4F5F7] rounded-t h-[55%] hover:bg-[#26734D] transition-colors" />
                  <div className="flex-1 bg-[#F4F5F7] rounded-t h-[50%] hover:bg-[#26734D] transition-colors" />
                  <div className="flex-1 bg-[#F4F5F7] rounded-t h-[75%] hover:bg-[#26734D] transition-colors" />
                  <div className="flex-1 bg-[#F4F5F7] rounded-t h-[65%] hover:bg-[#26734D] transition-colors" />
                  <div className="flex-1 bg-[#26734D] rounded-t h-[100%]" />
                </div>
              </MetricCard>
            </div>
          </div>

          {/* Standard Card Container */}
          <div className="pt-2">
            <Card>
              <CardHeader>
                <div className="flex items-center justify-between">
                  <div>
                    <CardTitle>Standard Card Architecture</CardTitle>
                    <CardDescription>
                      16px radius, Level 1 drop shadow, and crisp 1px hairline border
                    </CardDescription>
                  </div>
                  <Button variant="outline" size="sm">
                    Configure
                  </Button>
                </div>
              </CardHeader>
              <CardContent>
                <p className="text-sm text-[#69756D] leading-relaxed">
                  Every card within ReconShield utilizes a strict 16px geometry, reinforced by subtle
                  ambient drop shadows. Sub-headers use muted header bands with divider lines to segment
                  configuration modules cleanly.
                </p>
              </CardContent>
              <CardFooter className="justify-between text-xs text-[#69756D]">
                <span>Status: Fully compliant with Stitch component board</span>
                <span className="font-mono text-[#26734D] font-bold">Level 1 Elevation</span>
              </CardFooter>
            </Card>
          </div>
        </section>

        {/* ==========================================
            SECTION 6 — DATA TABLE & PAGINATION
            ========================================== */}
        <section id="section-datatable" className="space-y-4 text-left">
          <div className="flex items-baseline justify-between border-b border-[#E5E7EB] pb-2">
            <div>
              <span className="font-mono text-xs text-[#4E9F76] uppercase tracking-widest font-bold">
                06 // Tabular Data Grid
              </span>
              <h2 className="text-xl font-bold text-[#17211B]">DataTable &amp; Pagination</h2>
            </div>
            <span className="font-mono text-xs text-[#69756D]">
              Sortable Headers, Sticky Header, Responsive Card Fallback
            </span>
          </div>

          <div className="space-y-4">
            <DataTable
              columns={tableColumns}
              data={SAMPLE_FINDINGS}
              keyField="id"
              selectable
              selectedKeys={selectedTableKeys}
              onSelectionChange={setSelectedTableKeys}
              sortColumn={tableSortCol}
              sortDirection={tableSortDir}
              onSort={handleTableSort}
              renderMobileCard={(item, _idx, isSelected) => (
                <div
                  className={`p-4 rounded-xl border bg-white ${
                    isSelected ? 'border-[#26734D] bg-[#DDF4E5]/20' : 'border-[#E5E7EB]'
                  }`}
                >
                  <div className="flex items-start justify-between">
                    <div className="flex flex-col">
                      <span className="font-mono text-sm font-bold text-[#17211B]">
                        {item.host}
                      </span>
                      <span className="font-mono text-xs text-[#69756D]">{item.ip}</span>
                    </div>
                    <SeverityBadge severity={item.severity} size="sm" />
                  </div>
                  <div className="mt-3 pt-2 border-t border-[#E5E7EB] flex items-center justify-between text-xs text-[#69756D]">
                    <span>{item.service}</span>
                    <span className="font-mono">{item.port}</span>
                  </div>
                </div>
              )}
            />

            <div className="bg-white p-4 rounded-2xl border border-[#E5E7EB] shadow-xs">
              <Pagination
                currentPage={currentPage}
                totalPages={4}
                totalItems={38}
                pageSize={10}
                onPageChange={setCurrentPage}
              />
            </div>
          </div>
        </section>

        {/* ==========================================
            SECTION 7 — STEPPER & PROGRESS BAR
            ========================================== */}
        <section id="section-stepper" className="space-y-4 text-left">
          <div className="flex items-baseline justify-between border-b border-[#E5E7EB] pb-2">
            <div>
              <span className="font-mono text-xs text-[#4E9F76] uppercase tracking-widest font-bold">
                07 // Workflow Lifecycle
              </span>
              <h2 className="text-xl font-bold text-[#17211B]">Workflow Stepper &amp; Progress Bars</h2>
            </div>
            <span className="font-mono text-xs text-[#69756D]">
              Pending, In Progress, Completed, Failed, Skipped
            </span>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
            {/* Stepper (Vertical) (Cols 1-7) */}
            <div className="lg:col-span-7 bg-white rounded-2xl p-6 border border-[#E5E7EB] shadow-xs space-y-4">
              <div className="flex items-center justify-between">
                <div>
                  <h3 className="text-base font-bold text-[#17211B]">
                    Assessment Lifecycle Stepper (Vertical)
                  </h3>
                  <p className="text-xs text-[#69756D]">Interactive click handlers supported</p>
                </div>
                <span className="font-mono text-xs font-bold text-[#26734D]">
                  Step 3 of 6 (Active)
                </span>
              </div>

              <Stepper
                steps={stepperItems}
                orientation="vertical"
                onStepClick={(idx, step) =>
                  addToast({
                    title: `Step Clicked: ${idx + 1}`,
                    message: `${step.label} (${step.status})`,
                    variant: 'info',
                  })
                }
              />
            </div>

            {/* Stepper (Horizontal) & Progress Bars (Cols 8-12) */}
            <div className="lg:col-span-5 bg-white rounded-2xl p-6 border border-[#E5E7EB] shadow-xs flex flex-col justify-between space-y-6">
              <div className="space-y-4">
                <h3 className="text-base font-bold text-[#17211B]">
                  Horizontal Stepper Preview
                </h3>
                <Stepper
                  steps={[
                    { label: 'Enum', status: 'completed' },
                    { label: 'Probe', status: 'in_progress' },
                    { label: 'Audit', status: 'pending' },
                  ]}
                  orientation="horizontal"
                />
              </div>

              <div className="space-y-4 pt-4 border-t border-[#E5E7EB]">
                <h3 className="text-base font-bold text-[#17211B]">
                  ProgressBar Color Variants
                </h3>

                <ProgressBar
                  value={76}
                  label="Primary Action Progress"
                  showValue
                  variant="primary"
                />
                <ProgressBar
                  value={100}
                  label="Passed / Remediated Target"
                  showValue
                  variant="success"
                />
                <ProgressBar
                  value={48}
                  label="Warning Threshold Breach"
                  showValue
                  variant="warning"
                />
                <ProgressBar
                  value={22}
                  label="High Error Rate Egress"
                  showValue
                  variant="error"
                />
              </div>
            </div>
          </div>
        </section>

        {/* ==========================================
            SECTION 8 — FEEDBACK, MODALS, SHEETS & TOASTS
            ========================================== */}
        <section id="section-feedback" className="space-y-4 text-left">
          <div className="flex items-baseline justify-between border-b border-[#E5E7EB] pb-2">
            <div>
              <span className="font-mono text-xs text-[#4E9F76] uppercase tracking-widest font-bold">
                08 // Interactive Dialogs &amp; Alerts
              </span>
              <h2 className="text-xl font-bold text-[#17211B]">
                Dialog, ConfirmDialog, BottomSheet &amp; Toasts
              </h2>
            </div>
            <span className="font-mono text-xs text-[#69756D]">
              Portals, Focus Traps &amp; Escape Listeners
            </span>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
            {/* Modal Controls Card */}
            <div className="bg-white rounded-2xl p-6 border border-[#E5E7EB] shadow-xs space-y-4">
              <h3 className="text-base font-bold text-[#17211B]">Modals &amp; Drawers</h3>
              <p className="text-xs text-[#69756D]">
                Test accessible modal dialogs with keyboard focus traps and background scroll lock.
              </p>

              <div className="flex flex-col gap-2.5 pt-2">
                <Button variant="primary" onClick={() => setIsDialogOpen(true)}>
                  Open Standard Dialog
                </Button>
                <Button variant="destructive" onClick={() => setIsConfirmOpen(true)}>
                  Open ConfirmDialog (Abort Scan)
                </Button>
                <Button variant="secondary" onClick={() => setIsSheetOpen(true)}>
                  Open Mobile BottomSheet
                </Button>
              </div>

              <div className="pt-3 border-t border-[#E5E7EB] space-y-2">
                <span className="text-xs font-semibold uppercase tracking-wider text-[#69756D]">
                  Accessible Tooltip
                </span>
                <div>
                  <Tooltip content="CVSS v3.1 Temporal Metrics Applied (Score 7.2)">
                    <Button variant="outline" size="sm" leftIcon={<AlertTriangle size={14} />}>
                      Hover or Focus for Tooltip
                    </Button>
                  </Tooltip>
                </div>
              </div>
            </div>

            {/* Toast System Triggers */}
            <div className="bg-white rounded-2xl p-6 border border-[#E5E7EB] shadow-xs space-y-4">
              <h3 className="text-base font-bold text-[#17211B]">Toast Notification System</h3>
              <p className="text-xs text-[#69756D]">
                Dispatches announcements with aria-live polite and assertive roles.
              </p>

              <div className="grid grid-cols-2 gap-2 pt-2">
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() =>
                    addToast({
                      title: 'Scan Started',
                      message: 'Probe engine dispatched across 4 nodes',
                      variant: 'success',
                    })
                  }
                >
                  Success Toast
                </Button>

                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() =>
                    addToast({
                      title: 'Socket Error',
                      message: 'Connection timed out on port 443',
                      variant: 'error',
                    })
                  }
                >
                  Error Toast
                </Button>

                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() =>
                    addToast({
                      title: 'Rate Limit Imminent',
                      message: 'Target server returned HTTP 429 warnings',
                      variant: 'warning',
                    })
                  }
                >
                  Warning Toast
                </Button>

                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() =>
                    addToast({
                      title: 'Telemetry Synced',
                      message: 'New CVE dictionary updated from NVD',
                      variant: 'info',
                    })
                  }
                >
                  Info Toast
                </Button>
              </div>

              {/* Inline Toast Previews */}
              <div className="pt-2 border-t border-[#E5E7EB] space-y-2">
                <span className="text-xs font-semibold uppercase tracking-wider text-[#69756D]">
                  Static Toast Previews
                </span>
                <Toast
                  id="static-1"
                  variant="success"
                  title="Assessment Dispatched"
                  message="Task RS-2026-0024 queued successfully across 4 probe daemons."
                  duration={0}
                  onDismiss={() => {}}
                />
              </div>
            </div>

            {/* Empty & Error State Containers */}
            <div className="bg-white rounded-2xl p-6 border border-[#E5E7EB] shadow-xs space-y-4">
              <h3 className="text-base font-bold text-[#17211B]">Empty &amp; Error States</h3>

              <div className="space-y-4">
                <EmptyState
                  icon={<Search size={22} />}
                  title="No CVE Findings Match Filter"
                  description="Adjust severity thresholds or reset active domain filters."
                  action={
                    <Button variant="primary" size="sm">
                      Reset Filters
                    </Button>
                  }
                />

                <ErrorState
                  title="Handshake Failed"
                  message="Target server refused TLS 1.3 handshake."
                  retryLabel="Retry Handshake"
                  onRetry={() =>
                    addToast({
                      title: 'Retrying',
                      message: 'Attempting TLS reconnection...',
                      variant: 'info',
                    })
                  }
                />
              </div>
            </div>
          </div>
        </section>

        {/* ==========================================
            SECTION 9 — MONOSPACE EVIDENCE & SKELETONS
            ========================================== */}
        <section id="section-evidence" className="space-y-4 text-left">
          <div className="flex items-baseline justify-between border-b border-[#E5E7EB] pb-2">
            <div>
              <span className="font-mono text-xs text-[#4E9F76] uppercase tracking-widest font-bold">
                09 // Technical Telemetry
              </span>
              <h2 className="text-xl font-bold text-[#17211B]">
                CodeBlock (Monospace Evidence) &amp; Shimmer Skeletons
              </h2>
            </div>
            <span className="font-mono text-xs text-[#69756D]">Line Numbers &amp; Clipboard Copy</span>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
            {/* CodeBlock (Cols 1-7) */}
            <div className="lg:col-span-7 bg-white rounded-2xl p-6 border border-[#E5E7EB] shadow-xs space-y-4">
              <div className="flex items-center justify-between">
                <div>
                  <h3 className="text-base font-bold text-[#17211B]">
                    CodeBlock (Technical Proof-of-Concept)
                  </h3>
                  <p className="text-xs text-[#69756D]">
                    Displays raw HTTP requests, CVE payloads, and terminal evidence
                  </p>
                </div>
              </div>

              <CodeBlock
                code={sampleEvidence}
                language="http"
                title="HTTP Request / Response Dump (CVE-2023-4863)"
                showLineNumbers={true}
              />
            </div>

            {/* Skeletons (Cols 8-12) */}
            <div className="lg:col-span-5 bg-white rounded-2xl p-6 border border-[#E5E7EB] shadow-xs space-y-5">
              <div>
                <h3 className="text-base font-bold text-[#17211B]">Shimmer Skeletons</h3>
                <p className="text-xs text-[#69756D]">
                  Loading placeholders for cards, avatars and rows
                </p>
              </div>

              <div className="space-y-4">
                <SkeletonCard />

                <div className="flex items-center gap-3 p-4 rounded-xl border border-[#E5E7EB] bg-[#F8FAF8]">
                  <SkeletonCircle size={44} />
                  <div className="flex-1">
                    <SkeletonText lines={2} />
                  </div>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* ==========================================
            FOOTER SPECIFICATION NOTE
            ========================================== */}
        <footer className="pt-8 border-t border-[#E5E7EB] flex flex-col sm:flex-row items-center justify-between gap-4 text-xs text-[#69756D]">
          <div className="flex items-center gap-2">
            <span className="w-2 h-2 rounded-full bg-[#26734D]" />
            <span>ReconShield Design Language System • Specification RS-2026-UI</span>
          </div>
          <div className="flex items-center gap-3 font-mono text-[11px]">
            <span>WCAG 2.2 AA Verified</span>
            <span>•</span>
            <span>Inter Variable Typography</span>
            <span>•</span>
            <span>1440px Grid Baseline</span>
          </div>
        </footer>
      </div>

      {/* ==========================================
          INTERACTIVE MODALS & BOTTOMSHEET
          ========================================== */}
      <Dialog
        isOpen={isDialogOpen}
        onClose={() => setIsDialogOpen(false)}
        title="Assessment Scope Configuration"
        description="Verify endpoints and scan parameters before initiating automated probe daemons."
      >
        <div className="space-y-4 text-left">
          <UrlField
            label="Verified Host"
            defaultValue="api.demo.example.com"
            helperText="Authenticated with organization credentials"
          />
          <Select
            label="Rate Limit Throttle"
            options={[
              { value: 'standard', label: '100 requests / second' },
              { value: 'gentle', label: '10 requests / second (Safe)' },
            ]}
          />
          <div className="flex items-center justify-end gap-2.5 pt-3 border-t border-[#E5E7EB]">
            <Button variant="outline" size="sm" onClick={() => setIsDialogOpen(false)}>
              Cancel
            </Button>
            <Button
              variant="primary"
              size="sm"
              onClick={() => {
                setIsDialogOpen(false);
                addToast({
                  title: 'Scope Confirmed',
                  message: 'Parameters saved for task dispatch',
                  variant: 'success',
                })
              }}
            >
              Save Parameters
            </Button>
          </div>
        </div>
      </Dialog>

      <ConfirmDialog
        isOpen={isConfirmOpen}
        onClose={() => setIsConfirmOpen(false)}
        onConfirm={() => {
          setIsConfirmOpen(false);
          addToast({
            title: 'Scan Terminated',
            message: 'All network sockets terminated immediately',
            variant: 'error',
          });
        }}
        title="Abort Security Assessment?"
        description="Cancelling will immediately terminate all active network sockets and discard partial CVE telemetry: 12 scanned endpoints will retain unverified status."
        confirmLabel="Confirm Abort"
        cancelLabel="Resume Probe"
        variant="destructive"
      />

      <BottomSheet
        isOpen={isSheetOpen}
        onClose={() => setIsSheetOpen(false)}
        title="Mobile Vulnerability Filter Options"
        footer={
          <>
            <Button variant="outline" size="sm" onClick={() => setIsSheetOpen(false)}>
              Reset
            </Button>
            <Button
              variant="primary"
              size="sm"
              onClick={() => {
                setIsSheetOpen(false);
                addToast({
                  title: 'Filters Applied',
                  message: 'Sorted by CVSS Score (Descending)',
                  variant: 'success',
                });
              }}
            >
              Apply Filter
            </Button>
          </>
        }
      >
        <div className="space-y-4">
          <p className="text-xs text-[#69756D]">
            Filter and sort telemetry data across mobile viewports:
          </p>
          <RadioCardGroup
            value={radioDepth}
            onChange={setRadioDepth}
            label="Sort Criteria"
          >
            <RadioCard
              value="cvss"
              title="Highest CVSS Score (Descending)"
              description="Critical vulnerabilities displayed first"
            />
            <RadioCard
              value="host"
              title="Alphabetical by Hostname"
              description="Ordered A to Z across subdomains"
            />
          </RadioCardGroup>
        </div>
      </BottomSheet>
    </div>
  );
}
