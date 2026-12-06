<div align="center">

# 🛡️ ReconShield

### Automated Cybersecurity Footprinting, Attack Surface Discovery & Vulnerability Assessment

**Discover · Assess · Prioritize · Protect**

![Release](https://img.shields.io/badge/Release-1.0-0D9488?style=for-the-badge)
![Security](https://img.shields.io/badge/Security-Authorized_Assessment-15803D?style=for-the-badge)
![Tests](https://img.shields.io/badge/Tests-472_Passed-16A34A?style=for-the-badge)
![Platform](https://img.shields.io/badge/Platform-Docker-2496ED?style=for-the-badge&logo=docker&logoColor=white)

[Overview](#overview) • [Features](#core-features) • [Architecture](#system-architecture) • [Installation](#getting-started) • [Security](#security-by-design)

</div>

---

## Overview

ReconShield is an integrated cybersecurity assessment platform designed to help authorized users discover internet-facing assets, evaluate security configurations, identify potential vulnerabilities and prioritize remediation through structured security reports.

The platform combines automated reconnaissance, attack surface discovery, vulnerability correlation and risk analysis into a unified workflow. Domain ownership verification and target validation provide safeguards for responsible, non-intrusive assessments.

## Core Features

| Capability | Description |
| :--- | :--- |
| 🌐 Automated reconnaissance | Collect DNS and publicly available domain information. |
| 🔎 Attack surface discovery | Identify subdomains, exposed services and relevant assets within approved scope. |
| 🔐 Ownership verification | Validate authorization using DNS or HTTP verification challenges. |
| 🛡️ Security assessment | Evaluate TLS configurations, HTTP security headers and other supported security checks. |
| 🧩 Vulnerability correlation | Associate discovered service information with relevant known vulnerability records where available. |
| 📊 Risk prioritization | Organize findings by severity and present an overall security score. |
| 📄 Security reporting | Generate structured assessment reports with findings and remediation guidance. |
| 👥 Access control | Support authenticated users and role-based access. |
| 🧪 Controlled lab | Provide an isolated environment for demonstrating supported assessment workflows. |

## System Architecture

```mermaid
flowchart TD
    U[Authorized User] --> F[React Dashboard]
    F --> A[FastAPI Backend]
    A --> V{Ownership and Scope Validation}
    V -->|Rejected| X[Assessment Blocked]
    V -->|Approved| W[Assessment Worker]
    W --> R[Footprinting and Asset Discovery]
    R --> S[Service and Security Configuration Checks]
    S --> C[Vulnerability Correlation]
    C --> P[Risk Scoring and Prioritization]
    P --> D[(PostgreSQL)]
    A <--> D
    P --> G[Security Report]
    G --> F
```

## Core Modules

### Module 01 — Automated Reconnaissance & Attack Surface Discovery

- Target authorization and scope validation.
- DNS and domain information collection.
- Subdomain and asset discovery.
- Supported service enumeration and attack surface mapping.
- Structured asset inventory for downstream assessment.

### Module 02 — Vulnerability Assessment & Risk Prioritization

- Non-intrusive security configuration checks.
- HTTP header and TLS security analysis.
- Correlation with known vulnerability information.
- Severity classification and security scoring.
- Remediation recommendations and PDF reporting.

## Technology Stack

<div align="center">

![React](https://img.shields.io/badge/React-20232A?style=for-the-badge&logo=react&logoColor=61DAFB)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?style=for-the-badge&logo=typescript&logoColor=white)
![Vite](https://img.shields.io/badge/Vite-646CFF?style=for-the-badge&logo=vite&logoColor=white)
![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-2496ED?style=for-the-badge&logo=docker&logoColor=white)
![Nginx](https://img.shields.io/badge/NGINX-009639?style=for-the-badge&logo=nginx&logoColor=white)
![Vitest](https://img.shields.io/badge/Vitest-729B1B?style=for-the-badge&logo=vitest&logoColor=white)
![Pytest](https://img.shields.io/badge/Pytest-0A9EDC?style=for-the-badge&logo=pytest&logoColor=white)

</div>

| Layer | Technology |
| --- | --- |
| Frontend | React, TypeScript, Vite |
| Backend | Python, FastAPI |
| Persistence | PostgreSQL |
| Assessment execution | Containerized assessment worker |
| Infrastructure | Docker Compose, Nginx |
| Authentication | JWT, Argon2id password hashing |
| Testing | Vitest, pytest |

## Getting Started

### Prerequisites

- Git
- Docker Desktop with Docker Compose
- Windows PowerShell for the provided Windows launchers

### 1. Clone the repository

```powershell
git clone https://github.com/gabrieljason938-wq/ReconShield.git
cd ReconShield
```

For a private repository, authenticate using an account with access.

### 2. Configure the environment

The Windows launcher is designed to initialize a missing local `.env` from the template and generate local secrets. Review `.env.example` for configuration requirements. For manual setup, copy the template and replace all required placeholders with unique, securely generated values before starting Docker Compose.

Never commit real environment files, credentials, database backups or private assessment reports.

### 3. Start the application

```powershell
.\start.bat lab
```

For a container rebuild, use:

```powershell
.\start.bat build
```

| Service | Local address |
| --- | --- |
| Web dashboard | http://localhost:5173 |
| Backend | http://localhost:8000 |
| Health endpoint | http://localhost:8000/api/health |

Use the locally configured development account credentials. Keep them private; development seeding is not intended for production.

### 4. Stop the application

```powershell
.\stop.bat
```

## Assessment Workflow

1. Authenticate using an authorized account.
2. Register a target that you own or have explicit permission to assess.
3. Complete the ownership verification challenge and confirm scope.
4. Initiate an assessment using the supported controls.
5. Review discovered assets, security findings and risk classifications.
6. Export the security report and review remediation recommendations.

## Project Structure

```text
ReconShield/
├── backend/
│   ├── app/                 # API, assessment engine and services
│   ├── tests/               # Backend automated tests
│   └── .env.example         # Backend configuration template
├── src/                     # React frontend
├── scripts/                 # Development and verification utilities
├── docs/                    # Technical documentation
├── lab/                     # Controlled assessment environment
├── docker-compose.yml       # Container orchestration
├── .env.example             # Environment configuration template
├── .gitignore               # Sensitive and generated file exclusions
├── start.bat                # Windows startup launcher
├── stop.bat                 # Windows shutdown launcher
└── README.md
```

## Security by Design

| Control | Purpose |
| --- | --- |
| Domain ownership verification | Restrict assessment workflows to authorized targets. |
| Scope validation | Enforce approved assessment boundaries. |
| SSRF safeguards | Reject prohibited targets in normal assessment workflows. |
| JWT authentication | Authenticate API requests. |
| Argon2id hashing | Protect stored account passwords. |
| Role-based access | Restrict operations according to user permissions. |
| Environment-based secrets | Avoid embedding live credentials in application source. |
| Development seeding restrictions | Prevent development account seeding in staging and production. |
| Secret scanning | Identify potential credential exposure before publication. |

These controls reduce risk but do not constitute a guarantee of security. Production deployment requires separate hardening, configuration review and ongoing security maintenance.

## Testing & Validation

| Test suite | Reported passed | Reported failures |
| --- | ---: | ---: |
| Frontend — Vitest | 105 | 0 |
| Backend — pytest | 367 | 0 |
| **Total** | **472** | **0** |

The pre-release validation report also records successful container health checks, rotated-credential authentication, rejection of legacy JWT signatures and rejection of a prohibited loopback assessment target. Secret scanning reported seven synthetic test-fixture matches and no findings in production application code.

Run tests from a configured development environment with dependencies installed:

```powershell
npm test
backend\.venv\Scripts\pytest.exe -n 4 backend/tests/
```

The counts above describe the reported initial release validation, not a continuously updated CI status.

## Limitations

- Automated findings require human review and may include false positives or false negatives.
- Vulnerability correlation depends on available service information and vulnerability data.
- The platform does not replace a comprehensive manual penetration test.
- Assessment coverage depends on approved scope and target accessibility.

## Future Enhancements

- Scheduled authorized assessments and security posture comparisons.
- Expanded vulnerability intelligence integration.
- AI-assisted finding explanations and remediation prioritization.
- Enhanced reporting, notifications and organizational asset management.
- Continuous integration and automated release security checks.

## Responsible Use

ReconShield is intended for defensive cybersecurity, education and explicitly authorized security assessments. Only assess systems you own or have written permission to evaluate. Do not use the platform to access unauthorized systems, disrupt services or collect private information. Follow applicable laws and the agreed assessment scope.

## Security Reporting

If you discover a security issue, contact the repository maintainer privately. Do not publish live credentials, sensitive target details or unredacted assessment evidence in public issues.

## Developer

**A. Jason Gabriel**  
B.Tech Information Technology · SIMATS Engineering

[![GitHub](https://img.shields.io/badge/GitHub-gabrieljason938--wq-181717?style=for-the-badge&logo=github)](https://github.com/gabrieljason938-wq)

## License

No open-source license is specified in this README. Refer to the repository's license file, if present, for applicable terms.

---

<div align="center">

**ReconShield — Understand your attack surface. Strengthen your security posture.**

Built for responsible cybersecurity assessment.

</div>
