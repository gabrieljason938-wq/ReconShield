# ReconShield: Ethical Boundaries, Safety Rules, and Legal Limits

## 1. Ethical Foundation & Purpose

ReconShield was engineered as a non-intrusive, authorized-only external security assessment platform. Its mission is to empower defenders, system administrators, and security assessors with transparent insights into their perimeter security posture without introducing stability risks, data privacy violations, or operational hazards.

Operating security tools against third-party systems without documented authorization is unethical and unlawful under major cybersecurity statutes, including:
- **United States**: Computer Fraud and Abuse Act (CFAA, 18 U.S.C. § 1030)
- **United Kingdom**: Computer Misuse Act 1990
- **European Union**: Directive 2013/40/EU on Attacks Against Information Systems
- **India**: Information Technology Act, 2000 (§ 43 and § 66)

ReconShield embeds ethical constraints directly into its runtime code, data models, and network gateway, making unauthorized or harmful actions architecturally impossible.

---

## 2. Hard Non-Negotiable Safety Rules

The ReconShield engine enforces five non-negotiable rules across all modules:

1. **Strictly Non-Intrusive**:
   - **Zero Exploits**: The engine never executes exploits, proof-of-concept payloads, or active shell probes.
   - **Zero Input Fuzzing**: Input parameters, query strings, and form bodies are never subjected to fuzzed character sets or injection vectors (SQLi, XSS, SSRF payloads).
   - **Zero Brute-Forcing**: The engine does not perform dictionary attacks, directory brute-forcing, password spraying, or credential stuffing.
   - **Zero Authentication Bypass**: Authentication gates and session cookies are never tampered with to bypass access controls.
   - **Zero Denial-of-Service**: Load testing, connection saturation, slowloris patterns, and packet floods are strictly prohibited.

2. **Single Audited Network Gateway**:
   - Outbound network traffic is exclusively mediated by `AuditedNetworkClient` (`backend/app/engine/net.py`).
   - Standard network library imports (`httpx`, `requests`, `urllib`, `socket`, `ssl`) are strictly prohibited within engine assessment modules and verified via AST unit tests (`backend/tests/test_engine_net.py`).

3. **Mandatory Ownership Verification**:
   - Probing beyond public DNS lookups is strictly forbidden until target ownership is cryptographically verified (DNS TXT record or HTTP well-known token) or administratively whitelisted (`ALLOWED_LAB_SCOPES`).
   - Discovered sibling domains, IP addresses, or subdomains not confirmed in scope are cataloged as `requires_authorization` and left untouched.

4. **Zero-Trust SSRF Defense & IP Pinning**:
   - Every DNS result and connection is evaluated against zero-trust SSRF rules.
   - Connections to loopback (`127.0.0.0/8`), RFC 1918 private subnets, link-local addresses, and cloud provider metadata services (`169.254.169.254`, `169.254.170.2`, `100.100.100.200`, `fd00:ec2::254`) are intercepted and terminated immediately.
   - Connections connect strictly to the pinned IP with HTTP `Host` and TLS SNI pinned to the target hostname, eliminating DNS rebinding (TOCTOU) risks.

5. **Evidence Sanitization**:
   - Credentials in URLs (`username:password@host`), session cookies, and `Authorization: Bearer` headers are redacted prior to storage in database logs, reports, and UI responses.

---

## 3. Two-Factor Ownership Verification Protocol

To prevent unauthorized target testing, ReconShield requires users to prove administrative control of the target before active probes can execute:

