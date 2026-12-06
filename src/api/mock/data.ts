/**
 * src/api/mock/data.ts
 *
 * Canonical demo dataset — matches the Stitch design screens exactly:
 *   • Organization: Acme Security Corp
 *   • Primary target: demo.example.com  / report RS-2026-0024
 *   • 24 assessments total, 18 assets, 12 findings, 3 high-risk
 *
 * All data is frozen at module load time; mutable live-assessment state
 * is managed in the mock engine (engine.ts).
 */
import type {
  User,
  Assessment,
  AssessmentStep,
  Finding,
  Asset,
  Report,
  Notification,
  Settings,
  DashboardStats,
} from '../schemas';

// ─────────────────────────────────────────────────────────────
// User
// ─────────────────────────────────────────────────────────────

export const MOCK_USER: User = {
  id: 'u-001',
  name: 'Jason Rivera',
  email: 'jason.rivera@acmesecurity.io',
  role: 'security_assessor',
  avatarInitials: 'JR',
  organizationName: 'Acme Security Corp',
  createdAt: '2026-01-15T09:00:00.000Z',
  lastLoginAt: '2026-10-20T06:45:00.000Z',
  isActive: true,
};

// ─────────────────────────────────────────────────────────────
// Assessment steps template
// ─────────────────────────────────────────────────────────────

export const COMPLETED_STEPS: AssessmentStep[] = [
  {
    key: 'enumeration',
    label: 'Target Enumeration & Subdomains',
    state: 'completed',
    message: 'Discovered 18 active DNS endpoints',
    startedAt: '2026-10-10T08:02:00.000Z',
    completedAt: '2026-10-10T08:18:00.000Z',
    durationSeconds: 960,
  },
  {
    key: 'port_scan',
    label: 'Port & Protocol Fingerprinting',
    state: 'completed',
    message: 'L4 SYN scan complete on ports 1–65535',
    startedAt: '2026-10-10T08:18:00.000Z',
    completedAt: '2026-10-10T08:52:00.000Z',
    durationSeconds: 2040,
  },
  {
    key: 'vulnerability_probe',
    label: 'Active Vulnerability Probing',
    state: 'completed',
    message: 'Executed 2,347 probe sequences',
    startedAt: '2026-10-10T08:52:00.000Z',
    completedAt: '2026-10-10T09:38:00.000Z',
    durationSeconds: 2760,
  },
  {
    key: 'threat_analysis',
    label: 'Threat Posture Analysis',
    state: 'completed',
    message: 'Risk matrix scored against CVSS 3.1',
    startedAt: '2026-10-10T09:38:00.000Z',
    completedAt: '2026-10-10T10:08:00.000Z',
    durationSeconds: 1800,
  },
  {
    key: 'report_generation',
    label: 'Report Generation',
    state: 'completed',
    message: 'PDF + CSV exports ready',
    startedAt: '2026-10-10T10:08:00.000Z',
    completedAt: '2026-10-10T10:22:00.000Z',
    durationSeconds: 840,
  },
];

export const FAILED_STEPS: AssessmentStep[] = [
  {
    key: 'enumeration',
    label: 'Target Enumeration & Subdomains',
    state: 'completed',
    message: 'Found 1 endpoint',
    startedAt: '2026-09-20T16:00:00.000Z',
    completedAt: '2026-09-20T16:03:00.000Z',
    durationSeconds: 180,
  },
  {
    key: 'port_scan',
    label: 'Port & Protocol Fingerprinting',
    state: 'failed',
    message: 'Connection timeout after 30s — target unreachable',
    startedAt: '2026-09-20T16:03:00.000Z',
  },
  { key: 'vulnerability_probe', label: 'Active Vulnerability Probing', state: 'skipped' },
  { key: 'threat_analysis', label: 'Threat Posture Analysis', state: 'skipped' },
  { key: 'report_generation', label: 'Report Generation', state: 'skipped' },
];

// ─────────────────────────────────────────────────────────────
// Assessments — 24 total to match stats
// ─────────────────────────────────────────────────────────────

const buildCompleted = (
  overrides: Partial<Assessment> & Pick<Assessment, 'id' | 'reportId' | 'targetUrl'>,
): Assessment => ({
  profile: 'standard',
  status: 'completed',
  progress: 100,
  steps: COMPLETED_STEPS,
  highestSeverity: null,
  findingsCount: 0,
  criticalCount: 0,
  highCount: 0,
  mediumCount: 0,
  lowCount: 0,
  informationalCount: 0,
  assetsDiscovered: 0,
  initiatedBy: 'Jason Rivera',
  ...overrides,
});

