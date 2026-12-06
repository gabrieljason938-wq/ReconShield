"""
Technology Fingerprinting & CPE 2.3 Normalization Engine (Phase P2).

Derives product and version from observed evidence:
  - Server HTTP response headers
  - X-Powered-By HTTP response headers
  - Discovered TCP protocol greeting banners
  - HTML <meta name="generator"> tags
  - Known static asset paths in HTML documents

All products are mapped and normalized to standard CPE 2.3 URIs:
  cpe:2.3:<part>:<vendor>:<product>:<version>:<update>:<edition>:<language>:<sw_edition>:<target_sw>:<target_hw>:<other>
"""

from __future__ import annotations

from dataclasses import dataclass
import html
import re
from typing import Any, Dict, List, Optional

# Known software mapping to canonical NVD CPE 2.3 vendor and product tokens
CPE_DICTIONARY: Dict[str, Dict[str, str]] = {
    "nginx": {"vendor": "f5", "product": "nginx", "part": "a"},
    "apache": {"vendor": "apache", "product": "http_server", "part": "a"},
    "http_server": {"vendor": "apache", "product": "http_server", "part": "a"},
    "openssh": {"vendor": "openbsd", "product": "openssh", "part": "a"},
    "dropbear": {"vendor": "dropbear_ssh_project", "product": "dropbear_ssh", "part": "a"},
    "vsftpd": {"vendor": "vsftpd_project", "product": "vsftpd", "part": "a"},
    "proftpd": {"vendor": "proftpd", "product": "proftpd", "part": "a"},
    "pure-ftpd": {"vendor": "pureftpd", "product": "pure-ftpd", "part": "a"},
    "postfix": {"vendor": "postfix", "product": "postfix", "part": "a"},
    "exim": {"vendor": "exim", "product": "exim", "part": "a"},
    "php": {"vendor": "php", "product": "php", "part": "a"},
    "wordpress": {"vendor": "wordpress", "product": "wordpress", "part": "a"},
    "drupal": {"vendor": "drupal", "product": "drupal", "part": "a"},
    "joomla": {"vendor": "joomla", "product": "joomla\\!", "part": "a"},
    "mysql": {"vendor": "oracle", "product": "mysql", "part": "a"},
    "mariadb": {"vendor": "mariadb", "product": "mariadb", "part": "a"},
    "postgresql": {"vendor": "postgresql", "product": "postgresql", "part": "a"},
    "redis": {"vendor": "redis", "product": "redis", "part": "a"},
    "elasticsearch": {"vendor": "elastic", "product": "elasticsearch", "part": "a"},
    "mongodb": {"vendor": "mongodb", "product": "mongodb", "part": "a"},
    "lighttpd": {"vendor": "lighttpd", "product": "lighttpd", "part": "a"},
}


@dataclass
class FingerprintMatch:
    vendor: str
    product: str
    version: Optional[str]
    cpe23: str
    derivation_source: str
    confidence: str  # "CONFIRMED", "HIGH", "POTENTIAL", "TENTATIVE"


def format_cpe23(vendor: str, product: str, version: Optional[str], part: str = "a") -> str:
    """Formats a canonical CPE 2.3 string."""
    ver_str = version.strip() if version else "*"
    # Sanitize version string for CPE compliance
    ver_clean = re.sub(r"[^\w\.\-\+]", "_", ver_str)
    return f"cpe:2.3:{part}:{vendor}:{product}:{ver_clean}:*:*:*:*:*:*:*"


def normalize_product_to_cpe(
    product_raw: str,
    version_raw: Optional[str] = None,
    derivation_source: str = "unknown",
    confidence: str = "POTENTIAL",
) -> Optional[FingerprintMatch]:
    """Normalizes an extracted product and version to canonical CPE 2.3 format."""
    clean_name = product_raw.lower().strip()
    entry = CPE_DICTIONARY.get(clean_name)
    if not entry:
        # Search substring matching (e.g. Apache/2.4.52 -> apache)
        for k, v in CPE_DICTIONARY.items():
            if k in clean_name:
                entry = v
                break

    if not entry:
        # Generic fallback
        clean_vendor = re.sub(r"[^\w\-]", "_", clean_name)
        clean_prod = clean_vendor
        cpe = format_cpe23(clean_vendor, clean_prod, version_raw)
        return FingerprintMatch(
            vendor=clean_vendor,
            product=clean_prod,
            version=version_raw,
            cpe23=cpe,
            derivation_source=derivation_source,
            confidence=confidence,
        )

    cpe = format_cpe23(entry["vendor"], entry["product"], version_raw, part=entry.get("part", "a"))
    return FingerprintMatch(
        vendor=entry["vendor"],
        product=entry["product"],
        version=version_raw,
        cpe23=cpe,
        derivation_source=derivation_source,
        confidence=confidence,
    )


