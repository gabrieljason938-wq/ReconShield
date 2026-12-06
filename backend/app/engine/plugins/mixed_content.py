from datetime import datetime, timezone
from html.parser import HTMLParser
import logging
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlsplit

from backend.app.engine.net import AuditedNetworkClient
from backend.app.engine.plugins.base import (
    BaseCheckPlugin,
    CheckObservation,
    FindingDraft,
    extract_target_host,
)

logger = logging.getLogger("reconshield.engine.plugins.mixed_content")

ACTIVE_MIXED_CONTENT_TAGS = {"script", "link", "iframe", "object", "embed"}
PASSIVE_MIXED_CONTENT_TAGS = {"img", "audio", "video", "source"}


class MixedContentHTMLParser(HTMLParser):
    """
    Parses HTML to identify plain http:// subresource references within an HTTPS document.
    Categorizes resources as active (scripts, stylesheets, iframes) or passive (images, audio, video).
    """

    def __init__(self) -> None:
        super().__init__()
        self.mixed_resources: List[Dict[str, str]] = []

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        tag_lower = tag.lower()
        attr_dict = {k.lower(): (v or "") for k, v in attrs}

        for attr in ("src", "href", "data", "action"):
            val = attr_dict.get(attr, "").strip()
            if val.lower().startswith("http://"):
                is_active = tag_lower in ACTIVE_MIXED_CONTENT_TAGS
                self.mixed_resources.append(
                    {
                        "tag": tag_lower,
                        "attribute": attr,
                        "url": val,
                        "category": "active" if is_active else "passive",
                    }
                )


class MixedContentPlugin(BaseCheckPlugin):
    """
    Inspects the main HTML response over HTTPS for insecure cleartext (http://) resource references.
    Differentiates active mixed content (blocked by browsers, high severity) and passive mixed content.
    """

    name: str = "mixed_content_indicator"
    description: str = "Scans HTTPS main HTML response for plain HTTP (http://) subresource references."
    category: str = "CONTENT_SECURITY"

    async def _execute(self, target: str, client: AuditedNetworkClient) -> CheckObservation:
        clean_target = target.strip()
        if clean_target.startswith("https://"):
            https_url = clean_target
            host = urlsplit(clean_target).hostname or clean_target
        elif clean_target.startswith("http://"):
            parsed = urlsplit(clean_target)
            host = parsed.hostname or clean_target
            port = parsed.port
            https_url = f"https://{host}:{port}/" if port and port != 80 else f"https://{host}/"
        else:
            host = extract_target_host(clean_target)
            https_url = f"https://{host}/"

        resp = await client.get(https_url, follow_redirects=True, timeout=10.0)
        content_type = resp.headers.get("content-type", "").lower()

        # Check if response is HTML
        is_html = (
            "text/html" in content_type
            or "<!doctype html" in resp.text[:200].lower()
            or "<html" in resp.text[:200].lower()
        )

        now_iso = datetime.now(timezone.utc).isoformat()

        if not is_html:
            return CheckObservation(
                plugin_name=self.name,
                target=host,
                status="SKIP",
                passed=True,
                confidence="CONFIRMED",
                evidence={
                    "url": str(resp.url),
                    "content_type": content_type,
                    "reason": "Target response is non-HTML content; mixed content parsing skipped.",
                    "timestamp": now_iso,
                },
                findings=[],
            )

        parser = MixedContentHTMLParser()
        try:
            parser.feed(resp.text)
        except Exception as parse_err:
            logger.debug(f"HTML parsing fallback: {parse_err}")

        mixed = parser.mixed_resources
        active_items = [m for m in mixed if m["category"] == "active"]
        passive_items = [m for m in mixed if m["category"] == "passive"]

        evidence: Dict[str, Any] = {
            "url": str(resp.url),
            "total_mixed_resources": len(mixed),
            "active_count": len(active_items),
            "passive_count": len(passive_items),
            "resources": mixed[:25],
            "timestamp": now_iso,
        }

        findings: List[FindingDraft] = []

        if active_items:
            findings.append(
                FindingDraft(
                    title="Active Mixed Content in HTML Response",
                    severity="HIGH",
                    description=(
                        f"Found {len(active_items)} active subresource(s) loaded over insecure HTTP on HTTPS page '{resp.url}'. "
                        "Active mixed content (scripts, stylesheets, frames) is blocked by modern browsers and can be exploited "
                        "by network attackers to execute arbitrary code or hijack user sessions."
                    ),
                    confidence="CONFIRMED",
                    cvss_score=7.4,
                    evidence=evidence,
                    cwe="CWE-311",
                    remediation=[
                        "Update all script, link, and iframe URLs to use relative paths or explicit https:// schemes.",
                        "Implement Content-Security-Policy with 'upgrade-insecure-requests' or 'block-all-mixed-content'.",
                    ],
                )
            )

        if passive_items and not active_items:
            findings.append(
                FindingDraft(
                    title="Passive Mixed Content in HTML Response",
                    severity="MEDIUM",
                    description=(
                        f"Found {len(passive_items)} passive subresource(s) (images, media) loaded over insecure HTTP on HTTPS page '{resp.url}'. "
                        "Passive mixed content degrades page security indicators and allows attackers to eavesdrop on or replace media."
                    ),
                    confidence="CONFIRMED",
                    cvss_score=5.3,
                    evidence=evidence,
                    cwe="CWE-311",
                    remediation=[
                        "Update image and media resource URLs to use https://.",
                        "Add 'upgrade-insecure-requests' directive to Content-Security-Policy header.",
                    ],
                )
            )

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
