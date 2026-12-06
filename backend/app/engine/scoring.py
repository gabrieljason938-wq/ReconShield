"""
Deterministic Security Posture Scoring Engine (Phase P3).

Computes transparent, reproducible posture scores (0-100) based on
observed security check outcomes and finding severity weights.
Documented in docs/SEVERITY.md and docs/SCORING.md.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional

# Severity penalty weights per open finding
SEVERITY_WEIGHTS: Dict[str, int] = {
    "CRITICAL": 25,
    "HIGH": 15,
    "MEDIUM": 5,
    "LOW": 2,
    "INFO": 0,
}

# Minimum checks evaluated to produce a valid score
MIN_CHECKS_REQUIRED: int = 3


@dataclass
class PostureScoreResult:
    score: Optional[int]
    grade: str
    risk_level: str
    reason: Optional[str]
    deductions: int
    findings_count: Dict[str, int]
    checks_evaluated: int
    projected_score: Optional[int] = None


def determine_grade_and_risk(score: Optional[int]) -> tuple[str, str]:
    """Maps a 0-100 score to letter grade and risk level."""
    if score is None:
        return "N/A", "Undetermined"

    if score >= 90:
        return "A", "Low Risk"
    elif score >= 75:
        return "B", "Moderate Risk"
    elif score >= 60:
        return "C", "Elevated Risk"
    elif score >= 40:
        return "D", "High Risk"
    else:
        return "F", "Critical Risk"


def calculate_posture_score(
    findings: List[Any],
    checks_evaluated: int = 10,
    min_checks_required: int = MIN_CHECKS_REQUIRED,
) -> PostureScoreResult:
    """
    Calculates deterministic posture score from a list of findings and evaluated check count.

    Rules:
      1. If checks_evaluated < min_checks_required: returns None with explanation.
      2. Base score is 100.
      3. Deductions applied per open finding:
         CRITICAL: -25, HIGH: -15, MEDIUM: -5, LOW: -2, INFO: 0
      4. Score is clamped between 0 and 100.
      5. Projected score calculates potential score if CRITICAL and HIGH findings are resolved.
    """
    counts = {
        "CRITICAL": 0,
        "HIGH": 0,
        "MEDIUM": 0,
        "LOW": 0,
        "INFO": 0,
    }

    for f in findings:
        sev = getattr(f, "severity", None) or (f.get("severity") if isinstance(f, dict) else "INFO")
        sev_clean = str(sev).upper()
        # Only count open/unresolved findings towards deductions
        status = getattr(f, "status", None) or (f.get("status") if isinstance(f, dict) else "OPEN")
        status_clean = str(status).upper()
        if status_clean not in ("RESOLVED", "REMEDIATED", "FALSE_POSITIVE", "ACCEPTED_RISK"):
            if sev_clean in counts:
                counts[sev_clean] += 1
            else:
                counts["INFO"] += 1

    if checks_evaluated < min_checks_required:
        grade, risk = determine_grade_and_risk(None)
        return PostureScoreResult(
            score=None,
            grade=grade,
            risk_level=risk,
            reason="Insufficient assessment check results to derive posture score",
            deductions=0,
            findings_count=counts,
            checks_evaluated=checks_evaluated,
            projected_score=None,
        )

    deductions = (
        counts["CRITICAL"] * SEVERITY_WEIGHTS["CRITICAL"]
        + counts["HIGH"] * SEVERITY_WEIGHTS["HIGH"]
        + counts["MEDIUM"] * SEVERITY_WEIGHTS["MEDIUM"]
        + counts["LOW"] * SEVERITY_WEIGHTS["LOW"]
    )

    score = max(0, min(100, 100 - deductions))
    grade, risk = determine_grade_and_risk(score)

    # Projected score if all critical & high findings are resolved
    remaining_deductions = (
        counts["MEDIUM"] * SEVERITY_WEIGHTS["MEDIUM"]
        + counts["LOW"] * SEVERITY_WEIGHTS["LOW"]
    )
    projected = max(0, min(100, 100 - remaining_deductions))

    return PostureScoreResult(
        score=score,
        grade=grade,
        risk_level=risk,
        reason=None,
        deductions=deductions,
        findings_count=counts,
        checks_evaluated=checks_evaluated,
        projected_score=projected,
    )