export const MOCK_ASSESSMENTS: Assessment[] = [
  // ── Primary live-demo assessment (will be advanced by engine)
  {
    id: 'a-001',
    reportId: 'RS-2026-0024',
    targetUrl: 'https://demo.example.com',
    profile: 'deep',
    status: 'completed',
    startedAt: '2026-10-10T08:00:00.000Z',
    finishedAt: '2026-10-10T10:22:00.000Z',
    progress: 100,
    steps: COMPLETED_STEPS,
    highestSeverity: 'critical',
    findingsCount: 12,
    criticalCount: 1,
    highCount: 2,
    mediumCount: 5,
    lowCount: 4,
    informationalCount: 0,
    assetsDiscovered: 18,
    initiatedBy: 'Jason Rivera',
    notes: 'Full perimeter scan — demo.example.com and all subdomains',
  },
  buildCompleted({
    id: 'a-002',
    reportId: 'RS-2026-0023',
    targetUrl: 'https://api.example.com',
    profile: 'api_only',
    startedAt: '2026-10-05T14:00:00.000Z',
    finishedAt: '2026-10-05T15:45:00.000Z',
    highestSeverity: 'high',
    findingsCount: 6,
    criticalCount: 0,
    highCount: 1,
    mediumCount: 3,
    lowCount: 2,
    informationalCount: 0,
    assetsDiscovered: 7,
  }),
  {
    id: 'a-003',
    reportId: 'RS-2026-0025',
    targetUrl: 'https://staging.example.com',
    profile: 'standard',
    status: 'running',
    startedAt: '2026-10-20T11:30:00.000Z',
    progress: 42,
    steps: [
      {
        key: 'enumeration',
        label: 'Target Enumeration & Subdomains',
        state: 'completed',
        message: 'Discovered 5 endpoints',
        startedAt: '2026-10-20T11:30:00.000Z',
        completedAt: '2026-10-20T11:41:00.000Z',
        durationSeconds: 660,
      },
      {
        key: 'port_scan',
        label: 'Port & Protocol Fingerprinting',
        state: 'in_progress',
        message: 'Scanning ports 1024–8192 (42% complete)',
        startedAt: '2026-10-20T11:41:00.000Z',
      },
      { key: 'vulnerability_probe', label: 'Active Vulnerability Probing', state: 'pending' },
      { key: 'threat_analysis', label: 'Threat Posture Analysis', state: 'pending' },
      { key: 'report_generation', label: 'Report Generation', state: 'pending' },
    ],
    highestSeverity: null,
    findingsCount: 0,
    criticalCount: 0,
    highCount: 0,
    mediumCount: 0,
    lowCount: 0,
    informationalCount: 0,
    assetsDiscovered: 5,
    initiatedBy: 'Jason Rivera',
    notes: 'Staging environment — pre-release validation',
  },
  buildCompleted({
    id: 'a-004',
    reportId: 'RS-2026-0022',
    targetUrl: 'https://shop.example.com',
    profile: 'deep',
    startedAt: '2026-09-28T09:00:00.000Z',
    finishedAt: '2026-09-28T11:30:00.000Z',
    highestSeverity: 'critical',
    findingsCount: 9,
    criticalCount: 2,
    highCount: 3,
    mediumCount: 3,
    lowCount: 1,
    informationalCount: 0,
    assetsDiscovered: 12,
    notes: 'E-commerce checkout flow & payment gateway',
  }),
  {
    id: 'a-005',
    reportId: 'RS-2026-0021',
    targetUrl: 'https://admin.example.com',
    profile: 'standard',
    status: 'failed',
    startedAt: '2026-09-20T16:00:00.000Z',
    progress: 15,
    steps: FAILED_STEPS,
    highestSeverity: null,
    findingsCount: 0,
    criticalCount: 0,
    highCount: 0,
    mediumCount: 0,
    lowCount: 0,
    informationalCount: 0,
    assetsDiscovered: 0,
    initiatedBy: 'Jason Rivera',
    errorMessage: 'Target unreachable: connection timeout after 30s on all ports',
  },
  buildCompleted({
    id: 'a-006',
    reportId: 'RS-2026-0020',
    targetUrl: 'https://auth.example.com',
    startedAt: '2026-09-15T10:00:00.000Z',
    finishedAt: '2026-09-15T11:20:00.000Z',
    highestSeverity: 'high',
    findingsCount: 4,
    criticalCount: 0,
    highCount: 2,
    mediumCount: 1,
    lowCount: 1,
    informationalCount: 0,
    assetsDiscovered: 3,
  }),
  buildCompleted({
    id: 'a-007',
    reportId: 'RS-2026-0019',
    targetUrl: 'https://cdn.example.com',
    profile: 'surface',
    startedAt: '2026-09-10T09:00:00.000Z',
    finishedAt: '2026-09-10T09:38:00.000Z',
    highestSeverity: 'medium',
    findingsCount: 2,
    mediumCount: 1,
    lowCount: 1,
    assetsDiscovered: 2,
  }),
  buildCompleted({
    id: 'a-008',
    reportId: 'RS-2026-0018',
    targetUrl: 'https://mail.example.com',
    startedAt: '2026-09-01T08:30:00.000Z',
    finishedAt: '2026-09-01T10:45:00.000Z',
    highestSeverity: 'medium',
    findingsCount: 3,
    mediumCount: 2,
    lowCount: 1,
    assetsDiscovered: 4,
  }),
  buildCompleted({
    id: 'a-009',
    reportId: 'RS-2026-0017',
    targetUrl: 'https://vpn.example.com',
    profile: 'deep',
    startedAt: '2026-08-25T14:00:00.000Z',
    finishedAt: '2026-08-25T16:15:00.000Z',
    highestSeverity: 'high',
    findingsCount: 5,
    highCount: 1,
    mediumCount: 3,
    lowCount: 1,
    assetsDiscovered: 6,
  }),
  buildCompleted({
    id: 'a-010',
    reportId: 'RS-2026-0016',
    targetUrl: 'https://reports.example.com',
    startedAt: '2026-08-18T11:00:00.000Z',
    finishedAt: '2026-08-18T12:30:00.000Z',
    highestSeverity: 'low',
    findingsCount: 1,
    lowCount: 1,
    assetsDiscovered: 2,
  }),
  // Fill remaining 14 with lighter entries to reach 24 total
  ...Array.from({ length: 14 }, (_, i) => {
    const n = i + 11;
    const month = Math.floor(i / 2) + 1;
    return buildCompleted({
      id: `a-${String(n).padStart(3, '0')}`,
      reportId: `RS-2026-${String(15 - i).padStart(4, '0')}`,
      targetUrl: `https://service${n}.example.com`,
      profile: ['surface', 'standard', 'deep'][i % 3] as 'surface' | 'standard' | 'deep',
      startedAt: `2026-0${month < 10 ? month : month}-10T09:00:00.000Z`,
      finishedAt: `2026-0${month < 10 ? month : month}-10T10:30:00.000Z`,
      highestSeverity: (['medium', 'low', null, 'high'] as const)[i % 4],
      findingsCount: i % 5,
      highCount: i % 4 === 3 ? 1 : 0,
      mediumCount: i % 4 === 0 ? 1 : 0,
      lowCount: i % 5 > 2 ? 1 : 0,
      assetsDiscovered: 1 + (i % 6),
    });
  }),
];

