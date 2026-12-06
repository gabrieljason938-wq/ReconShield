"""
Utility functions and helpers for the ReconShield assessment platform.
"""

from urllib.parse import urlparse


def extract_domain_from_url(url: str) -> str:
    """Extracts and normalizes the lowercase hostname/domain from a target URL."""
    if not url:
        return ""
    if not url.startswith(("http://", "https://")):
        url = f"https://{url}"
    parsed = urlparse(url)
    hostname = parsed.hostname or ""
    return hostname.lower().strip()