```mermaid
sequenceDiagram
    autonumber
    actor User as Security Assessor
    participant UI as ReconShield Frontend
    participant API as Assessment API
    participant Target as Target Domain
    
    User->>UI: Submit Target (e.g. acme.com)
    UI->>API: POST /api/v1/assessments (Target Registered in DRAFT)
    API-->>UI: Return Unique Verification Challenge Token (e.g. rs-verify-9a8b7c...)
    Note over User,Target: Assessor proves administrative ownership
    alt Method 1: DNS TXT Record
        User->>Target: Add TXT record _reconshield-verify.acme.com = rs-verify-9a8b7c...
    else Method 2: HTTP Well-Known File
        User->>Target: Host file at /.well-known/reconshield-verification.txt
    end
    User->>UI: Click "Check Verification"
    UI->>API: POST /api/v1/targets/{id}/verify-ownership
    API->>Target: Resolve DNS TXT / Fetch HTTP Challenge via AuditedNetworkClient
    Target-->>API: Challenge Token Returned
    API-->>UI: Target Status -> VERIFIED
    User->>UI: Click "Start Assessment" (Enabled)
    UI->>API: POST /api/v1/assessments/{id}/start
```

If ownership cannot be confirmed, the assessment start action remains disabled. In automated pipeline executions, unverified targets stop at Stage 1 and transition to `FAILED` without active probing.

---

## 4. Scope Boundaries and Discovered Infrastructure

During Stage 2 (DNS Enumeration) and Stage 3 (Service Discovery), sibling infrastructure (e.g. mail servers, DNS servers, subdomains) may be discovered. ReconShield maintains strict boundary controls:
- Discovered assets are recorded in the inventory database with the flag `requires_authorization = True`.
- In the frontend UI (`AssetTable`, `AssetDetailPanel`), these assets display an orange badge labeled **"Requires Auth (Untested)"** with the explanatory tooltip:
  > *"Discovered via DNS or service correlation. Testing inhibited because target ownership has not been explicitly proven."*
- Probing or port scanning of unverified discovered assets is strictly blocked.

---

## 5. Responsible Disclosure & RFC 9116

ReconShield promotes responsible disclosure standards:
- **Security.txt Support**: The engine automatically checks for `/.well-known/security.txt` per RFC 9116, cataloging published security contact information, encryption keys, and disclosure policies.
- **Controlled Reporting**: Findings generated by ReconShield are intended solely for the authorized asset owner. Generated PDF and JSON reports contain clear distribution warnings prohibiting unauthorized dissemination.

---

## 6. Known Limitations and Architectural Boundaries

To ensure complete transparency and prevent misunderstanding of assessment outcomes, the following technical limitations are explicitly documented:

1. **Curated Local CVE Intelligence & Absence of Runtime NVD Sync**:
   - CVE vulnerability matching operates strictly against a local, curated advisory database (`cve_cache` table) containing **30 high-impact, representative CVE records** (data snapshot date: `2026-11-20 UTC`, seeded from `backend/app/engine/knowledge/cve_vulnerability.yaml`).
   - The assessment pipeline **never queries the National Vulnerability Database (NVD) or external vulnerability feeds in real time during an assessment**. This architectural isolation prevents egress leaks, third-party dependency failures, and unbounded latency.
   - An offline synchronization script (`backend/app/services/nvd_sync.py`, CLI: `python -m app.cli sync-cves`) is provided to query the NVD REST API 2.0 (`https://services.nvd.nist.gov/rest/json/cves/2.0`) and CISA KEV feed with rate limiting (0.65s with API key, 6.0s without) and exponential backoff. **This sync script was NOT run during environment deployment or test runs**; all intelligence is read strictly from the verified local seed catalog.
   - Findings produced by version correlation are classified strictly with **`POTENTIAL`** confidence. They indicate that software banners match known vulnerable version ranges, but cannot account for package maintainer security backports (common in Debian, Ubuntu, and RHEL) without invasive host-level inspection.

2. **Laboratory Regression Metrics vs. Real-World Assessment**:
   - Accuracy benchmarks and quantitative metrics documented in `docs/ENGINE_ACCURACY.md` represent regression verification against a controlled, project-authored test lab environment (`misconfigured.reconshield.local` and `hardened.reconshield.local`).
   - These laboratory figures validate test-suite pass criteria and deterministic behavior against known synthetic vulnerabilities; they do **not** represent real-world accuracy across heterogeneous enterprise environments with dynamic CDNs, web application firewalls, or custom reverse proxies.