// ─────────────────────────────────────────────────────────────
// Assets — 18 total
// ─────────────────────────────────────────────────────────────

export const MOCK_ASSETS: Asset[] = [
  {
    id: 'as-001',
    hostname: 'demo.example.com',
    ip: '93.184.216.34',
    type: 'domain',
    service: 'nginx',
    version: '1.18.0',
    findingsCount: 6,
    lastAssessedAt: '2026-10-10T10:22:00.000Z',
    status: 'active',
    scope: 'in_scope',
    ports: [80, 443],
    technologies: ['nginx/1.18.0', 'jQuery 1.12.4', 'React 17'],
    riskScore: 72,
    asn: 'AS63949 Akamai Connected Cloud',
    reverseDns: 'li1045-156.members.linode.com',
    firstDiscoveredAt: '2026-05-12T08:00:00.000Z',
    scopeToken: 'SCP-88219-AUTH (SOW Verified)',
  },
  {
    id: 'as-002',
    hostname: 'api.demo.example.com',
    ip: '93.184.216.35',
    type: 'subdomain',
    service: 'Node.js',
    version: '18.19.0',
    findingsCount: 3,
    lastAssessedAt: '2026-10-05T15:45:00.000Z',
    status: 'active',
    scope: 'in_scope',
    ports: [443, 8080],
    technologies: ['Node.js 18', 'Express 4.18'],
    riskScore: 45,
    asn: 'AS16509 AWS us-east-1',
    reverseDns: 'ec2-45-33-32-158.compute-1.amazonaws.com',
    firstDiscoveredAt: '2026-05-14T09:30:00.000Z',
    scopeToken: 'SCP-88219-AUTH',
  },
  {
    id: 'as-003',
    hostname: 'staging.demo.example.com',
    ip: '93.184.216.36',
    type: 'subdomain',
    service: 'nginx',
    version: '1.20.0',
    findingsCount: 2,
    lastAssessedAt: '2026-10-20T11:41:00.000Z',
    status: 'active',
    scope: 'in_scope',
    ports: [443],
    technologies: ['nginx/1.20.0'],
    riskScore: 30,
    asn: 'AS63949 Akamai Connected Cloud',
    reverseDns: 'li1045-156.members.linode.com',
    firstDiscoveredAt: '2026-05-12T08:00:00.000Z',
    scopeToken: 'SCP-88219-AUTH (SOW Verified)',
  },
  {
    id: 'as-004',
    hostname: 'shop.example.com',
    ip: '93.184.216.37',
    type: 'domain',
    service: 'WooCommerce',
    version: '7.0.1',
    findingsCount: 8,
    lastAssessedAt: '2026-09-28T11:30:00.000Z',
    status: 'active',
    scope: 'in_scope',
    ports: [80, 443, 3306],
    technologies: ['WooCommerce 7.0', 'PHP 7.4', 'MySQL 5.7'],
    riskScore: 85,
  },
  {
    id: 'as-005',
    hostname: 'auth.example.com',
    ip: '93.184.216.38',
    type: 'subdomain',
    service: 'Keycloak',
    version: '22.0.1',
    findingsCount: 4,
    lastAssessedAt: '2026-09-15T11:20:00.000Z',
    status: 'active',
    scope: 'in_scope',
    ports: [443, 8443],
    technologies: ['Keycloak 22', 'Java 17'],
    riskScore: 60,
  },
  {
    id: 'as-006',
    hostname: '93.184.216.34',
    ip: '93.184.216.34',
    type: 'ip',
    findingsCount: 1,
    lastAssessedAt: '2026-10-10T10:22:00.000Z',
    status: 'active',
    scope: 'in_scope',
    ports: [22, 80, 443],
    riskScore: 40,
  },
  {
    id: 'as-007',
    hostname: 'cdn.example.com',
    ip: '104.16.132.229',
    type: 'subdomain',
    service: 'Cloudflare',
    findingsCount: 2,
    lastAssessedAt: '2026-09-10T09:38:00.000Z',
    status: 'active',
    scope: 'in_scope',
    ports: [80, 443],
    technologies: ['Cloudflare'],
    riskScore: 20,
  },
  {
    id: 'as-008',
    hostname: 'mail.example.com',
    ip: '93.184.216.40',
    type: 'subdomain',
    service: 'Postfix',
    version: '3.7.2',
    findingsCount: 3,
    lastAssessedAt: '2026-09-01T10:45:00.000Z',
    status: 'active',
    scope: 'in_scope',
    ports: [25, 465, 587, 993],
    technologies: ['Postfix 3.7', 'Dovecot'],
    riskScore: 50,
  },
  {
    id: 'as-009',
    hostname: 'vpn.example.com',
    ip: '93.184.216.41',
    type: 'subdomain',
    service: 'OpenVPN',
    version: '2.6.0',
    findingsCount: 5,
    lastAssessedAt: '2026-08-25T16:15:00.000Z',
    status: 'active',
    scope: 'in_scope',
    ports: [1194, 443],
    technologies: ['OpenVPN 2.6'],
    riskScore: 65,
  },
  {
    id: 'as-010',
    hostname: 'reports.example.com',
    ip: '93.184.216.42',
    type: 'subdomain',
    service: 'Apache',
    version: '2.4.54',
    findingsCount: 1,
    lastAssessedAt: '2026-08-18T12:30:00.000Z',
    status: 'active',
    scope: 'in_scope',
    ports: [443],
    technologies: ['Apache 2.4'],
    riskScore: 15,
  },
  {
    id: 'as-011',
    hostname: 'ws.demo.example.com',
    ip: '93.184.216.43',
    type: 'subdomain',
    service: 'Node.js',
    version: '20.5.0',
    findingsCount: 0,
    lastAssessedAt: '2026-10-10T10:22:00.000Z',
    status: 'active',
    scope: 'in_scope',
    ports: [443, 8080],
    technologies: ['Node.js 20', 'Socket.IO 4'],
    riskScore: 10,
  },
  {
    id: 'as-012',
    hostname: 'metrics.demo.example.com',
    ip: '93.184.216.44',
    type: 'subdomain',
    service: 'Prometheus',
    version: '2.45.0',
    findingsCount: 2,
    lastAssessedAt: '2026-10-10T10:22:00.000Z',
    status: 'active',
    scope: 'requires_authorization',
    ports: [9090],
    technologies: ['Prometheus 2.45', 'Grafana 10'],
    riskScore: 55,
  },
  {
    id: 'as-013',
    hostname: '/api/v1/users',
    type: 'api_endpoint',
    findingsCount: 1,
    lastAssessedAt: '2026-10-05T15:45:00.000Z',
    status: 'active',
    scope: 'in_scope',
    riskScore: 30,
  },
  {
    id: 'as-014',
    hostname: '/api/v1/payments',
    type: 'api_endpoint',
    findingsCount: 3,
    lastAssessedAt: '2026-09-28T11:30:00.000Z',
    status: 'active',
    scope: 'in_scope',
    riskScore: 80,
  },
  {
    id: 'as-015',
    hostname: 'backup.example.com',
    ip: '93.184.216.50',
    type: 'subdomain',
    service: 'rsync',
    findingsCount: 0,
    status: 'inactive',
    scope: 'requires_authorization',
    ports: [873, 22],
    riskScore: 5,
  },
  {
    id: 'as-016',
    hostname: 'legacy.example.com',
    ip: '93.184.216.51',
    type: 'subdomain',
    service: 'Apache Tomcat',
    version: '8.5.84',
    findingsCount: 4,
    lastAssessedAt: '2026-07-01T09:00:00.000Z',
    status: 'active',
    scope: 'in_scope',
    ports: [8080, 8443],
    technologies: ['Tomcat 8.5', 'Java 8'],
    riskScore: 90,
  },
  {
    id: 'as-017',
    hostname: 'search.example.com',
    ip: '93.184.216.52',
    type: 'subdomain',
    service: 'Elasticsearch',
    version: '8.9.0',
    findingsCount: 2,
    lastAssessedAt: '2026-06-15T14:00:00.000Z',
    status: 'active',
    scope: 'requires_authorization',
    ports: [9200, 9300],
    technologies: ['Elasticsearch 8.9'],
    riskScore: 70,
  },
  {
    id: 'as-018',
    hostname: 'admin.example.com',
    ip: '93.184.216.53',
    type: 'domain',
    service: 'nginx',
    version: '1.22.1',
    findingsCount: 0,
    status: 'unknown',
    scope: 'requires_authorization',
    ports: [443],
    riskScore: 0,
  },
];

