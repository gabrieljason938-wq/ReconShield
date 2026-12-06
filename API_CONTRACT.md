# ReconShield REST API Specification & Contract
This document provides the definitive REST API contract for **ReconShield**, an ethical hacking and attack surface management platform. It defines all endpoints, authentication mechanisms, envelope conventions, query parameters, paylaoad schemas, and error responses necessary to implement a conforming backend service.

---

## 1. Global Conventions

### 1.1 Base URL & Environment Configuration
- Default Base URL: `/api/v1`
- Frontend environment variable: `VITE_API_BASE_URL` (e.g. `https://api.reconshield.io/api/v1`)
- Mock toggle: `VITE_USE_MOCK=true` (when set, or when `VITE_API_BASE_URL` is unset, the client routes all requests through the built-in mock engine).

### 1.2 Authentication
- Protocol: HTTP Bearer Authentication (JWT).
- All protected endpoints require an `Authorization` header:
  ```http
  Authorization: Bearer <jwt-token>
  ```
- Public endpoints: `POST /auth/login` only.

### 1.3 Request Headers
```http
Content-Type: application/json
Accept: application/json
```
For binary export endpoints (`/reports/:assessmentId/export`), `Accept` should be specified as `text/csv` or `application/pdf`.

### 1.4 Server-Side Authorization, Scope Re-Validation & Zero-Trust Client Architecture
**The ReconShield UI strictly adheres to a zero-trust model regarding client-side authorization:**
1. **Never Trust the Client**: The browser frontend is considered an untrusted presentation layer. Form validation, scope indicator pills, and client-side checkboxes are purely ergonomic conveniences for the user.
2. **Mandatory Server-Side Scope Verification**: When `POST /assessments` is called, the backend MUST parse the requested `targetUrl`, extract the domain/hostname, and cross-reference it against the tenant's cryptographically verified and authorized scope database. If the target is unverified or outside the authorized domain list, the backend MUST reject the request with `403 Forbidden` (`code: FORBIDDEN` or `code: OUT_OF_SCOPE`).
3. **Explicit Authorization Consent Attestation**: The request payload includes `authorized: boolean`. The backend MUST verify that `authorized === true` before queuing any probes. If false or omitted, the backend returns `422 Unprocessable Entity` or `403 Forbidden`.
4. **Role-Based Access Control (RBAC)**: All mutations (initiating scans, updating finding remediation statuses, exporting raw cryptographic evidence, altering tenant settings) require an authenticated session token bearing `ASSESSOR` or `ADMIN` roles. Read-only viewers or unauthenticated actors will receive `403 Forbidden`.
5. **Session Invalidation**: If the session token expires or is revoked server-side, the backend returns `401 Unauthorized`. The frontend intercepts this to dispatch `auth:unauthorized` and redirect to `/login`.

---

## 2. Response Envelopes & Error Model

### 2.1 Standard Single-Resource Envelope (`ApiEnvelope<T>`)
Every successful single-resource response returns a top-level JSON envelope:

```json
{
  "data": { ... },
  "isMock": false,
  "requestId": "req_01HPX789ABCD"
}
```

### 2.2 Paginated List Envelope (`PaginatedEnvelope<T>`)
All collections return a paginated envelope:

```json
{
  "data": [ ... ],
  "total": 124,
  "page": 1,
  "pageSize": 20,
  "hasNextPage": true,
  "hasPrevPage": false,
  "isMock": false,
  "requestId": "req_01HPX789ABCD"
}
```

### 2.3 Standard Error Model (`ApiError`)
When an error occurs (HTTP 4xx or 5xx), the backend MUST return the following JSON structure:

```json
{
  "message": "Validation failed for one or more fields",
  "code": "VALIDATION_ERROR",
  "statusCode": 422,
  "fieldErrors": [
    {
      "field": "targetUrl",
      "message": "Must be a valid URL (e.g. https://example.com)"
    }
  ],
  "requestId": "req_01HPX789ABCD"
}
```

