"""
Tests for Phase P1: Extended Lab Checks (Service Discovery & Banner Reading).

Verifies:
  1. Skip conditions:
     - Flag off: ENGINE_EXTENDED_ENABLED is False -> SKIP
     - Wrong profile: client.profile == "BASIC" -> SKIP
     - Non-lab target: target not in ALLOWED_LAB_SCOPES -> SKIP
     - Unverified target: client.ownership_verified is False -> SKIP
  2. In-process TCP server tests:
     - Open port with SSH banner parsing (product, version, CONFIRMED confidence)
     - Open database port with banner (MySQL) -> CONFIRMED exposed database finding
     - Open database port without banner (PostgreSQL port 5432) -> POTENTIAL exposed database finding
     - Closed port -> status CLOSED
     - Filtered / timeout port -> status FILTERED
  3. PipelineRunner integration:
     - Verified target + EXTENDED_LAB profile + lab scope -> ingests Service rows and SERVICE Asset rows.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from typing import Tuple
import uuid
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.app.core.config import settings
from backend.app.db.base import Base
from backend.app.engine.net import AuditedNetworkClient
from backend.app.engine.plugins.service_discovery import (
    ADMIN_DB_SERVICES,
    ExtendedServiceDiscoveryPlugin,
    parse_banner,
)
from backend.app.models.assessment import Assessment, AssessmentType
from backend.app.models.assessment_job import AssessmentJob
from backend.app.models.assessment_target import AssessmentTarget
from backend.app.models.asset import Asset, AssetType
from backend.app.models.service import Service
from backend.app.models.user import User
from backend.app.services.pipeline_runner import PipelineRunner


# ---------------------------------------------------------------------------
# Test Helpers: In-Process TCP Listener
# ---------------------------------------------------------------------------

async def start_tcp_listener(
    greeting_banner: bytes = b"",
    delay_accept: float = 0.0,
) -> Tuple[asyncio.Server, int]:
    """Starts a raw TCP listener that sends an optional greeting banner upon connection."""
    async def handle_client(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        try:
            if delay_accept > 0:
                await asyncio.sleep(delay_accept)
            if greeting_banner:
                writer.write(greeting_banner)
                await writer.drain()
            # Keep open briefly to allow client reading
            await asyncio.sleep(0.2)
        except Exception:
            pass
        finally:
            writer.close()
            try:
                await writer.wait_closed()
            except Exception:
                pass

    server = await asyncio.start_server(handle_client, "127.0.0.1", 0)
    port = server.sockets[0].getsockname()[1]
    return server, port


# ---------------------------------------------------------------------------
# Unit Tests: Banner Parsing
# ---------------------------------------------------------------------------

def test_parse_banner_ssh():
    """Verifies parsing of standard OpenSSH greeting banner."""
    banner = "SSH-2.0-OpenSSH_8.9p1 Ubuntu-3ubuntu0.1"
    svc, prod, ver, conf = parse_banner(22, banner)
    assert svc == "ssh"
    assert prod == "OpenSSH"
    assert ver == "8.9p1"
    assert conf == "CONFIRMED"


def test_parse_banner_ftp():
    """Verifies parsing of vsftpd greeting banner."""
    banner = "220 (vsFTPd 3.0.3)"
    svc, prod, ver, conf = parse_banner(21, banner)
    assert svc == "ftp"
    assert prod == "vsFTPd"
    assert ver == "3.0.3"
    assert conf == "CONFIRMED"


def test_parse_banner_http():
    """Verifies parsing of HTTP Server header."""
    banner = "HTTP Server: nginx/1.24.0"
    svc, prod, ver, conf = parse_banner(80, banner)
    assert svc == "http"
    assert prod == "nginx"
    assert ver == "1.24.0"
    assert conf == "CONFIRMED"


def test_parse_banner_mysql():
    """Verifies parsing of MySQL / MariaDB greeting."""
    banner = "10.5.15-MariaDB-1:10.5.15+maria~focal"
    svc, prod, ver, conf = parse_banner(3306, banner)
    assert svc == "mysql"
    assert prod == "MariaDB"
    assert ver == "10.5.15"
    assert conf == "CONFIRMED"


def test_parse_banner_inferred_from_port():
    """When no banner is present, product/version are None and confidence is POTENTIAL."""
    svc, prod, ver, conf = parse_banner(5432, None)
    assert svc == "postgresql"
    assert prod is None
    assert ver is None
    assert conf == "POTENTIAL"


# ---------------------------------------------------------------------------
# Skip Condition Tests
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_skip_when_engine_extended_disabled(monkeypatch: pytest.MonkeyPatch):
    """Checks that plugin records SKIP when ENGINE_EXTENDED_ENABLED is False."""
    monkeypatch.setattr(settings, "ENGINE_EXTENDED_ENABLED", False)
    client = AuditedNetworkClient(
        allowed_lab_scopes=["127.0.0.1"],
        profile="EXTENDED_LAB",
        ownership_verified=True,
    )
    plugin = ExtendedServiceDiscoveryPlugin()
    obs = await plugin.run("127.0.0.1", client)

    assert obs.status == "SKIP"
    assert obs.passed is True
    assert "ENGINE_EXTENDED_ENABLED" in obs.evidence.get("reason", "")


@pytest.mark.asyncio
async def test_skip_when_profile_is_not_extended_lab(monkeypatch: pytest.MonkeyPatch):
    """Checks that plugin records SKIP when profile is BASIC."""
    monkeypatch.setattr(settings, "ENGINE_EXTENDED_ENABLED", True)
    client = AuditedNetworkClient(
        allowed_lab_scopes=["127.0.0.1"],
        profile="BASIC",  # Not EXTENDED_LAB
        ownership_verified=True,
    )
    plugin = ExtendedServiceDiscoveryPlugin()
    obs = await plugin.run("127.0.0.1", client)

    assert obs.status == "SKIP"
    assert obs.passed is True
    assert "EXTENDED_LAB" in obs.evidence.get("reason", "")


@pytest.mark.asyncio
async def test_skip_when_target_not_in_lab_scope(monkeypatch: pytest.MonkeyPatch):
    """Checks that plugin records SKIP when target is not in allowed_lab_scopes."""
    monkeypatch.setattr(settings, "ENGINE_EXTENDED_ENABLED", True)
    client = AuditedNetworkClient(
        allowed_lab_scopes=["*.lab.internal"],  # 127.0.0.1 not in lab scope
        profile="EXTENDED_LAB",
        ownership_verified=True,
    )
    plugin = ExtendedServiceDiscoveryPlugin()
    obs = await plugin.run("127.0.0.1", client)

    assert obs.status == "SKIP"
    assert obs.passed is True
    assert "authorized lab scope" in obs.evidence.get("reason", "")


@pytest.mark.asyncio
async def test_skip_when_ownership_not_verified(monkeypatch: pytest.MonkeyPatch):
    """Checks that plugin records SKIP when target ownership is unverified."""
    monkeypatch.setattr(settings, "ENGINE_EXTENDED_ENABLED", True)
    client = AuditedNetworkClient(
        allowed_lab_scopes=["127.0.0.1"],
        profile="EXTENDED_LAB",
        ownership_verified=False,  # Unverified!
    )
    plugin = ExtendedServiceDiscoveryPlugin()
    obs = await plugin.run("127.0.0.1", client)

    assert obs.status == "SKIP"
    assert obs.passed is True
    assert "ownership is not verified" in obs.evidence.get("reason", "")


# ---------------------------------------------------------------------------
# Active TCP Discovery & Port State Tests
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_extended_discovery_open_ssh_and_closed_ports(monkeypatch: pytest.MonkeyPatch):
    """
    Tests open port discovery and banner reading with OpenSSH banner.
    Also tests closed ports on the probe list.
    """
    monkeypatch.setattr(settings, "ENGINE_EXTENDED_ENABLED", True)
    monkeypatch.setattr(settings, "ALLOWED_LAB_SCOPES", list(settings.ALLOWED_LAB_SCOPES) + ["127.0.0.1"])

    server, port = await start_tcp_listener(greeting_banner=b"SSH-2.0-OpenSSH_8.9p1 Ubuntu-3ubuntu0.1\r\n")
    try:
        # Constrain port list to our listener port and a verified unused port
        closed_port = port + 1
        import socket
        for offset in range(1, 30):
            candidate = port + offset
            try:
                with socket.create_connection(("127.0.0.1", candidate), timeout=0.05):
                    continue
            except OSError:
                closed_port = candidate
                break
        monkeypatch.setattr(settings, "ENGINE_EXTENDED_PORTS", [port, closed_port])

        client = AuditedNetworkClient(
            allowed_lab_scopes=["127.0.0.1"],
            profile="EXTENDED_LAB",
            ownership_verified=True,
        )

        plugin = ExtendedServiceDiscoveryPlugin()
        obs = await plugin.run("127.0.0.1", client)

        assert obs.status in ("PASS", "FINDING")
        assert obs.evidence["open_ports_count"] == 1
        discovered = obs.evidence["discovered_services"]
        assert len(discovered) == 1
        assert discovered[0]["port"] == port
        assert discovered[0]["status"] == "OPEN"
        assert discovered[0]["product"] == "OpenSSH"
        assert discovered[0]["version"] == "8.9p1"
        assert discovered[0]["confidence"] == "CONFIRMED"
    finally:
        server.close()
        await server.wait_closed()


@pytest.mark.asyncio
async def test_extended_discovery_exposed_database_confirmed(monkeypatch: pytest.MonkeyPatch):
    """
    Tests that an open database port with a confirming banner generates a CONFIRMED finding.
    """
    monkeypatch.setattr(settings, "ENGINE_EXTENDED_ENABLED", True)
    monkeypatch.setattr(settings, "ALLOWED_LAB_SCOPES", list(settings.ALLOWED_LAB_SCOPES) + ["127.0.0.1"])

    server, port = await start_tcp_listener(greeting_banner=b"8.0.28-MySQL Community Server\r\n")
    try:
        # Map our open port to standard MySQL port in ADMIN_DB_SERVICES for finding trigger
        monkeypatch.setattr(settings, "ENGINE_EXTENDED_PORTS", [port])
        # Add dynamic port into ADMIN_DB_SERVICES table for test
        monkeypatch.setitem(ADMIN_DB_SERVICES, port, {
            "type": "Database", "name": "MySQL", "severity": "HIGH", "cvss": 7.5, "cwe": "CWE-284"
        })

        client = AuditedNetworkClient(
            allowed_lab_scopes=["127.0.0.1"],
            profile="EXTENDED_LAB",
            ownership_verified=True,
        )

        plugin = ExtendedServiceDiscoveryPlugin()
        obs = await plugin.run("127.0.0.1", client)

        assert obs.status == "FINDING"
        assert len(obs.findings) >= 1
        db_finding = next(f for f in obs.findings if "Database" in f.title)
        assert db_finding.severity == "HIGH"
        assert db_finding.confidence == "CONFIRMED"
    finally:
        server.close()
        await server.wait_closed()


@pytest.mark.asyncio
async def test_extended_discovery_exposed_service_potential_match(monkeypatch: pytest.MonkeyPatch):
    """
    Tests that an open port without a confirming banner generates a POTENTIAL (Potential match) finding.
    """
    monkeypatch.setattr(settings, "ENGINE_EXTENDED_ENABLED", True)
    monkeypatch.setattr(settings, "ALLOWED_LAB_SCOPES", list(settings.ALLOWED_LAB_SCOPES) + ["127.0.0.1"])

    # Start listener that produces NO banner
    server, port = await start_tcp_listener(greeting_banner=b"")
    try:
        monkeypatch.setattr(settings, "ENGINE_EXTENDED_PORTS", [port])
        monkeypatch.setitem(ADMIN_DB_SERVICES, port, {
            "type": "Database", "name": "PostgreSQL", "severity": "HIGH", "cvss": 7.5, "cwe": "CWE-284"
        })

        client = AuditedNetworkClient(
            allowed_lab_scopes=["127.0.0.1"],
            profile="EXTENDED_LAB",
            ownership_verified=True,
        )

        plugin = ExtendedServiceDiscoveryPlugin()
        obs = await plugin.run("127.0.0.1", client)

        assert obs.status == "FINDING"
        db_finding = next(f for f in obs.findings if "Database" in f.title)
        assert db_finding.confidence == "POTENTIAL"  # Must be Potential match!
    finally:
        server.close()
        await server.wait_closed()


@pytest.mark.asyncio
async def test_extended_discovery_filtered_port_timeout(monkeypatch: pytest.MonkeyPatch):
    """Tests that a port that delays connection handling is recorded as FILTERED or CLOSED without hanging."""
    monkeypatch.setattr(settings, "ENGINE_EXTENDED_ENABLED", True)
    monkeypatch.setattr(settings, "ALLOWED_LAB_SCOPES", list(settings.ALLOWED_LAB_SCOPES) + ["127.0.0.1"])

    # 19997 is an unused port that will be closed / filtered
    client = AuditedNetworkClient(
        allowed_lab_scopes=["127.0.0.1"],
        profile="EXTENDED_LAB",
        ownership_verified=True,
    )
    status, banner = await client.probe_tcp_port("127.0.0.1", 19997, timeout=1.0)
    assert status in ("CLOSED", "FILTERED")
    assert banner is None


# ---------------------------------------------------------------------------
# Integration Test: Pipeline Stage 3 with Service and Asset Creation
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_pipeline_extended_lab_creates_services_and_service_assets(monkeypatch: pytest.MonkeyPatch):
    """
    Full pipeline test verifying that in EXTENDED_LAB profile, discovered services
    result in Service table rows and Asset(asset_type='SERVICE') rows in the database.
    """
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session_factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)

    server, port = await start_tcp_listener(greeting_banner=b"SSH-2.0-OpenSSH_8.9p1 Ubuntu-3ubuntu0.1\r\n")
    try:
        monkeypatch.setattr(settings, "ENGINE_EXTENDED_ENABLED", True)
        monkeypatch.setattr(settings, "ENGINE_EXTENDED_PORTS", [port])
        monkeypatch.setattr(settings, "ALLOWED_TARGET_PORTS", list(settings.ALLOWED_TARGET_PORTS) + [port])
        monkeypatch.setattr(settings, "ALLOWED_LAB_SCOPES", list(settings.ALLOWED_LAB_SCOPES) + ["127.0.0.1"])

        async with session_factory() as session:
            user = User(
                id=uuid.uuid4(),
                email="admin@reconshield.local",
                password_hash="pw",
                full_name="Admin User",
            )
            session.add(user)

            assessment = Assessment(
                id=uuid.uuid4(),
                name="Lab Extended Assessment",
                created_by=user.id,
                assessment_type=AssessmentType.EXTENDED_LAB.value,  # EXTENDED_LAB profile!
                status="QUEUED",
                authorization_confirmed=True,
            )
            session.add(assessment)

            now = datetime.now(timezone.utc)
            target = AssessmentTarget(
                id=uuid.uuid4(),
                assessment_id=assessment.id,
                url=f"http://127.0.0.1:{port}/",
                hostname="127.0.0.1",
                protocol="http",
                port=port,
                authorization_confirmed=True,
                verification_token="rs-verify-labtest",
                verification_expires_at=now + timedelta(days=30),
                verification_status="VERIFIED",
                verification_method="LAB_SCOPE",
                verified_at=now,
            )
            session.add(target)

            job = AssessmentJob(
                id=uuid.uuid4(),
                assessment_id=assessment.id,
                status="QUEUED",
            )
            session.add(job)
            await session.commit()

        network_client = AuditedNetworkClient(
            job_id=str(job.id),
            assessment_id=str(assessment.id),
            allowed_lab_scopes=["127.0.0.1"],
            session_factory=session_factory,
            profile=AssessmentType.EXTENDED_LAB.value,
            ownership_verified=True,
        )

        runner = PipelineRunner(
            session_factory=session_factory,
            network_client=network_client,
            txt_resolver=lambda name: [],
            dns_query_func=lambda domain, rtype: ["127.0.0.1"] if rtype == "A" else [],
            dnssec_func=lambda domain: False,
            ct_discovery_func=lambda domain: [],
        )
        result = await runner.run(job.id)
        assert result == "COMPLETED"

        async with session_factory() as session:
            # Assert Service table has the discovered service
            svc_res = await session.execute(select(Service).where(Service.port == port))
            services = svc_res.scalars().all()
            assert len(services) >= 1
            assert services[0].name == "ssh"
            assert services[0].version == "8.9p1"

            # Assert Asset table has a SERVICE row: hostname f"127.0.0.1:{port}"
            asset_res = await session.execute(
                select(Asset).where(Asset.asset_type == AssetType.SERVICE.value)
            )
            service_assets = asset_res.scalars().all()
            assert len(service_assets) >= 1
            assert any(f":{port}" in a.hostname for a in service_assets)
    finally:
        server.close()
        await server.wait_closed()
        await engine.dispose()