// ─────────────────────────────────────────────────────────────
// Findings — 12 total (1 critical, 2 high, 5 medium, 4 low)
// ─────────────────────────────────────────────────────────────

export const MOCK_FINDINGS: Finding[] = [
  // ── CRITICAL ────────────────────────────────────────────
  {
    id: 'f-001',
    assessmentId: 'a-001',
    assetId: 'as-001',
    title: 'Expired TLS Certificate — demo.example.com',
    severity: 'critical',
    status: 'open',
    verification: 'confirmed',
    endpoint: 'demo.example.com:443',
    evidence: `Certificate Subject: CN=demo.example.com
Issued By: Let's Encrypt Authority X3
Valid From: 2026-06-01 00:00:00 UTC
Expired On: 2026-09-01 00:00:00 UTC (40 days ago)
Current Date: 2026-10-10 08:32:00 UTC

$ openssl s_client -connect demo.example.com:443
depth=0 CN = demo.example.com
verify error:num=10:certificate has expired
notAfter=Sep  1 00:00:00 2026 GMT`,
    impact:
      'All browser clients receive an untrusted-certificate warning. ' +
      'Encrypted traffic is susceptible to man-in-the-middle interception ' +
      'by any party who can present a self-signed certificate for this domain.',
    detectionMethod: 'TLS handshake analysis via OpenSSL + libwebp probe',
    cve: 'CVE-2021-3449',
    cvss: 7.5,
    remediation: [
      "Renew the TLS certificate immediately via your CA or Let's Encrypt (acme.sh / Certbot).",
      'Enable auto-renewal: add a cron job or use cert-manager in Kubernetes.',
      'Monitor expiry proactively via a tool such as Cert Expiry Monitor or UptimeRobot.',
    ],
    detectedAt: '2026-10-10T08:32:00.000Z',
    updatedAt: '2026-10-10T08:32:00.000Z',
    references: [
      'https://cve.mitre.org/cgi-bin/cvename.cgi?name=CVE-2021-3449',
      'https://letsencrypt.org/docs/expiration-emails/',
    ],
    tags: ['tls', 'certificate', 'encryption'],
  },

  // ── HIGH ────────────────────────────────────────────────
  {
    id: 'f-002',
    assessmentId: 'a-001',
    assetId: 'as-001',
    title: 'Missing Content Security Policy (CSP) Header',
    severity: 'high',
    status: 'open',
    verification: 'confirmed',
    endpoint: 'demo.example.com — all pages',
    evidence: `HTTP/1.1 200 OK
Server: nginx/1.18.0
Date: Fri, 10 Oct 2026 08:45:00 GMT
Content-Type: text/html; charset=UTF-8

[No Content-Security-Policy header present in 47/47 sampled responses]`,
    impact:
      'Absence of CSP leaves the application fully exposed to reflected and stored XSS attacks. ' +
      'An attacker who can inject a single <script> tag gains arbitrary JS execution in every user session.',
    detectionMethod: 'HTTP header enumeration across all discovered routes',
    cvss: 6.1,
    remediation: [
      "Implement a strict CSP: default-src 'self'; script-src 'self' 'nonce-{random}'; object-src 'none'; base-uri 'self'.",
      "Use report-uri or report-to to receive CSP violation reports before enforcing.",
      'Test using https://csp-evaluator.withgoogle.com before deploying.',
    ],
    detectedAt: '2026-10-10T08:45:00.000Z',
    updatedAt: '2026-10-10T08:45:00.000Z',
    tags: ['headers', 'xss', 'csp'],
  },
  {
    id: 'f-003',
    assessmentId: 'a-001',
    assetId: 'as-001',
    title: 'Open Redirect — /redirect?url= Parameter Not Validated',
    severity: 'high',
    status: 'in_review',
    verification: 'confirmed',
    endpoint: 'https://demo.example.com/redirect?url=',
    evidence: `GET /redirect?url=https://evil.com HTTP/1.1
Host: demo.example.com

HTTP/1.1 302 Found
Location: https://evil.com

[Probe confirmed: arbitrary external redirect with no allowlist check]`,
    impact:
      'Phishing: attackers craft URLs that appear to originate from demo.example.com but redirect to ' +
      'malicious sites. OAuth tokens or session identifiers passed in the redirect chain can be stolen.',
    detectionMethod: 'Automated open-redirect probe with 150 crafted payloads',
    cvss: 6.4,
    remediation: [
      'Whitelist permitted redirect destinations server-side. Reject all requests not matching the allowlist.',
      'Never trust client-supplied redirect targets; validate against a signed token or server-stored state.',
      'Alert when the redirect target domain differs from the application origin.',
    ],
    detectedAt: '2026-10-10T09:10:00.000Z',
    updatedAt: '2026-10-12T14:00:00.000Z',
    tags: ['redirect', 'phishing', 'session'],
  },

  // ── MEDIUM ──────────────────────────────────────────────
  {
    id: 'f-004',
    assessmentId: 'a-001',
    assetId: 'as-001',
    title: 'Outdated jQuery Library (1.12.4) — XSS Risk',
    severity: 'medium',
    status: 'open',
    verification: 'confirmed',
    endpoint: 'https://demo.example.com/static/js/jquery.min.js',
    evidence: `/* jQuery v1.12.4 */
// Detected via script-src enumeration: 1.12.4 contains:
// CVE-2020-11022: XSS in jQuery.html() htmlPrefilter (CVSS 6.1)
// CVE-2020-11023: XSS via jQuery.parseHTML with location-origin (CVSS 6.1)`,
    impact:
      'Known XSS vulnerabilities in 1.12.4 can be triggered when untrusted HTML is passed to certain jQuery methods. ' +
      'If any page renders user-supplied HTML through jQuery, attackers can execute arbitrary JavaScript.',
    detectionMethod: 'JavaScript library fingerprinting via content hash and version string matching',
    cve: 'CVE-2020-11022',
    cvss: 5.4,
    remediation: [
      'Upgrade to jQuery 3.7.1+, which resolves all known XSS vulnerabilities.',
      'Alternatively, remove jQuery and use native DOM APIs (document.querySelector, fetch, etc.).',
      'Add a software composition analysis (SCA) tool (e.g., npm audit, Dependabot) to your CI pipeline.',
    ],
    detectedAt: '2026-10-10T09:20:00.000Z',
    updatedAt: '2026-10-10T09:20:00.000Z',
    references: ['https://cve.mitre.org/cgi-bin/cvename.cgi?name=CVE-2020-11022'],
    tags: ['dependency', 'javascript', 'xss'],
  },
  {
    id: 'f-005',
    assessmentId: 'a-001',
    assetId: 'as-001',
    title: 'HTTP Strict Transport Security (HSTS) Not Configured',
    severity: 'medium',
    status: 'open',
    verification: 'confirmed',
    endpoint: 'demo.example.com — all HTTPS responses',
    evidence: `HTTP/1.1 200 OK
[Strict-Transport-Security header: NOT PRESENT in 47/47 sampled responses]

Expected: Strict-Transport-Security: max-age=31536000; includeSubDomains; preload`,
    impact:
      'Without HSTS, browsers will not refuse to make HTTP connections even if a valid HTTPS endpoint exists. ' +
      'Attackers on the same network can downgrade HTTPS connections to HTTP via SSL-stripping attacks.',
    detectionMethod: 'HTTP response header analysis',
    cvss: 4.3,
    remediation: [
      'Add: Strict-Transport-Security: max-age=31536000; includeSubDomains; preload',
      'Submit the domain to the HSTS preload list at https://hstspreload.org.',
      'Verify there are no HTTP-only subdomains before enabling includeSubDomains.',
    ],
    detectedAt: '2026-10-10T09:25:00.000Z',
    updatedAt: '2026-10-10T09:25:00.000Z',
    tags: ['headers', 'hsts', 'ssl'],
  },
  {
    id: 'f-006',
    assessmentId: 'a-002',
    assetId: 'as-002',
    title: 'Unauthenticated Access to /api/v1/debug Endpoint',
    severity: 'medium',
    status: 'open',
    verification: 'confirmed',
    endpoint: 'https://api.demo.example.com/api/v1/debug',
    evidence: `GET /api/v1/debug HTTP/1.1
Host: api.demo.example.com

HTTP/1.1 200 OK
Content-Type: application/json

{
  "nodeVersion": "18.19.0",
  "env": "production",
  "dbHost": "postgres-prod.internal.example.com",
  "dbPort": 5432,
  "jwtSecret": "*** REDACTED ***",
  "uptime": 1209600
}`,
    impact:
      'Internal infrastructure details (DB host, node version, uptime) are exposed without authentication. ' +
      'This aids reconnaissance and could reveal additional attack surface.',
    detectionMethod: 'Endpoint enumeration with 5,000 common API path probes',
    cvss: 5.3,
    remediation: [
      'Immediately disable or password-protect the /debug endpoint in production.',
      'Audit all routes that expose environment or configuration data.',
      'Implement a middleware layer that denies debug/internal routes in the NODE_ENV=production check.',
    ],
    detectedAt: '2026-10-05T14:30:00.000Z',
    updatedAt: '2026-10-05T14:30:00.000Z',
    tags: ['information-disclosure', 'api', 'authentication'],
  },
  {
    id: 'f-007',
    assessmentId: 'a-004',
    assetId: 'as-014',
    title: 'Insecure Direct Object Reference — /api/v1/payments/{id}',
    severity: 'medium',
    status: 'open',
    verification: 'potential_match',
    endpoint: 'https://shop.example.com/api/v1/payments/{id}',
    evidence: `GET /api/v1/payments/PAY-00123 HTTP/1.1  (own payment)
→ 200 OK

GET /api/v1/payments/PAY-00124 HTTP/1.1  (another user's payment)
→ 200 OK (UNEXPECTED — should return 403 or 404)

Sequential IDs PAY-00001 through PAY-00999 all returned 200.`,
    impact:
      "An authenticated attacker can enumerate other users' payment records by iterating numeric IDs, " +
      'exposing card last-4, amount, merchant, and status.',
    detectionMethod: 'Authenticated IDOR probe via sequential ID enumeration',
    cvss: 5.7,
    remediation: [
      'Replace sequential numeric IDs with non-guessable UUIDs (v4).',
      'Add server-side ownership check on every GET /payments/{id} to verify the requester owns the resource.',
      'Log and alert on bulk sequential payment ID access patterns.',
    ],
    detectedAt: '2026-09-28T10:05:00.000Z',
    updatedAt: '2026-10-01T09:00:00.000Z',
    tags: ['idor', 'authorization', 'api'],
  },
  {
    id: 'f-008',
    assessmentId: 'a-004',
    assetId: 'as-004',
    title: 'SQL Injection — WooCommerce Product Search Parameter',
    severity: 'medium',
    status: 'remediated',
    verification: 'confirmed',
    endpoint: "https://shop.example.com/products?search=' OR 1=1--",
    evidence: `GET /products?search=' OR 1=1-- HTTP/1.1
HTTP/1.1 500 Internal Server Error
X-WordPress-Error: You have an error in your SQL syntax near '1=1--' at line 1

[Error-based SQLi confirmed; UNION-based extraction not tested due to scope limits]`,
    impact:
      'Error-based SQL injection indicates insufficient input sanitization in the product search handler. ' +
      'Full exploitation could allow database extraction, credential theft, and data manipulation.',
    detectionMethod: "Error-based SQLi probe with 240 payloads (quote, boolean, time-delay)",
    cvss: 5.9,
    remediation: [
      'Use parameterized queries / prepared statements for all database interactions.',
      'Update WooCommerce and all plugins to latest patched versions.',
      'Deploy a WAF rule to block SQLi patterns at the edge.',
    ],
    detectedAt: '2026-09-28T10:45:00.000Z',
    updatedAt: '2026-10-15T11:00:00.000Z',
    tags: ['sqli', 'injection', 'database', 'woocommerce'],
  },

  // ── LOW ─────────────────────────────────────────────────
  {
    id: 'f-009',
    assessmentId: 'a-001',
    assetId: 'as-001',
    title: 'Server Version Disclosure via Server Header',
    severity: 'low',
    status: 'open',
    verification: 'confirmed',
    endpoint: 'demo.example.com — all HTTP responses',
    evidence: `HTTP/1.1 200 OK
Server: nginx/1.18.0 (Ubuntu)
[Version string exposed in all 47 sampled responses]`,
    impact:
      'Exposes exact nginx and OS version to attackers, enabling targeted exploit searches for known CVEs in nginx 1.18.0.',
    detectionMethod: 'HTTP response header enumeration',
    cvss: 2.6,
    remediation: [
      'In nginx.conf, add: server_tokens off;',
      'For OS-level banner: configure nginx --with-http_ssl_module and strip OS from more_clear_headers.',
    ],
    detectedAt: '2026-10-10T09:30:00.000Z',
    updatedAt: '2026-10-10T09:30:00.000Z',
    tags: ['information-disclosure', 'nginx', 'headers'],
  },
  {
    id: 'f-010',
    assessmentId: 'a-001',
    assetId: 'as-001',
    title: 'Clickjacking — X-Frame-Options Missing',
    severity: 'low',
    status: 'open',
    verification: 'confirmed',
    endpoint: 'demo.example.com — /login, /account',
    evidence: `HTTP/1.1 200 OK
[X-Frame-Options: NOT PRESENT]
[Content-Security-Policy frame-ancestors: NOT PRESENT]

Test: <iframe src="https://demo.example.com/login"></iframe> renders successfully in Chrome 129.`,
    impact:
      'The login and account pages can be embedded in a malicious iframe, enabling clickjacking attacks ' +
      "that trick users into unknowingly authorizing actions on their account.",
    detectionMethod: 'HTTP header presence check + iframe embed test',
    cvss: 3.7,
    remediation: [
      'Add: X-Frame-Options: DENY to all sensitive page responses.',
      "Or: Content-Security-Policy: frame-ancestors 'none' (preferred, supersedes X-Frame-Options).",
    ],
    detectedAt: '2026-10-10T09:35:00.000Z',
    updatedAt: '2026-10-10T09:35:00.000Z',
    tags: ['headers', 'clickjacking', 'ui-redressing'],
  },
  {
    id: 'f-011',
    assessmentId: 'a-002',
    assetId: 'as-002',
    title: 'Cookies Missing Secure & HttpOnly Flags',
    severity: 'low',
    status: 'remediated',
    verification: 'confirmed',
    endpoint: 'api.demo.example.com — session_id, csrf_token',
    evidence: `Set-Cookie: session_id=abc123; Path=/; SameSite=Lax
[Secure flag: MISSING]
[HttpOnly flag: MISSING]

Set-Cookie: csrf_token=xyz789; Path=/; Secure; HttpOnly; SameSite=Strict
[OK — csrf_token is correctly configured]`,
    impact:
      'Session cookie can be transmitted over plain HTTP and accessed by JavaScript. ' +
      'Combined with XSS or a network MITM, this enables session hijacking.',
    detectionMethod: 'Cookie attribute analysis via Set-Cookie header enumeration',
    cvss: 4.0,
    remediation: [
      'Add Secure; HttpOnly; SameSite=Strict flags to all session cookies.',
      'Audit all Set-Cookie headers with a security linter in the CI pipeline.',
    ],
    detectedAt: '2026-10-05T14:20:00.000Z',
    updatedAt: '2026-10-15T10:00:00.000Z',
    tags: ['cookies', 'session', 'headers'],
  },
  {
    id: 'f-012',
    assessmentId: 'a-004',
    assetId: 'as-004',
    title: 'Outdated PHP Version (7.4) — End of Life',
    severity: 'low',
    status: 'open',
    verification: 'confirmed',
    endpoint: 'shop.example.com — all PHP responses',
    evidence: `X-Powered-By: PHP/7.4.33
PHP 7.4 reached End of Life on 2022-11-28.
No security patches have been released since that date.`,
    impact:
      'Running EOL PHP exposes the application to any vulnerabilities discovered in PHP 7.4 after Nov 2022 with no vendor patches available.',
    detectionMethod: 'HTTP response header X-Powered-By fingerprinting',
    cvss: 3.1,
    remediation: [
      'Upgrade to PHP 8.2+ (current security-supported release).',
      'Test WooCommerce plugin compatibility with PHP 8.2 before upgrading.',
      "Remove X-Powered-By header regardless: expose_php = Off in php.ini.",
    ],
    detectedAt: '2026-09-28T09:45:00.000Z',
    updatedAt: '2026-09-28T09:45:00.000Z',
    tags: ['dependency', 'php', 'eol', 'information-disclosure'],
  },
];

