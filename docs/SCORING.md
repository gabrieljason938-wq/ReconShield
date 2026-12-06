# ReconShield Security Posture Scoring Methodology

ReconShield provides an objective, transparent, and reproducible Security Posture Score ranging from 0 to 100.

---

## 1. Mathematical Formulation

The posture score is calculated deterministically from verified security checks and open finding severity weights:

$$\text{Deductions} = (25 \times N_{\text{CRITICAL}}) + (15 \times N_{\text{HIGH}}) + (5 \times N_{\text{MEDIUM}}) + (2 \times N_{\text{LOW}})$$

$$\text{Posture Score} = \max\left(0, \min\left(100, 100 - \text{Deductions}\right)\right)$$

Where $N_{\text{SEV}}$ represents the count of **open** findings for that severity category. Informational (`INFO`) findings do not deduct points. Findings marked as `RESOLVED`, `REMEDIATED`, or `FALSE_POSITIVE` are excluded from deductions.

---

## 2. Sufficiency Threshold

A posture score is computed **only** when sufficient data is available:
- **Minimum Checks Required:** At least **3** discrete security check plugins must execute successfully.
- If fewer than 3 checks complete (e.g., job cancelled early or targets unreachable), the posture score is stored as `null` with the explanation:
  > *"Insufficient assessment check results to derive posture score"*

---

## 3. Score Ranges, Letter Grades & Risk Levels

| Score Range | Letter Grade | Risk Classification | Action Required |
|---|---|---|---|
| **90 – 100** | **A** | **Low Risk** | Excellent defensive posture. Maintain regular monitoring and patching routines. |
| **75 – 89** | **B** | **Moderate Risk** | Solid posture with minor defense-in-depth gaps. Remediate medium-priority findings. |
| **60 – 74** | **C** | **Elevated Risk** | Noticeable security gaps present. Plan remediation within 14–30 business days. |
| **40 – 59** | **D** | **High Risk** | Critical vulnerabilities or exposed administrative services. Prioritize immediate fixes. |
| **0 – 39** | **F** | **Critical Risk** | Severe vulnerabilities present (e.g. unauthenticated file exposure or database ports). Immediate incident triage recommended. |

---

## 4. Projected Score

Reports and dashboards calculate a **Projected Score**, representing the posture score the organization will achieve immediately upon resolving all `CRITICAL` and `HIGH` severity findings.
