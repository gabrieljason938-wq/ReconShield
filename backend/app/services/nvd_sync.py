"""
NVD API 2.0 & CISA KEV Synchronization Service (Phase P2).

Strict Isolation Contract:
  This module is invoked EXCLUSIVELY by the offline administrative CLI command
  (`python -m app.cli sync-cves`).
  The assessment pipeline NEVER calls NVD and NEVER imports this module.
  The engine reads solely from the local cve_cache table during assessment runs.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
import logging
import os
from typing import Any, Dict, Optional, Tuple
import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from backend.app.models.cve_cache import CVECache

logger = logging.getLogger("reconshield.services.nvd_sync")

NVD_API_BASE_URL = "https://services.nvd.nist.gov/rest/json/cves/2.0"
CISA_KEV_FEED_URL = "https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json"


async def fetch_cisa_kev_cve_ids(client: httpx.AsyncClient) -> set[str]:
    """Fetches the official CISA Known Exploited Vulnerabilities (KEV) catalog."""
    kev_ids: set[str] = set()
    try:
        resp = await client.get(CISA_KEV_FEED_URL, timeout=15.0)
        if resp.status_code == 200:
            data = resp.json()
            for vuln in data.get("vulnerabilities", []):
                cve_id = vuln.get("cveID")
                if cve_id:
                    kev_ids.add(cve_id.strip().upper())
            logger.info(f"Fetched {len(kev_ids)} CISA KEV entries.")
    except Exception as exc:
        logger.warning(f"Could not fetch CISA KEV catalog (non-fatal): {exc}")
    return kev_ids


def parse_cpe_vendor_product(cpe_str: str) -> Tuple[Optional[str], Optional[str]]:
    """Extracts (vendor, product) from a CPE 2.3 or 2.2 string."""
    # cpe:2.3:a:vendor:product:version:...
    if cpe_str.startswith("cpe:2.3:"):
        parts = cpe_str.split(":")
        if len(parts) >= 5:
            return parts[3], parts[4]
    elif cpe_str.startswith("cpe:/"):
        parts = cpe_str.split(":")
        if len(parts) >= 4:
            return parts[2], parts[3]
    return None, None


async def sync_cves_from_nvd(
    session_factory: async_sessionmaker[AsyncSession],
    api_key: Optional[str] = None,
    days_back: int = 14,
    limit: int = 200,
    client: Optional[httpx.AsyncClient] = None,
) -> Dict[str, int]:
    """
    Synchronizes CVE records from the NVD API 2.0 into the local cve_cache table.
    Enforces rate limits: 0.6s delay with API key, 6.0s delay without API key,
    with exponential backoff on HTTP 429/503.
    """
    stats = {"synced": 0, "updated": 0, "skipped": 0}
    actual_api_key = api_key or os.getenv("NVD_API_KEY")

    headers: Dict[str, str] = {
        "User-Agent": "ReconShield-Vulnerability-Sync/1.0",
        "Accept": "application/json",
    }
    if actual_api_key:
        headers["apiKey"] = actual_api_key.strip()
        request_delay = 0.65
    else:
        request_delay = 6.0

    now = datetime.now(timezone.utc)
    start_date = now - timedelta(days=days_back)
    start_str = start_date.strftime("%Y-%m-%dT%H:%M:%S.000Z")
    end_str = now.strftime("%Y-%m-%dT%H:%M:%S.000Z")

    params: dict[str, str | int] = {
        "lastModStartDate": start_str,
        "lastModEndDate": end_str,
        "resultsPerPage": min(limit, 200),
    }

    own_client = False
    if client is None:
        client = httpx.AsyncClient(timeout=30.0, headers=headers)
        own_client = True

    try:
        # 1. Fetch CISA KEV catalog for cross-referencing
        cisa_kev_ids = await fetch_cisa_kev_cve_ids(client)

        # 2. Query NVD API with retry / backoff
        url = NVD_API_BASE_URL
        max_retries = 3
        response_data: Optional[Dict[str, Any]] = None

        for attempt in range(max_retries):
            try:
                resp = await client.get(url, params=params)
                if resp.status_code == 200:
                    response_data = resp.json()
                    break
                elif resp.status_code in (429, 503):
                    backoff = (2 ** attempt) * (5.0 if not actual_api_key else 2.0)
                    logger.warning(f"NVD API returned {resp.status_code}. Backing off for {backoff:.1f}s...")
                    await asyncio.sleep(backoff)
                else:
                    logger.error(f"NVD API error HTTP {resp.status_code}: {resp.text[:200]}")
                    break
            except Exception as req_err:
                logger.warning(f"NVD API request failed on attempt {attempt + 1}: {req_err}")
                await asyncio.sleep(2.0 * (attempt + 1))

        if not response_data:
            logger.warning("No data retrieved from NVD API. Synchronization stopped.")
            return stats

        vulnerabilities = response_data.get("vulnerabilities", [])
        snapshot_time = datetime.now(timezone.utc)

        # 3. Ingest into local cve_cache table
        async with session_factory() as session:
            for item in vulnerabilities:
                cve_dict = item.get("cve", {})
                cve_id = cve_dict.get("id")
                if not cve_id:
                    continue

                # Parse descriptions
                desc_text = "No description provided."
                for desc in cve_dict.get("descriptions", []):
                    if desc.get("lang") == "en":
                        desc_text = desc.get("value", desc_text)
                        break

                # Parse CVSS score and severity
                cvss_score: Optional[float] = None
                severity = "MEDIUM"
                metrics = cve_dict.get("metrics", {})
                for cvss_key in ("cvssMetricV31", "cvssMetricV30", "cvssMetricV2"):
                    metric_list = metrics.get(cvss_key, [])
                    if metric_list:
                        cvss_data = metric_list[0].get("cvssData", {})
                        cvss_score = cvss_data.get("baseScore")
                        severity = cvss_data.get("baseSeverity", severity).upper()
                        break

                # Parse configurations for CPE matches
                configurations = cve_dict.get("configurations", [])
                for config in configurations:
                    nodes = config.get("nodes", [])
                    for node in nodes:
                        for cpe_match in node.get("cpeMatch", []):
                            criteria = cpe_match.get("criteria", "")
                            vendor, product = parse_cpe_vendor_product(criteria)
                            if not vendor or not product:
                                continue

                            start_inc = cpe_match.get("versionStartIncluding")
                            start_exc = cpe_match.get("versionStartExcluding")
                            end_inc = cpe_match.get("versionEndIncluding")
                            end_exc = cpe_match.get("versionEndExcluding")

                            # Check if record already exists
                            stmt = select(CVECache).where(
                                CVECache.cve_id == cve_id,
                                CVECache.vendor == vendor,
                                CVECache.product == product,
                            )
                            res = await session.execute(stmt)
                            existing = res.scalar_one_or_none()

                            is_kev = cve_id.upper() in cisa_kev_ids

                            if existing:
                                existing.description = desc_text
                                existing.cvss_score = cvss_score
                                existing.severity = severity
                                existing.version_start_including = start_inc
                                existing.version_start_excluding = start_exc
                                existing.version_end_including = end_inc
                                existing.version_end_excluding = end_exc
                                existing.is_cisa_kev = is_kev
                                existing.data_snapshot_date = snapshot_time
                                stats["updated"] += 1
                            else:
                                new_entry = CVECache(
                                    cve_id=cve_id,
                                    vendor=vendor,
                                    product=product,
                                    cpe_prefix=criteria,
                                    version_start_including=start_inc,
                                    version_start_excluding=start_exc,
                                    version_end_including=end_inc,
                                    version_end_excluding=end_exc,
                                    description=desc_text,
                                    cvss_score=cvss_score,
                                    severity=severity,
                                    is_cisa_kev=is_kev,
                                    data_snapshot_date=snapshot_time,
                                )
                                session.add(new_entry)
                                stats["synced"] += 1

            await session.commit()

        # Respect NVD delay
        await asyncio.sleep(request_delay)
    finally:
        if own_client:
            await client.aclose()

    logger.info(f"NVD sync complete: {stats['synced']} new, {stats['updated']} updated.")
    return stats