// ─────────────────────────────────────────────────────────────
// Reports
// ─────────────────────────────────────────────────────────────

export const MOCK_REPORTS: Report[] = [
  {
    id: 'r-001',
    assessmentId: 'a-001',
    reportId: 'RS-2026-0024',
    generatedAt: '2026-10-10T10:22:00.000Z',
    generatedBy: 'Jason Rivera',
    summary:
      'Full perimeter assessment of demo.example.com revealed 12 findings across 18 assets. ' +
      'One critical finding (expired TLS certificate) requires immediate remediation. ' +
      'Three high-risk items related to missing security headers and an open redirect were identified.',
    findingsCount: 12,
    criticalCount: 1,
    highCount: 2,
    mediumCount: 5,
    lowCount: 4,
    informationalCount: 0,
    targetUrl: 'https://demo.example.com',
    profile: 'deep',
    formats: ['pdf', 'csv'],
    downloadUrl: '/reports/RS-2026-0024/download',
  },
  {
    id: 'r-002',
    assessmentId: 'a-002',
    reportId: 'RS-2026-0023',
    generatedAt: '2026-10-05T15:45:00.000Z',
    generatedBy: 'Jason Rivera',
    findingsCount: 6,
    criticalCount: 0,
    highCount: 1,
    mediumCount: 3,
    lowCount: 2,
    informationalCount: 0,
    targetUrl: 'https://api.example.com',
    profile: 'api_only',
    formats: ['pdf', 'csv'],
  },
];