#### Standard Error Codes:
| Error Code | HTTP Status | Description |
| :--- | :--- | :--- |
| `UNAUTHORIZED` | 401 | Missing or invalid authentication token |
| `FORBIDDEN` | 403 | Insufficient permissions for requested resource |
| `NOT_FOUND` | 404 | Target entity does not exist |
| `CONFLICT` | 409 | Resource state conflict (e.g. assessment already running) |
| `VALIDATION_ERROR` | 422 | Request body or query parameters failed validation |
| `RATE_LIMITED` | 429 | Request threshold exceeded |
| `INTERNAL_SERVER_ERROR`| 500 | Unexpected server-side failure |
| `NETWORK_ERROR` | 0 | Client-side transport/connectivity failure |
| `UNKNOWN` | Variable | Fallback error classification |

---

## 3. Data Dictionary & Enums

### 3.1 Enumerations
```typescript
type Severity = 'critical' | 'high' | 'medium' | 'low' | 'informational' | 'passed';
type AssessmentStatus = 'queued' | 'running' | 'completed' | 'failed' | 'cancelled';
type StepState = 'pending' | 'in_progress' | 'completed' | 'failed' | 'skipped';
type FindingStatus = 'open' | 'in_review' | 'remediated' | 'accepted' | 'false_positive';
type Verification = 'confirmed' | 'potential_match' | 'unverified';
type AssetType = 'domain' | 'subdomain' | 'ip' | 'api_endpoint' | 'url' | 'cloud_resource';
type AssetScope = 'in_scope' | 'requires_authorization';
type AssetStatus = 'active' | 'inactive' | 'unknown';
type ScanProfile = 'surface' | 'standard' | 'deep' | 'api_only';
type UserRole = 'admin' | 'security_assessor' | 'viewer' | 'report_consumer';
type NotificationType = 'assessment_complete' | 'assessment_failed' | 'finding_added' | 'finding_updated' | 'report_ready' | 'system';
type ReportFormat = 'pdf' | 'csv' | 'json';
```

### 3.2 Core Entity Schemas

#### User
```typescript
interface User {
  id: string;
  name: string;
  email: string;
  role: UserRole;
  avatarInitials: string; // max 2 chars, e.g. "JR"
  organizationName?: string;
  createdAt?: string; // ISO 8601
  lastLoginAt?: string; // ISO 8601
}
```

#### AssessmentStep
```typescript
interface AssessmentStep {
  key: string; // e.g. "enumeration", "port_scan", "vulnerability_probe", "threat_analysis", "report_generation"
  label: string;
  state: StepState;
  message?: string;
  startedAt?: string; // ISO 8601
  completedAt?: string; // ISO 8601
  durationSeconds?: number;
}
```

#### Assessment
```typescript
interface Assessment {
  id: string; // e.g. "a-001"
  reportId: string; // e.g. "RS-2026-0024"
  targetUrl: string;
  profile: ScanProfile;
  status: AssessmentStatus;
  startedAt?: string; // ISO 8601
  finishedAt?: string; // ISO 8601
  progress: number; // 0 - 100
  steps: AssessmentStep[];
  highestSeverity: Severity | null;
  findingsCount: number;
  criticalCount: number;
  highCount: number;
  mediumCount: number;
  lowCount: number;
  informationalCount: number;
  assetsDiscovered: number;
  initiatedBy: string;
  notes?: string;
  errorMessage?: string;
}
```

#### Finding
```typescript
interface Finding {
  id: string; // e.g. "f-001"
  assessmentId: string;
  assetId?: string;
  title: string;
  severity: Severity;
  status: FindingStatus;
  verification: Verification;
  endpoint?: string;
  evidence?: string;
  impact?: string;
  detectionMethod?: string;
  cve?: string; // e.g. "CVE-2024-21413"
  cvss?: number; // 0.0 - 10.0
  remediation: string[];
  notes?: string;
  detectedAt: string; // ISO 8601
  updatedAt: string; // ISO 8601
  references?: string[];
  tags?: string[];
}
```

#### Asset
```typescript
interface Asset {
  id: string; // e.g. "ast-001"
  hostname: string;
  ip?: string;
  type: AssetType;
  service?: string;
  version?: string;
  findingsCount: number;
  lastAssessedAt?: string; // ISO 8601
  status: AssetStatus;
  scope: AssetScope;
  ports?: number[];
  technologies?: string[];
  riskScore?: number; // 0 - 100
}
```

