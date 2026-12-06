"""
Extended Service Discovery & Banner Reading Check Plugin (EXTENDED_LAB profile only).

Strict Constraints & Preconditions:
Runs ONLY if ALL of the following four conditions are met:
  1. Profile is EXTENDED_LAB (client.profile == "EXTENDED_LAB")
  2. Target host matches an admin-configured laboratory scope (matches_lab_scope)
  3. Target ownership is verified (client.ownership_verified is True)
  4. ENGINE_EXTENDED_ENABLED setting is True

If any condition fails, the check returns a SKIP observation documenting the reason.

Network Discovery Rules:
  - Plain TCP connect checks only: no SYN scanning, no UDP, no packet fragmentation.
  - Fixed, configurable port list (~30 common service ports, never a full port range).
  - Low concurrency with sequential delays between probes.
  - Greeting banner reading only: no exploit probes, no authentication attempts.
  - Conservative product & version regex parsing.
  - Findings for exposed database/administrative services are "POTENTIAL" (Potential match)
    unless the service was confirmed by an explicit protocol banner.
"""

from __future__ import annotations

import asyncio
import logging
import re
from typing import Any, Dict, List, Optional, Tuple

from backend.app.core.config import settings
from backend.app.engine.net import AuditedNetworkClient
from backend.app.engine.plugins.base import (
    BaseCheckPlugin,
    CheckObservation,
    FindingDraft,
    resolve_target_url,
)
from backend.app.services.target_validation import matches_lab_scope

logger = logging.getLogger("reconshield.engine.plugins.service_discovery")

# Standard default port map for initial identification
PORT_SERVICE_MAP: Dict[int, str] = {
    21: "ftp",
    22: "ssh",
    23: "telnet",
    25: "smtp",
    53: "dns",
    80: "http",
    110: "pop3",
    111: "rpcbind",
    135: "msrpc",
    139: "netbios-ssn",
    143: "imap",
    443: "https",
    445: "microsoft-ds",
    993: "imaps",
    995: "pop3s",
    1433: "mssql",
    1521: "oracle",
    2049: "nfs",
    3306: "mysql",
    3389: "ms-wbt-server",  # RDP
    5432: "postgresql",
    5900: "vnc",
    6379: "redis",
    8000: "http-alt",
    8080: "http-proxy",
    8443: "https-alt",
    8888: "http-alt",
    9200: "elasticsearch",
    27017: "mongodb",
}

# Administrative and Database ports subject to exposed service findings
ADMIN_DB_SERVICES: Dict[int, Dict[str, Any]] = {
    23: {"type": "Remote Administration", "name": "Telnet", "severity": "HIGH", "cvss": 7.5, "cwe": "CWE-319"},
    3389: {"type": "Remote Administration", "name": "RDP", "severity": "HIGH", "cvss": 7.5, "cwe": "CWE-284"},
    5900: {"type": "Remote Administration", "name": "VNC", "severity": "HIGH", "cvss": 7.5, "cwe": "CWE-284"},
    1433: {"type": "Database", "name": "Microsoft SQL Server", "severity": "HIGH", "cvss": 7.5, "cwe": "CWE-284"},
    1521: {"type": "Database", "name": "Oracle Database", "severity": "HIGH", "cvss": 7.5, "cwe": "CWE-284"},
    3306: {"type": "Database", "name": "MySQL / MariaDB", "severity": "HIGH", "cvss": 7.5, "cwe": "CWE-284"},
    5432: {"type": "Database", "name": "PostgreSQL", "severity": "HIGH", "cvss": 7.5, "cwe": "CWE-284"},
    6379: {"type": "Database", "name": "Redis", "severity": "HIGH", "cvss": 7.5, "cwe": "CWE-284"},
    9200: {"type": "Database", "name": "Elasticsearch", "severity": "HIGH", "cvss": 7.5, "cwe": "CWE-284"},
    27017: {"type": "Database", "name": "MongoDB", "severity": "HIGH", "cvss": 7.5, "cwe": "CWE-284"},
    445: {"type": "File Sharing", "name": "SMB", "severity": "MEDIUM", "cvss": 5.3, "cwe": "CWE-284"},
    111: {"type": "RPC", "name": "rpcbind", "severity": "MEDIUM", "cvss": 5.3, "cwe": "CWE-284"},
    135: {"type": "RPC", "name": "MSRPC", "severity": "MEDIUM", "cvss": 5.3, "cwe": "CWE-284"},
    22: {"type": "Remote Administration", "name": "SSH", "severity": "LOW", "cvss": 3.1, "cwe": "CWE-284"},
}


