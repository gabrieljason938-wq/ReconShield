"""
Standard Files & Sensitive Path Check Plugin.

Fetches a fixed set of well-known files and sensitive paths using GET requests only.

Standard files (robots.txt, security.txt, sitemap.xml):
  - 200 OK → informational note (INFO finding)

Sensitive paths (fixed list of ≤10 — NOT user-configurable, NOT a wordlist):
  - 200 OK + signature matched → MEDIUM "Sensitive File Exposed"
  - 200 OK + no signature      → LOW    "Sensitive Path Accessible"
  - Other status codes         → recorded in evidence only (no finding)

NEVER stores or displays file contents.
Evidence contains only: path, status_code, signature_matched (bool).

Requests issued: GET only, follow_redirects=False for sensitive paths.
No payloads, no fuzzing, no brute-forcing.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional, Tuple

from backend.app.engine.net import AuditedNetworkClient
from backend.app.engine.plugins.base import (
    BaseCheckPlugin,
    CheckObservation,
    FindingDraft,
    resolve_target_url,
)

logger = logging.getLogger("reconshield.engine.plugins.standard_files")

# ---------------------------------------------------------------------------
# Fixed lists — NOT user-configurable
# ---------------------------------------------------------------------------

STANDARD_FILES: List[Tuple[str, str]] = [
    ("robots.txt", "/robots.txt"),
    ("security.txt", "/security.txt"),
    ("security.txt (well-known)", "/.well-known/security.txt"),
    ("sitemap.xml", "/sitemap.xml"),
]

# Exactly 10 paths — fixed in code, never extended from user input or config
SENSITIVE_PATHS: List[str] = [
    "/.git/HEAD",
    "/.env",
    "/.env.local",
    "/config.php",
    "/phpinfo.php",
    "/.htaccess",
    "/web.config",
    "/backup.sql",
    "/admin/",
    "/.DS_Store",
]

# Non-sensitive byte signatures used to confirm exposure (we look for these in
# response bodies but do NOT store the body).  Any match confirms the file is real.
_SENSITIVE_SIGNATURES: Dict[str, List[str]] = {
    "/.git/HEAD": ["ref: refs/heads/"],
    "/.env": ["DB_PASSWORD", "SECRET_KEY", "API_KEY", "DATABASE_URL"],
    "/.env.local": ["DB_PASSWORD", "SECRET_KEY", "API_KEY"],
    "/config.php": ["password", "db_pass", "db_host"],
    "/phpinfo.php": ["PHP Version", "phpinfo()"],
    "/.htaccess": ["RewriteRule", "AuthType", "Require"],
    "/web.config": ["<configuration>", "connectionStrings"],
    "/backup.sql": ["CREATE TABLE", "INSERT INTO", "mysqldump"],
    "/admin/": ["administration", "admin panel", "dashboard"],
    "/.DS_Store": [b"\x00\x00\x00\x01\x42\x75\x64\x31".decode("latin-1")],
}


def _check_signature(path: str, body: str) -> bool:
    """Returns True if any configured signature is found in the body (case-insensitive)."""
    sigs = _SENSITIVE_SIGNATURES.get(path, [])
    body_lower = body.lower()
    for sig in sigs:
        if sig.lower() in body_lower:
            return True
    return False


class StandardFilesPlugin(BaseCheckPlugin):
    """
    Checks for exposed standard files and sensitive paths.

    Uses GET requests only.  follow_redirects=False for sensitive paths.
    Never stores response body content — only records status and boolean
    signature match.
    """

    name: str = "standard_files"
    description: str = (
        "Checks for accessible standard web files (robots.txt, security.txt) "
        "and a fixed set of sensitive paths (/.git/HEAD, /.env, etc.)."
    )
    category: str = "INFORMATION_DISCLOSURE"

    async def _execute(self, target: str, client: AuditedNetworkClient) -> CheckObservation:
        host, url = resolve_target_url(target)
        base_url = url.rstrip("/")

        evidence: Dict[str, Any] = {
            "base_url": base_url,
            "standard_files": [],
            "sensitive_paths": [],
        }

        findings: List[FindingDraft] = []

        # ------------------------------------------------------------------
        # 1. Standard files (informational)
        # ------------------------------------------------------------------
        for label, path in STANDARD_FILES:
            url = f"{base_url}{path}"
            status_code: Optional[int] = None
            path_error: Optional[str] = None
            try:
                resp = await client.get(url, follow_redirects=True, timeout=8.0)
                status_code = resp.status_code
            except Exception as exc:
                logger.debug("Standard file GET failed: %s — %s", url, exc)
                path_error = str(exc)

            entry: Dict[str, Any] = {
                "label": label,
                "path": path,
                "status_code": status_code,
            }
            if path_error:
                entry["error"] = path_error
            evidence["standard_files"].append(entry)

            if status_code == 200:
                findings.append(FindingDraft(
                    title=f"Standard File Accessible: {path}",
                    severity="INFO",
                    description=(
                        f"The file '{path}' ({label}) returned HTTP 200. "
                        "Standard files like robots.txt or security.txt are often intentional; "
                        "review their contents manually to ensure no sensitive paths are listed."
                    ),
                    confidence="CONFIRMED",
                    cvss_score=None,
                    cwe="CWE-200",
                    evidence={"path": path, "status_code": 200},
                    remediation=[
                        f"Review '{path}' to ensure it does not expose sensitive paths or information."
                    ],
                ))

        # ------------------------------------------------------------------
        # 2. Sensitive paths
        # ------------------------------------------------------------------
        for path in SENSITIVE_PATHS:
            url = f"{base_url}{path}"
            status_code = None
            sig_matched = False
            path_error = None
            try:
                resp = await client.get(url, follow_redirects=False, timeout=8.0)
                status_code = resp.status_code

                if status_code == 200:
                    # Read up to 4 KB to check signature — never store content
                    body_snippet = (resp.text or "")[:4096]
                    sig_matched = _check_signature(path, body_snippet)
                    # Explicitly discard body reference
                    del body_snippet
            except Exception as exc:
                logger.debug("Sensitive path GET failed: %s — %s", url, exc)
                path_error = str(exc)

            entry = {
                "path": path,
                "status_code": status_code,
                "signature_matched": sig_matched,
            }
            if path_error:
                entry["error"] = path_error
            evidence["sensitive_paths"].append(entry)

            if status_code == 200:
                if sig_matched:
                    findings.append(FindingDraft(
                        title=f"Sensitive File Exposed: {path}",
                        severity="MEDIUM",
                        description=(
                            f"The sensitive path '{path}' returned HTTP 200 and the response "
                            "matches a known signature indicating the file is genuine.  "
                            "This may expose credentials, secrets, source-control metadata, "
                            "or configuration details."
                        ),
                        confidence="CONFIRMED",
                        cvss_score=6.5,
                        cwe="CWE-200",
                        evidence={"path": path, "status_code": 200, "signature_matched": True},
                        remediation=[
                            f"Restrict public access to '{path}'.  "
                            "Move secrets out of web-accessible directories.  "
                            "Add this path to your web server's deny rules."
                        ],
                    ))
                else:
                    findings.append(FindingDraft(
                        title=f"Sensitive Path Accessible: {path}",
                        severity="LOW",
                        description=(
                            f"The sensitive path '{path}' returned HTTP 200.  "
                            "No known content signature was matched, but the path being "
                            "accessible warrants manual review."
                        ),
                        confidence="TENTATIVE",
                        cvss_score=3.1,
                        cwe="CWE-200",
                        evidence={"path": path, "status_code": 200, "signature_matched": False},
                        remediation=[
                            f"Investigate whether '{path}' should be publicly accessible.  "
                            "If not, block access via web server configuration."
                        ],
                    ))

        if findings:
            # Downgrade to PASS if the only findings are INFO (standard files)
            non_info = [f for f in findings if f.severity != "INFO"]
            if non_info:
                return CheckObservation(
                    plugin_name=self.name,
                    target=host,
                    status="FINDING",
                    passed=False,
                    confidence="CONFIRMED",
                    evidence=evidence,
                    findings=findings,
                )

        return CheckObservation(
            plugin_name=self.name,
            target=host,
            status="PASS",
            passed=True,
            confidence="CONFIRMED",
            evidence=evidence,
            findings=findings,  # may contain INFO-level findings
        )