#### Report
```typescript
interface Report {
  id: string;
  assessmentId: string;
  reportId: string;
  generatedAt: string; // ISO 8601
  generatedBy: string;
  summary?: string;
  findingsCount: number;
  criticalCount: number;
  highCount: number;
  mediumCount: number;
  lowCount: number;
  informationalCount: number;
  targetUrl: string;
  profile: ScanProfile;
  formats: ReportFormat[];
  downloadUrl?: string;
}
```

#### Notification
```typescript
interface Notification {
  id: string;
  type: NotificationType;
  title: string;
  message: string;
  isRead: boolean;
  createdAt: string; // ISO 8601
  resourceId?: string;
  resourceType?: string;
}
```

#### Settings
```typescript
interface Settings {
  userId: string;
  notificationsEmail: boolean;
  notificationsBrowser: boolean;
  alertOnCritical: boolean;
  alertOnHigh: boolean;
  defaultScanProfile: ScanProfile;
  reportFormat: ReportFormat;
  timezone: string;
  organizationName?: string;
  apiKey?: string;
}
```

---

## 4. Endpoints Specification

### 4.1 Authentication

#### `POST /auth/login`
Authenticate with email and password.
- **Request Body**:
  ```json
  {
    "email": "user@example.com",
    "password": "<user-password>"
  }
  ```
- **Response**: `200 OK`
  ```json
  {
    "data": {
      "user": { ...User },
      "token": "<jwt-access-token>"
    },
    "isMock": false
  }
  ```

#### `POST /auth/logout`
Revoke the caller's session token.
- **Response**: `200 OK`

#### `GET /auth/me`
Return currently authenticated user profile.
- **Response**: `200 OK` -> `ApiEnvelope<User>`

---

### 4.2 Assessments

#### `GET /assessments`
List assessments with filtering, pagination, and sorting.
- **Query Parameters**:
  - `page` (optional integer, default: `1`)
  - `pageSize` (optional integer, default: `20`, max: `100`)
  - `status` (optional `AssessmentStatus`: `queued` | `running` | `completed` | `failed` | `cancelled`)
  - `sortBy` (optional: `startedAt` | `reportId` | `status` | `findingsCount`)
  - `sortDir` (optional: `asc` | `desc`, default: `desc`)
  - `search` (optional string: matches `targetUrl` or `reportId`)
- **Response**: `200 OK` -> `PaginatedEnvelope<Assessment>`

#### `GET /assessments/:id`
Retrieve assessment details including the full step progression array.
- **Response**: `200 OK` -> `ApiEnvelope<Assessment>`
- **Errors**: `404 Not Found` if the ID does not exist.

#### `POST /assessments`
Initiate a new ethical security assessment.
- **Request Body**:
  ```json
  {
    "targetUrl": "https://api.example.com",
    "profile": "standard",
    "notes": "Q4 API penetration test",
    "enableSSLCheck": true,
    "enablePortScan": true,
    "enableHeaderAnalysis": true
  }
  ```
- **Response**: `201 Created` -> `ApiEnvelope<Assessment>`
- **Errors**: `422 Unprocessable Entity` for invalid target URL or options.

#### `POST /assessments/:id/cancel`
Cancel an active or queued assessment.
- **Response**: `200 OK` -> `ApiEnvelope<Assessment>` (with `status: "cancelled"`)
- **Errors**: `409 Conflict` if the assessment is already completed or failed.

---

### 4.3 Findings

#### `GET /findings`
Query findings across all assessments or scoped to an assessment/asset.
- **Query Parameters**:
  - `page` (optional integer, default: `1`)
  - `pageSize` (optional integer, default: `20`, max: `100`)
  - `assessmentId` (optional string)
  - `assetId` (optional string)
  - `severity` (optional `Severity`)
  - `status` (optional `FindingStatus`)
  - `verification` (optional `Verification`)
  - `sortBy` (optional: `detectedAt` | `severity` | `status` | `title`)
  - `sortDir` (optional: `asc` | `desc`)
  - `search` (optional string: matches `title`, `endpoint`, or `cve`)
- **Response**: `200 OK` -> `PaginatedEnvelope<Finding>`

#### `GET /findings/:id`
Retrieve a single finding by ID.
- **Response**: `200 OK` -> `ApiEnvelope<Finding>`