def parse_banner(port: int, raw_banner: Optional[str]) -> Tuple[str, Optional[str], Optional[str], str]:
    """
    Parses product, version, and service name from raw greeting banner or port association.
    Returns: (service_name, product, version, confidence)
      - confidence is "CONFIRMED" when banner explicitly names product/version
      - confidence is "POTENTIAL" when inferred from port alone
    """
    default_service = PORT_SERVICE_MAP.get(port, f"service-{port}")

    if not raw_banner:
        return default_service, None, None, "POTENTIAL"

    banner_clean = raw_banner.strip()

    # 1. SSH banner: e.g. SSH-2.0-OpenSSH_8.9p1 Ubuntu-3ubuntu0.1
    ssh_match = re.search(r"^SSH-[0-9\.]+-([A-Za-z0-9_\.\-]+)", banner_clean)
    if ssh_match:
        full_ssh = ssh_match.group(1)
        if "_" in full_ssh:
            prod, ver = full_ssh.split("_", 1)
            return "ssh", prod, ver, "CONFIRMED"
        return "ssh", full_ssh, None, "CONFIRMED"

    # 2. FTP banner: e.g. 220 (vsFTPd 3.0.3) or 220 ProFTPD 1.3.5 Server
    ftp_match = re.search(r"(?:vsFTPd|ProFTPD|Pure-FTPd|FileZilla Server)[\s/]?([0-9\.]+)?", banner_clean, re.IGNORECASE)
    if ftp_match:
        prod = ftp_match.group(0).split()[0].split("/")[0]
        ver = ftp_match.group(1)
        return "ftp", prod, ver, "CONFIRMED"
    if banner_clean.startswith("220") and "ftp" in banner_clean.lower():
        return "ftp", "FTP Server", None, "CONFIRMED"

    # 3. SMTP banner: e.g. 220 mail.example.com ESMTP Postfix (Ubuntu)
    smtp_match = re.search(r"(?:ESMTP|SMTP)\s+([A-Za-z]+)(?:\s+([0-9\.]+))?", banner_clean)
    if smtp_match:
        prod = smtp_match.group(1)
        ver = smtp_match.group(2)
        return "smtp", prod, ver, "CONFIRMED"
    if banner_clean.startswith("220") and ("smtp" in banner_clean.lower() or "esmtp" in banner_clean.lower()):
        return "smtp", "SMTP Server", None, "CONFIRMED"

    # 4. HTTP Server header: e.g. HTTP Server: nginx/1.24.0 or Apache/2.4.52
    if banner_clean.startswith("HTTP Server:"):
        server_val = banner_clean.split(":", 1)[1].strip()
        http_match = re.search(r"([A-Za-z0-9\-_]+)/([0-9\.]+)", server_val)
        if http_match:
            return "http", http_match.group(1), http_match.group(2), "CONFIRMED"
        return "http", server_val.split()[0], None, "CONFIRMED"

    # 5. MySQL / MariaDB greeting: contains version string and mariadb/mysql
    mysql_match = re.search(r"([0-9]+\.[0-9]+\.[0-9]+)(?:-([A-Za-z0-9_\-]+))?", banner_clean)
    if mysql_match and ("mysql" in banner_clean.lower() or "mariadb" in banner_clean.lower()):
        ver = mysql_match.group(1)
        prod = "MariaDB" if "mariadb" in banner_clean.lower() else "MySQL"
        return "mysql", prod, ver, "CONFIRMED"

    # 6. Redis greeting / responses
    if "-DENIED" in banner_clean or "-NOAUTH" in banner_clean or "redis" in banner_clean.lower():
        return "redis", "Redis", None, "CONFIRMED"

    return default_service, None, None, "POTENTIAL"


