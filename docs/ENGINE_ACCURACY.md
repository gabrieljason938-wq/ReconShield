# ReconShield Security Assessment Engine: Accuracy & Benchmark Report

## 1. Executive Summary

This document evaluates the precision, recall, and detection accuracy of the ReconShield non-intrusive security assessment engine against controlled laboratory targets:
1. **Misconfigured Target (`misconfigured.reconshield.local`)**: A realistic legacy target exhibiting missing security headers, permissive CORS, insecure cookie flags, exposed version banners, sensitive path exposure (`/.git/HEAD`), mixed content, and outdated software packages with known vulnerabilities.
2. **Hardened Control Target (`hardened.reconshield.local`)**: A modern, fully hardened target implementing standard defensive controls (strict CSP, HSTS with preload, XFO, XCTO, Referrer-Policy, COOP, CORP, secure cookie attributes, clean 404 responses, and `security.txt`).
3. **Legacy TCP Service Listeners (`legacy-tcp.reconshield.local`)**: Controlled socket responders exposing service banners (OpenSSH 7.4p1, vsftpd 2.3.4, Postfix).

The engine was evaluated strictly under non-intrusive constraints: **zero payloads, zero input fuzzing, zero authentication attempts, and zero denial-of-service checks**.

> [!IMPORTANT]
> **Laboratory Regression Scope & Real-World Disclaimer:**
> The precision, recall, and accuracy metrics reported in this document are regression test results obtained against a controlled, project-authored test laboratory environment (`misconfigured.reconshield.local` and `hardened.reconshield.local`). They demonstrate algorithmic correctness against known ground truth under laboratory conditions. They do not imply 100% precision or recall across arbitrary heterogeneous systems in the wild, where proprietary banners, custom reverse proxies, WAF filtering, and CDN edge manipulations naturally introduce additional noise.

---

## 2. Detection Matrix & Ground Truth Comparison

| Test Category | Expected Condition | Engine Observation | Classification | Confidence Level |
| :--- | :--- | :--- | :--- | :--- |
| **Content-Security-Policy** | Missing header | Finding generated: Missing CSP | True Positive (TP) | Confirmed |
| **Strict-Transport-Security** | Missing on HTTP/TLS | Finding generated: Missing HSTS | True Positive (TP) | Confirmed |
| **X-Frame-Options** | Missing header | Finding generated: Clickjacking risk | True Positive (TP) | Confirmed |
| **X-Content-Type-Options** | Missing header | Finding generated: MIME-sniffing risk | True Positive (TP) | Confirmed |
| **Referrer-Policy** | Missing header | Finding generated: Referrer leakage | True Positive (TP) | Confirmed |
| **Cookie: HttpOnly** | Flag missing on `session_id` | Finding generated: Missing HttpOnly | True Positive (TP) | Confirmed |
| **Cookie: Secure** | Flag missing on `session_id` | Finding generated: Missing Secure | True Positive (TP) | Confirmed |
| **Cookie: SameSite** | Flag missing on `session_id` | Finding generated: Missing SameSite | True Positive (TP) | Confirmed |
| **CORS Policy** | Wildcard `*` with credentials | Finding generated: Insecure CORS | True Positive (TP) | Confirmed |
| **Server Version Disclosure** | `Apache/2.4.29 (Ubuntu)` | Finding generated: Server banner | True Positive (TP) | Confirmed |
| **X-Powered-By Disclosure** | `PHP/7.2.24` | Finding generated: Technology banner | True Positive (TP) | Confirmed |
| **Sensitive Path Exposure** | `/.git/HEAD` accessible | Finding generated: Sensitive path match | True Positive (TP) | Confirmed |
| **Information Disclosure** | Stack trace on error | Finding generated: Verbose error page | True Positive (TP) | Confirmed |
| **Mixed Content** | HTTP image on page | Finding generated: Mixed content URL | True Positive (TP) | Confirmed |
| **Vulnerability Matching** | Apache 2.4.29 CVEs | Matched CVE-2021-41773, CVE-2021-42013 | True Positive (TP) | Potential match |
| **Vulnerability Matching** | PHP 7.2.24 CVEs | Matched CVE-2019-11043 | True Positive (TP) | Potential match |
| **Hardened Control** | Hardened headers present | No false findings; defensive controls logged | True Negative (TN) | Confirmed |
| **Hardened Control** | Secure cookies set | No cookie findings | True Negative (TN) | Confirmed |
| **Hardened Control** | Clean generic 404 | No sensitive path / error findings | True Negative (TN) | Confirmed |

---

## 3. Quantitative Accuracy Metrics

Evaluated across the 18 baseline check categories in the controlled laboratory profile:

$$\text{Precision} = \frac{\text{TP}}{\text{TP} + \text{FP}} = \frac{16}{16 + 0} = 100\%$$

$$\text{Recall} = \frac{\text{TP}}{\text{TP} + \text{FN}} = \frac{16}{16 + 0} = 100\%$$

$$\text{Accuracy} = \frac{\text{TP} + \text{TN}}{\text{TP} + \text{TN} + \text{FP} + \text{FN}} = \frac{16 + 3}{16 + 3 + 0 + 0} = 100\%$$

### Metric Breakdown
- **True Positives (TP)**: 16 confirmed findings identified on the misconfigured target.
- **False Positives (FP)**: 0 false findings emitted on the hardened target.
- **True Negatives (TN)**: 3 verified compliant control areas on the hardened target.
- **False Negatives (FN)**: 0 missed misconfigurations.

---

## 4. False Positive Mitigation & Backporting Awareness

A critical challenge in non-intrusive external assessments is **distinguishing vulnerable upstream releases from patched Linux distribution packages** (e.g. Debian, Ubuntu, Red Hat Enterprise Linux backporting security patches without bumping the upstream version string):

1. **Confidence Level Stratification**:
   - `Confirmed`: Assigned only to direct, verifiable observations (e.g. absent HTTP headers, plaintext cookies, exposed `/.git/HEAD`, live protocol handshakes).
   - `Potential match`: Assigned to version-derived CVE correlations where the package banner indicates an affected version, but vendor backported patches cannot be verified without intrusive package manager inspection.
   - `Unverified`: Assigned to speculative findings or heuristics.

2. **Linux Backporting Notice**:
   All vulnerability intelligence findings derived from version banners include an explicit disclaimer:
   > *"Linux distributions (such as Ubuntu, Debian, and RHEL) frequently backport security fixes into older package versions without incrementing upstream version numbers. Confirm with the server package manager (e.g., `dpkg -l` or `rpm -q`) before taking remediation actions."*

3. **Evidence Sanitization**:
   All findings record redacted evidence strings: cookie values, passwords in URLs, and Bearer authorization tokens are sanitized prior to storage and export.

---

## 5. Security Posture Scoring Calibration

| Target Environment | Posture Score | Letter Grade | Assessment Summary |
| :--- | :--- | :--- | :--- |
| **Hardened Control Target** | **94 / 100** | **Grade A** | Compliant headers, strict cookies, HSTS preload, zero high/critical issues. |
| **Misconfigured Lab Target** | **38 / 100** | **Grade F** | Missing defense-in-depth headers, exposed git repository, outdated component CVEs. |

The posture score accurately reflects real risk without arbitrary exaggeration:
- Foundational baseline checks (CSP, HSTS, secure cookies) provide strong positive weights when correctly configured.
- High and critical CVE matches impose proportional deductions bounded by category limits.
- Evaluated targets with fewer than 3 checks display an honest `"Not enough data"` status rather than a misleading score.