def extract_fingerprints_from_headers(headers: Dict[str, str]) -> List[FingerprintMatch]:
    """Extracts technology fingerprints from HTTP response headers (Server, X-Powered-By)."""
    matches: List[FingerprintMatch] = []
    headers_lower = {k.lower(): v for k, v in headers.items()}

    # 1. Server header
    server_hdr = headers_lower.get("server")
    if server_hdr:
        # e.g. "nginx/1.24.0", "Apache/2.4.52 (Ubuntu)", "lighttpd/1.4.59"
        for token in server_hdr.split():
            match = re.match(r"^([A-Za-z0-9_\-]+)(?:/([0-9\.]+[a-zA-Z0-9_\-\+]*))?", token)
            if match:
                prod = match.group(1)
                ver = match.group(2)
                fp = normalize_product_to_cpe(
                    prod, ver,
                    derivation_source="header:Server",
                    confidence="POTENTIAL" if ver else "TENTATIVE",
                )
                if fp:
                    matches.append(fp)

    # 2. X-Powered-By header
    xpb = headers_lower.get("x-powered-by")
    if xpb:
        # e.g. "PHP/8.1.2", "Express", "Next.js"
        match = re.match(r"^([A-Za-z0-9_\.\-]+)(?:/([0-9\.]+[a-zA-Z0-9_\-\+]*))?", xpb.strip())
        if match:
            prod = match.group(1)
            ver = match.group(2)
            fp = normalize_product_to_cpe(
                prod, ver,
                derivation_source="header:X-Powered-By",
                confidence="POTENTIAL" if ver else "TENTATIVE",
            )
            if fp:
                matches.append(fp)

    return matches


def extract_fingerprints_from_html(html_text: str) -> List[FingerprintMatch]:
    """Extracts technology fingerprints from HTML body (meta generator and asset paths)."""
    matches: List[FingerprintMatch] = []
    if not html_text:
        return matches

    clean_html = html.unescape(html_text[:16384])  # Analyze first 16KB

    # 1. Generator meta tag
    # e.g. <meta name="generator" content="WordPress 6.2.2" />
    gen_match = re.search(
        r'<meta\s+[^>]*name=["\']generator["\'][^>]*content=["\']([^"\']+)["\']',
        clean_html,
        re.IGNORECASE,
    )
    if not gen_match:
        gen_match = re.search(
            r'<meta\s+[^>]*content=["\']([^"\']+)["\'][^>]*name=["\']generator["\']',
            clean_html,
            re.IGNORECASE,
        )

    if gen_match:
        content = gen_match.group(1).strip()
        # Parse product and version from generator
        m = re.match(r"^([A-Za-z0-9_\-]+)(?:\s+([0-9\.]+[a-zA-Z0-9_\-\+]*))?", content)
        if m:
            prod = m.group(1)
            ver = m.group(2)
            fp = normalize_product_to_cpe(
                prod, ver,
                derivation_source="meta:generator",
                confidence="POTENTIAL" if ver else "TENTATIVE",
            )
            if fp:
                matches.append(fp)

    # 2. Known static asset paths
    if "/wp-content/" in clean_html or "/wp-includes/" in clean_html:
        fp = normalize_product_to_cpe("wordpress", None, derivation_source="html:asset_path", confidence="TENTATIVE")
        if fp and not any(m.product == "wordpress" for m in matches):
            matches.append(fp)

    if "/sites/default/files/" in clean_html or "/sites/all/" in clean_html:
        fp = normalize_product_to_cpe("drupal", None, derivation_source="html:asset_path", confidence="TENTATIVE")
        if fp and not any(m.product == "drupal" for m in matches):
            matches.append(fp)

    if "/_next/static/" in clean_html:
        fp = normalize_product_to_cpe("nextjs", None, derivation_source="html:asset_path", confidence="TENTATIVE")
        if fp and not any(m.product == "nextjs" for m in matches):
            matches.append(fp)

    return matches


def extract_fingerprints_from_services(discovered_services: List[Dict[str, Any]]) -> List[FingerprintMatch]:
    """Extracts technology fingerprints from discovered TCP services and protocol banners."""
    matches: List[FingerprintMatch] = []
    for svc in discovered_services:
        product = svc.get("product") or svc.get("name")
        version = svc.get("version")
        if product:
            fp = normalize_product_to_cpe(
                product,
                version,
                derivation_source=f"service:{svc.get('port')}",
                confidence=svc.get("confidence", "POTENTIAL"),
            )
            if fp:
                matches.append(fp)
    return matches