// ─────────────────────────────────────────────────────────────
// Notifications
// ─────────────────────────────────────────────────────────────

export const MOCK_NOTIFICATIONS: Notification[] = [
  {
    id: 'n-001',
    type: 'assessment_complete',
    title: 'Assessment RS-2026-0024 Complete',
    message: 'Full perimeter scan of demo.example.com finished. 12 findings detected (1 critical).',
    isRead: false,
    createdAt: '2026-10-10T10:22:00.000Z',
    resourceId: 'a-001',
    resourceType: 'assessment',
  },
  {
    id: 'n-002',
    type: 'finding_added',
    title: 'Critical Finding: Expired TLS Certificate',
    message: 'A critical severity finding was detected on demo.example.com:443. Immediate action required.',
    isRead: false,
    createdAt: '2026-10-10T08:32:00.000Z',
    resourceId: 'f-001',
    resourceType: 'finding',
  },
  {
    id: 'n-003',
    type: 'finding_updated',
    title: 'Finding Moved to In Review',
    message: "Open Redirect on demo.example.com/redirect has been moved to 'in review' status.",
    isRead: true,
    createdAt: '2026-10-12T14:00:00.000Z',
    resourceId: 'f-003',
    resourceType: 'finding',
  },
  {
    id: 'n-004',
    type: 'assessment_failed',
    title: 'Assessment RS-2026-0021 Failed',
    message: 'Scan of admin.example.com failed: target unreachable after 30s timeout.',
    isRead: true,
    createdAt: '2026-09-20T16:12:00.000Z',
    resourceId: 'a-005',
    resourceType: 'assessment',
  },
  {
    id: 'n-005',
    type: 'report_ready',
    title: 'Report RS-2026-0023 Ready for Download',
    message: 'PDF and CSV exports for api.example.com assessment are available.',
    isRead: true,
    createdAt: '2026-10-05T15:50:00.000Z',
    resourceId: 'r-002',
    resourceType: 'report',
  },
  {
    id: 'n-006',
    type: 'system',
    title: 'ReconShield v2.4 Deployed',
    message: 'New detection rules for CVE-2023-4863 (libwebp) are now active across all scan profiles.',
    isRead: true,
    createdAt: '2026-10-01T09:00:00.000Z',
  },
];