#### `PATCH /findings/:id/status`
Update the remediation status and audit notes for a finding.
- **Request Body**:
  ```json
  {
    "status": "remediated",
    "notes": "Patched OpenSSL library to version 3.0.14"
  }
  ```
- **Response**: `200 OK` -> `ApiEnvelope<Finding>`

---

### 4.4 Assets

#### `GET /assets`
List monitored and discovered assets in attack surface scope.
- **Query Parameters**:
  - `page` (optional integer, default: `1`)
  - `pageSize` (optional integer, default: `20`)
  - `type` (optional `AssetType`)
  - `scope` (optional: `in_scope` | `requires_authorization`)
  - `status` (optional: `active` | `inactive` | `unknown`)
  - `search` (optional string: matches `hostname` or `ip`)
  - `sortBy` (optional: `hostname` | `findingsCount` | `lastAssessedAt` | `riskScore`)
  - `sortDir` (optional: `asc` | `desc`)
- **Response**: `200 OK` -> `PaginatedEnvelope<Asset>`

#### `GET /assets/:id`
Retrieve detailed asset specification including ports and technologies.
- **Response**: `200 OK` -> `ApiEnvelope<Asset>`

---

### 4.5 Reports & Export

#### `GET /reports/:assessmentId`
Retrieve the security report metadata for an assessment.
- **Response**: `200 OK` -> `ApiEnvelope<Report>`

#### `GET /reports/:assessmentId/export?format=csv`
Export the assessment findings report in CSV format.
- **Response**: `200 OK` with `Content-Type: text/csv`

#### `GET /reports/:assessmentId/export?format=pdf`
Export the assessment executive report in PDF format.
- **Response**: `200 OK` with `Content-Type: application/pdf`

---

### 4.6 Notifications

#### `GET /notifications`
List user notification stream.
- **Query Parameters**: `page`, `pageSize`
- **Response**: `200 OK` -> `PaginatedEnvelope<Notification>`

#### `POST /notifications/:id/read`
Mark a single notification as read.
- **Response**: `200 OK`

#### `POST /notifications/read-all`
Mark all notifications for the caller as read.
- **Response**: `200 OK`

---

### 4.7 Settings

#### `GET /settings`
Get user and tenant configuration.
- **Response**: `200 OK` -> `ApiEnvelope<Settings>`

#### `PATCH /settings`
Update user preferences and scan defaults.
- **Request Body**: Partial `Settings` fields (excluding `userId`)
- **Response**: `200 OK` -> `ApiEnvelope<Settings>`

---

### 4.8 Dashboard

#### `GET /dashboard/stats`
Retrieve security posture metrics, active scan count, and recent activity.
- **Response**: `200 OK` -> `ApiEnvelope<DashboardStats>`
- **Shape**:
  ```typescript
  interface DashboardStats {
    totalAssessments: number;
    assetsDiscovered: number;
    findingsCount: number;
    highRiskFindings: number;
    securityPostureScore: number; // 0 - 100
    postureLabel: string; // e.g. "Good", "Moderate", "Critical"
    postureRank: string; // e.g. "Top 18% in industry"
    newAssessmentsThisMonth: number;
    newAssetsThisMonth: number;
    activeScans: number;
    distribution: {
      critical: number;
      high: number;
      medium: number;
      low: number;
      informational: number;
    };
    recentActivity: Array<{
      id: string;
      type: string;
      message: string;
      timestamp: string; // ISO 8601
    }>;
  }
  ```

---

## 5. Mock Simulation Reference

When `VITE_USE_MOCK=true`, the mock engine in `src/api/mock/engine.ts` mirrors this API contract with:
1. **Dynamic Latency**: 120ms to 450ms randomized delay to emulate realistic network round-trips.
2. **In-Memory Store**: Mutations to findings status, assessments, settings, and notifications persist across queries in the active browser tab.
3. **Assessment Lifecycle Simulation (`a-003`)**:
   - Total duration: 100 seconds across 5 sequential phases:
     - 00s–16s: Enumeration (Target & Subdomains)
     - 16s–40s: Port & Protocol Fingerprinting
     - 40s–72s: Active Vulnerability Probing
     - 72s–92s: Threat Posture Analysis
     - 92s–100s: Report Generation & Completion
   - Polling: `useLiveAssessment(id)` polls every 4 seconds while `running` or `queued`, automatically halting upon completion or failure.