class ExtendedServiceDiscoveryPlugin(BaseCheckPlugin):
    """
    Performs TCP connect discovery and banner inspection on a fixed port list.

    Strict Preconditions:
      1. Profile == EXTENDED_LAB
      2. Target in admin-configured lab scope
      3. Target ownership verified
      4. ENGINE_EXTENDED_ENABLED is True
    """

    name: str = "extended_service_discovery"
    description: str = (
        "Discovers active TCP services and protocol banners against a fixed port list "
        "exclusively in authorized laboratory scopes."
    )
    category: str = "SERVICE_DISCOVERY"

    async def _execute(self, target: str, client: AuditedNetworkClient) -> CheckObservation:
        host, _ = resolve_target_url(target)

        # ------------------------------------------------------------------
        # Condition 1: ENGINE_EXTENDED_ENABLED flag
        # ------------------------------------------------------------------
        if not getattr(settings, "ENGINE_EXTENDED_ENABLED", True):
            return CheckObservation(
                plugin_name=self.name,
                target=host,
                status="SKIP",
                passed=True,
                confidence="CONFIRMED",
                evidence={"skipped": True, "reason": "ENGINE_EXTENDED_ENABLED setting is disabled"},
                findings=[],
            )

        # ------------------------------------------------------------------
        # Condition 2: Assessment profile must be EXTENDED_LAB
        # ------------------------------------------------------------------
        client_profile = getattr(client, "profile", "BASIC")
        if client_profile != "EXTENDED_LAB":
            return CheckObservation(
                plugin_name=self.name,
                target=host,
                status="SKIP",
                passed=True,
                confidence="CONFIRMED",
                evidence={
                    "skipped": True,
                    "reason": f"Assessment profile '{client_profile}' is not EXTENDED_LAB",
                },
                findings=[],
            )

        # ------------------------------------------------------------------
        # Condition 3: Target must match an admin-configured lab scope
        # ------------------------------------------------------------------
        lab_scopes = client.allowed_lab_scopes or settings.ALLOWED_LAB_SCOPES
        if not matches_lab_scope(host, None, lab_scopes):
            return CheckObservation(
                plugin_name=self.name,
                target=host,
                status="SKIP",
                passed=True,
                confidence="CONFIRMED",
                evidence={
                    "skipped": True,
                    "reason": f"Target host '{host}' does not match an authorized lab scope",
                },
                findings=[],
            )

        # ------------------------------------------------------------------
        # Condition 4: Target ownership must be verified
        # ------------------------------------------------------------------
        is_verified = getattr(client, "ownership_verified", False)
        if not is_verified:
            return CheckObservation(
                plugin_name=self.name,
                target=host,
                status="SKIP",
                passed=True,
                confidence="CONFIRMED",
                evidence={
                    "skipped": True,
                    "reason": f"Target host '{host}' ownership is not verified",
                },
                findings=[],
            )

        # ------------------------------------------------------------------
        # Port Discovery & Banner Reading
        # ------------------------------------------------------------------
        ports_to_probe: List[int] = list(getattr(settings, "ENGINE_EXTENDED_PORTS", list(PORT_SERVICE_MAP.keys())))
        discovered_services: List[Dict[str, Any]] = []
        findings: List[FindingDraft] = []

        for port in ports_to_probe:
            try:
                status, raw_banner = await client.probe_tcp_port(
                    host=host,
                    port=port,
                    timeout=3.0,
                    banner_timeout=1.5,
                )
            except Exception as probe_err:
                logger.debug(f"Port probe {host}:{port} error: {probe_err}")
                status, raw_banner = "CLOSED", None

            if status == "OPEN":
                # Sanitize and truncate raw banner for evidence (max 200 chars)
                sanitized_banner: Optional[str] = None
                if raw_banner:
                    sanitized_banner = re.sub(r"[\x00-\x1f\x7f-\x9f]", " ", raw_banner)[:200].strip()

                service_name, product, version, confidence = parse_banner(port, sanitized_banner)

                service_info = {
                    "port": port,
                    "protocol": "tcp",
                    "status": "OPEN",
                    "name": service_name,
                    "product": product,
                    "version": version,
                    "banner": sanitized_banner,
                    "confidence": confidence,
                }
                discovered_services.append(service_info)

                # Generate finding for exposed administrative or database service
                if port in ADMIN_DB_SERVICES:
                    meta = ADMIN_DB_SERVICES[port]
                    has_banner_confirmation = (confidence == "CONFIRMED")
                    finding_confidence = "CONFIRMED" if has_banner_confirmation else "POTENTIAL"
                    basis_desc = (
                        f"Confirmed by service banner: '{sanitized_banner}'"
                        if has_banner_confirmation
                        else f"Inferred from open TCP port {port} default service association ({meta['name']})"
                    )

                    findings.append(
                        FindingDraft(
                            title=f"Potentially Exposed {meta['type']} Service: {meta['name']} (Port {port}/tcp)",
                            severity=meta["severity"],
                            description=(
                                f"The {meta['type'].lower()} service '{meta['name']}' is accessible on TCP port {port}. "
                                f"{basis_desc}. "
                                "Exposing administrative or database services directly to external or unauthorized "
                                "networks increases attack surface and risk of unauthorized access or exploitation."
                            ),
                            confidence=finding_confidence,
                            cvss_score=meta["cvss"],
                            cwe=meta["cwe"],
                            evidence=service_info,
                            remediation=[
                                f"Restrict access to port {port}/tcp using firewall allowlists or a secure VPN.",
                                f"Ensure '{meta['name']}' requires strong authentication and encryption in transit.",
                                "Bind the service to the loopback interface (127.0.0.1) if remote access is not required.",
                            ],
                        )
                    )

            # Polite pacing between port connect probes (50ms)
            await asyncio.sleep(0.05)

        evidence: Dict[str, Any] = {
            "target": host,
            "profile": client_profile,
            "probed_ports_count": len(ports_to_probe),
            "open_ports_count": len(discovered_services),
            "discovered_services": discovered_services,
        }

        if findings:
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
            findings=[],
        )