// ─────────────────────────────────────────────────────────────
// Settings
// ─────────────────────────────────────────────────────────────

export const MOCK_SETTINGS: Settings = {
  userId: 'u-001',
  notificationsEmail: true,
  notificationsBrowser: true,
  alertOnCritical: true,
  alertOnHigh: true,
  defaultScanProfile: 'standard',
  reportFormat: 'pdf',
  timezone: 'UTC',
  organizationName: 'Acme Security Corp',
  apiKey: 'rs_key_••••••••••••••••••••••••••••••••',
};

// ─────────────────────────────────────────────────────────────
// Dashboard Stats
// ─────────────────────────────────────────────────────────────

export const MOCK_DASHBOARD_STATS: DashboardStats = {
  totalAssessments: 24,
  assetsDiscovered: 18,
  findingsCount: 12,
  highRiskFindings: 3,
  securityPostureScore: 76,
  postureLabel: 'Resilient',
  postureRank: 'Good Posture (Top 25%)',
  newAssessmentsThisMonth: 4,
  newAssetsThisMonth: 2,
  activeScans: 1,
  distribution: {
    critical: 1,
    high: 2,
    medium: 5,
    low: 4,
    informational: 0,
  },
  recentActivity: [
    {
      id: 'act-001',
      type: 'assessment_complete',
      message: 'Assessment RS-2026-0024 completed — 12 findings on demo.example.com',
      timestamp: '2026-10-10T10:22:00.000Z',
    },
    {
      id: 'act-002',
      type: 'finding_updated',
      message: "Open Redirect on /redirect moved to 'in_review'",
      timestamp: '2026-10-12T14:00:00.000Z',
    },
    {
      id: 'act-003',
      type: 'assessment_started',
      message: 'New scan started — staging.example.com (RS-2026-0025)',
      timestamp: '2026-10-20T11:30:00.000Z',
    },
  ],
};
