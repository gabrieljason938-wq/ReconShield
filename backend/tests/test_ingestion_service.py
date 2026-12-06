"""Tests for the engine results ingestion service and deduplication contracts.

These tests use test-only fixtures (clearly marked as TEST_FIXTURE_*) and run exclusively
against the isolated test database to verify deduplication and persistence behavior.
"""

import pytest
from sqlalchemy import func, select
from backend.app.models.asset import Asset
from backend.app.models.finding import Finding
from backend.app.services.ingestion_service import (
    DiscoveredAssetInput,
    DiscoveredFindingInput,
    DiscoveredReferenceInput,
    DiscoveredServiceInput,
    IngestionService,
)
from backend.tests.conftest import TestSessionLocal

# ── TEST-ONLY FIXTURES (Never inserted into production database) ───────────────

TEST_FIXTURE_ASSET_1 = DiscoveredAssetInput(
    hostname="scanner-test.target.internal",
    asset_type="HOST",
    ip_address="192.168.100.50",
    risk_score=75,
    is_in_scope=True,
    services=[
        DiscoveredServiceInput(
            name="OpenSSH",
            port=22,
            protocol="tcp",
            version="8.9p1",
            banner="SSH-2.0-OpenSSH_8.9p1 Ubuntu-3ubuntu0.6",
        ),
        DiscoveredServiceInput(
            name="nginx",
            port=443,
            protocol="tcp",
            version="1.24.0",
            banner="nginx/1.24.0",
        ),
    ],
)

TEST_FIXTURE_FINDING_1 = DiscoveredFindingInput(
    title="OpenSSH Deprecated Terrapin Attack Susceptibility",
    severity="HIGH",
    description="The OpenSSH server negotiates vulnerable chacha20-poly1305@openssh.com cipher combinations.",
    status="OPEN",
    confidence="CONFIRMED",
    cvss_score=7.4,
    evidence="Protocol handshake: chacha20-poly1305 negotiated with strict KEX absent.",
    target_hostname="scanner-test.target.internal",
    service_port=22,
    service_protocol="tcp",
    references=[
        DiscoveredReferenceInput(
            cve_id="CVE-2023-48795",
            reference_url="https://nvd.nist.gov/vuln/detail/CVE-2023-48795",
            affected_versions="< 9.6p1",
        )
    ],
    remediation_notes="Upgrade OpenSSH to version 9.6p1 or apply vendor backport disabling weak packet sequencing.",
)


@pytest.mark.asyncio
async def test_engine_ingestion_contract_and_deduplication():
    test_assessment_id = "a-001"

    async with TestSessionLocal() as session:
        # Phase 1: Initial Ingestion of engine results
        result1 = await IngestionService.ingest_engine_results(
            session=session,
            assessment_id=test_assessment_id,
            assets=[TEST_FIXTURE_ASSET_1],
            findings=[TEST_FIXTURE_FINDING_1],
        )
        await session.commit()

        assert result1.assets_created == 1
        assert result1.assets_updated == 0
        assert result1.services_created == 2
        assert result1.findings_created == 1
        assert result1.findings_deduplicated == 0
        assert len(result1.asset_ids) == 1
        assert len(result1.finding_ids) == 1

        # Check DB counts for this test target
        asset_count_1 = (
            await session.execute(
                select(func.count(Asset.id)).where(
                    Asset.hostname == "scanner-test.target.internal"
                )
            )
        ).scalar_one()
        assert asset_count_1 == 1

        finding_count_1 = (
            await session.execute(
                select(func.count(Finding.id)).where(
                    Finding.title == "OpenSSH Deprecated Terrapin Attack Susceptibility"
                )
            )
        ).scalar_one()
        assert finding_count_1 == 1

        # Phase 2: Duplicate Ingestion (e.g. re-scanning the same assessment target)
        # Update IP and evidence to confirm fields update without duplicate rows created
        updated_asset = DiscoveredAssetInput(
            hostname="scanner-test.target.internal",
            asset_type="HOST",
            ip_address="192.168.100.51",  # Changed IP
            risk_score=80,  # Elevated risk
            is_in_scope=True,
            services=[
                DiscoveredServiceInput(
                    name="OpenSSH",
                    port=22,
                    protocol="tcp",
                    version="8.9p1",
                    banner="SSH-2.0-OpenSSH_8.9p1 (Re-verified)",
                ),
            ],
        )

        updated_finding = DiscoveredFindingInput(
            title="OpenSSH Deprecated Terrapin Attack Susceptibility",  # Same title
            severity="HIGH",
            cvss_score=7.4,
            evidence="Re-verified handshake confirming strict KEX missing.",
            target_hostname="scanner-test.target.internal",
            service_port=22,
            service_protocol="tcp",
        )

        result2 = await IngestionService.ingest_engine_results(
            session=session,
            assessment_id=test_assessment_id,
            assets=[updated_asset],
            findings=[updated_finding],
        )
        await session.commit()

        # Deduplication checks:
        assert result2.assets_created == 0
        assert result2.assets_updated == 1
        assert result2.services_created == 0
        assert result2.services_updated == 1
        assert result2.findings_created == 0
        assert result2.findings_deduplicated == 1
        assert result2.findings_updated == 1

        # Confirm DB still has exactly 1 asset and 1 finding (NO duplicates inserted)
        asset_count_2 = (
            await session.execute(
                select(func.count(Asset.id)).where(
                    Asset.hostname == "scanner-test.target.internal"
                )
            )
        ).scalar_one()
        assert asset_count_2 == 1

        finding_count_2 = (
            await session.execute(
                select(func.count(Finding.id)).where(
                    Finding.title == "OpenSSH Deprecated Terrapin Attack Susceptibility"
                )
            )
        ).scalar_one()
        assert finding_count_2 == 1

        # Verify updated values on the deduplicated record
        stmt = select(Finding).where(
            Finding.title == "OpenSSH Deprecated Terrapin Attack Susceptibility"
        )
        persisted_finding = (await session.execute(stmt)).scalars().first()
        assert "Re-verified handshake" in persisted_finding.evidence
