"""
ReconShield Administrative Command Line Interface (CLI).

Commands:
  sync-cves    Synchronizes the local cve_cache table from NVD API 2.0.
               (Strictly isolated administrative command; never run during an assessment).
"""

from __future__ import annotations

import argparse
import asyncio
import os
import sys

from backend.app.db.session import AsyncSessionLocal
from backend.app.services.nvd_sync import sync_cves_from_nvd


async def run_sync_cves(api_key: str | None = None, days_back: int = 14, limit: int = 200) -> None:
    print(f"[*] Starting NVD API 2.0 CVE synchronization (days_back={days_back}, limit={limit})...")
    key = api_key or os.getenv("NVD_API_KEY")
    if key:
        print("[*] Using NVD API Key from environment/options.")
    else:
        print("[!] No NVD API key provided. Using public rate limit (6.0s delay).")

    stats = await sync_cves_from_nvd(
        session_factory=AsyncSessionLocal,
        api_key=key,
        days_back=days_back,
        limit=limit,
    )
    print(f"[+] CVE synchronization complete: {stats['synced']} new, {stats['updated']} updated, {stats['skipped']} skipped.")


def main() -> None:
    parser = argparse.ArgumentParser(description="ReconShield Admin CLI")
    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # sync-cves command
    sync_parser = subparsers.add_parser("sync-cves", help="Synchronize local CVE cache from NVD API 2.0")
    sync_parser.add_argument("--api-key", default=None, help="NVD API 2.0 Key (or set NVD_API_KEY env var)")
    sync_parser.add_argument("--days-back", type=int, default=14, help="Days of CVE updates to pull (default: 14)")
    sync_parser.add_argument("--limit", type=int, default=200, help="Maximum CVEs to retrieve per batch (default: 200)")

    args = parser.parse_args()

    if args.command == "sync-cves":
        asyncio.run(run_sync_cves(api_key=args.api_key, days_back=args.days_back, limit=args.limit))
    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()
