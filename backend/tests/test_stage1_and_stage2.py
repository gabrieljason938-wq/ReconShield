import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock
import pytest
from httpx import AsyncClient, Response
from sqlalchemy import select

from backend.app.core.config import settings
from backend.app.models.assessment import Assessment
from backend.app.models.assessment_job import AssessmentJob
from backend.app.models.assessment_scope import AssessmentScope
from backend.app.models.assessment_step import AssessmentStep
from backend.app.models.assessment_target import AssessmentTarget
from backend.app.models.asset import Asset
from backend.app.models.user import User
from backend.app.services.pipeline_runner import PipelineRunner
from backend.tests.conftest import TestSessionLocal


@pytest.mark.asyncio
async def test_stage1_verification_success_dns_txt():
    """
    Stage 1 Verification: DNS TXT proof.
    Target proves ownership by hosting matching token in _reconshield-verify.<host> TXT record.
    """
    token = "rs-verify-dnsproof1234567890abcdef"
    async with TestSessionLocal() as session:
        admin_user = (await session.execute(select(User).where(User.email == "admin@reconshield.io"))).scalars().first()
        assessment_id = f"a-{uuid.uuid4().hex[:8]}"
        assessment = Assessment(
            id=assessment_id,
            name="DNS TXT Verification Test",
            status="QUEUED",
            authorization_confirmed=True,
            created_by=admin_user.id if admin_user else None,
        )
        target = AssessmentTarget(
            assessment=assessment,
            url="https://app.verified-by-dns.com",
            hostname="app.verified-by-dns.com",
            protocol="https",
            port=443,
            authorization_confirmed=True,
            verification_token=token,
            verification_status="UNVERIFIED",
            verification_expires_at=datetime.now(timezone.utc) + timedelta(days=30),
        )
        job = AssessmentJob(
            assessment=assessment,
            status="QUEUED",
            attempts=0,
            queued_at=datetime.now(timezone.utc),
        )
        session.add_all([assessment, target, job])
        await session.commit()
        job_id = job.id

    def mock_txt_resolver(qname: str):
        if qname == "_reconshield-verify.app.verified-by-dns.com":
            return [token]
        return []

    runner = PipelineRunner(
        session_factory=TestSessionLocal,
        txt_resolver=mock_txt_resolver,
    )
    result = await runner.run(job_id)
    assert result == "COMPLETED"

    async with TestSessionLocal() as session:
        t = (await session.execute(select(AssessmentTarget).where(AssessmentTarget.hostname == "app.verified-by-dns.com"))).scalars().first()
        assert t is not None
        assert t.verification_status == "VERIFIED"
        assert t.verification_method == "DNS_TXT"
        assert t.verified_at is not None

        steps = (await session.execute(select(AssessmentStep).where(AssessmentStep.assessment_id == assessment_id))).scalars().all()
        step0 = next(s for s in steps if s.order_index == 0)
        assert step0.state == "completed"
        assert "DNS_TXT" in (step0.message or "")


@pytest.mark.asyncio
async def test_stage1_verification_success_http_well_known():
    """
    Stage 1 Verification: HTTP well-known file proof.
    Target proves ownership by serving token at /.well-known/reconshield-verification.txt via AuditedNetworkClient.
    """
    token = "rs-verify-httpproof1234567890abcdef"
    async with TestSessionLocal() as session:
        admin_user = (await session.execute(select(User).where(User.email == "admin@reconshield.io"))).scalars().first()
        assessment_id = f"a-{uuid.uuid4().hex[:8]}"
        assessment = Assessment(
            id=assessment_id,
            name="HTTP Well-Known Verification Test",
            status="QUEUED",
            authorization_confirmed=True,
            created_by=admin_user.id if admin_user else None,
        )
        target = AssessmentTarget(
            assessment=assessment,
            url="https://web.verified-by-http.com",
            hostname="web.verified-by-http.com",
            protocol="https",
            port=443,
            authorization_confirmed=True,
            verification_token=token,
            verification_status="UNVERIFIED",
            verification_expires_at=datetime.now(timezone.utc) + timedelta(days=30),
        )
        job = AssessmentJob(
            assessment=assessment,
            status="QUEUED",
            attempts=0,
            queued_at=datetime.now(timezone.utc),
        )
        session.add_all([assessment, target, job])
        await session.commit()
        job_id = job.id

    # Mock audited network client returning 200 with the token
    mock_net = MagicMock()
    mock_net.get = AsyncMock(return_value=Response(status_code=200, text=f"prefix\n{token}\nsuffix"))

    runner = PipelineRunner(
        session_factory=TestSessionLocal,
        txt_resolver=lambda _: [],
        network_client=mock_net,
    )
    result = await runner.run(job_id)
    assert result == "COMPLETED"

    async with TestSessionLocal() as session:
        t = (await session.execute(select(AssessmentTarget).where(AssessmentTarget.hostname == "web.verified-by-http.com"))).scalars().first()
        assert t is not None
        assert t.verification_status == "VERIFIED"
        assert t.verification_method == "HTTP_WELL_KNOWN"


@pytest.mark.asyncio
async def test_stage1_verification_failure_explains_challenge_and_skips_later_stages():
    """
    Stage 1 Verification Failure:
    When verification fails, assessment fails immediately at Stage 1.
    Clear explanation of challenge is saved on the step and assessment error.
    Subsequent pipeline stages (2, 3, 4, 5) are transitioned to 'skipped'.
    """
    token = "rs-verify-unverified999"
    async with TestSessionLocal() as session:
        assessor = (await session.execute(select(User).where(User.email == "jason.rivera@acmesecurity.io"))).scalars().first()
        assessment_id = f"a-{uuid.uuid4().hex[:8]}"
        assessment = Assessment(
            id=assessment_id,
            name="Unverified Target Assessment",
            status="QUEUED",
            authorization_confirmed=True,
            created_by=assessor.id if assessor else None,
        )
        target = AssessmentTarget(
            assessment=assessment,
            url="https://unverified.target-domain.org",
            hostname="unverified.target-domain.org",
            protocol="https",
            port=443,
            authorization_confirmed=True,
            verification_token=token,
            verification_status="UNVERIFIED",
            verification_expires_at=datetime.now(timezone.utc) + timedelta(days=30),
        )
        job = AssessmentJob(
            assessment=assessment,
            status="QUEUED",
            attempts=0,
            queued_at=datetime.now(timezone.utc),
        )
        session.add_all([assessment, target, job])
        await session.commit()
        job_id = job.id

    mock_net = MagicMock()
    mock_net.get = AsyncMock(return_value=Response(status_code=404, text="Not Found"))

    runner = PipelineRunner(
        session_factory=TestSessionLocal,
        txt_resolver=lambda _: [],
        network_client=mock_net,
    )
    result = await runner.run(job_id)
    assert result == "FAILED"

    async with TestSessionLocal() as session:
        a = await session.get(Assessment, assessment_id)
        assert a is not None
        assert a.status == "FAILED"
        assert "_reconshield-verify.unverified.target-domain.org" in (a.error_message or "")
        assert "/.well-known/reconshield-verification.txt" in (a.error_message or "")

        # Check step states: step 0 is failed with explanation, steps 1-4 are skipped
        steps = (await session.execute(select(AssessmentStep).where(AssessmentStep.assessment_id == assessment_id).order_index_asc() if hasattr(AssessmentStep, "order_index_asc") else select(AssessmentStep).where(AssessmentStep.assessment_id == assessment_id).order_by(AssessmentStep.order_index.asc()))).scalars().all()
        assert len(steps) == 5
        assert steps[0].state == "failed"
        assert "_reconshield-verify" in (steps[0].message or "")
        for s in steps[1:]:
            assert s.state == "skipped"


@pytest.mark.asyncio
async def test_stage1_verification_token_expiry():
    """
    Stage 1 Verification Token Expiry:
    Tokens past TTL (30 days) are marked EXPIRED and fail Stage 1.
    """
    expired_time = datetime.now(timezone.utc) - timedelta(days=1)
    async with TestSessionLocal() as session:
        admin_user = (await session.execute(select(User).where(User.email == "admin@reconshield.io"))).scalars().first()
        assessment_id = f"a-{uuid.uuid4().hex[:8]}"
        assessment = Assessment(
            id=assessment_id,
            name="Expired Token Test",
            status="QUEUED",
            authorization_confirmed=True,
            created_by=admin_user.id if admin_user else None,
        )
        target = AssessmentTarget(
            assessment=assessment,
            url="https://expired-token.example.com",
            hostname="expired-token.example.com",
            protocol="https",
            port=443,
            authorization_confirmed=True,
            verification_token="rs-verify-expired123",
            verification_status="UNVERIFIED",
            verification_expires_at=expired_time,
        )
        job = AssessmentJob(
            assessment=assessment,
            status="QUEUED",
            attempts=0,
            queued_at=datetime.now(timezone.utc),
        )
        session.add_all([assessment, target, job])
        await session.commit()
        job_id = job.id

    runner = PipelineRunner(session_factory=TestSessionLocal)
    result = await runner.run(job_id)
    assert result == "FAILED"

    async with TestSessionLocal() as session:
        t = (await session.execute(select(AssessmentTarget).where(AssessmentTarget.hostname == "expired-token.example.com"))).scalars().first()
        assert t is not None
        assert t.verification_status == "EXPIRED"


@pytest.mark.asyncio
async def test_stage1_verification_token_mismatch():
    """
    Stage 1 Verification Token Mismatch:
    When published TXT record contains a mismatching token, verification fails.
    """
    async with TestSessionLocal() as session:
        assessor = (await session.execute(select(User).where(User.email == "jason.rivera@acmesecurity.io"))).scalars().first()
        assessment_id = f"a-{uuid.uuid4().hex[:8]}"
        assessment = Assessment(
            id=assessment_id,
            name="Token Mismatch Test",
            status="QUEUED",
            authorization_confirmed=True,
            created_by=assessor.id if assessor else None,
        )
        target = AssessmentTarget(
            assessment=assessment,
            url="https://mismatch.target.org",
            hostname="mismatch.target.org",
            protocol="https",
            port=443,
            authorization_confirmed=True,
            verification_token="rs-verify-expected-correct",
            verification_status="UNVERIFIED",
            verification_expires_at=datetime.now(timezone.utc) + timedelta(days=30),
        )
        job = AssessmentJob(
            assessment=assessment,
            status="QUEUED",
            attempts=0,
            queued_at=datetime.now(timezone.utc),
        )
        session.add_all([assessment, target, job])
        await session.commit()
        job_id = job.id

    # Returns a completely different token
    runner = PipelineRunner(
        session_factory=TestSessionLocal,
        txt_resolver=lambda _: ["rs-verify-wrong-token-value-here"],
        network_client=MagicMock(get=AsyncMock(return_value=Response(status_code=404, text=""))),
    )
    result = await runner.run(job_id)
    assert result == "FAILED"


@pytest.mark.asyncio
async def test_stage1_admin_configured_lab_scope_bypass():
    """
    Stage 1 Lab Scope Bypass:
    Lab-scope targets in ALLOWED_LAB_SCOPES count as verified when configured by an admin.
    """
    async with TestSessionLocal() as session:
        admin_user = (await session.execute(select(User).where(User.email == "admin@reconshield.io"))).scalars().first()
        assert admin_user is not None

        # Add lab scope pattern to verified scopes created by admin
        lab_scope = AssessmentScope(
            pattern="lab-target.reconshield.io",
            owner="Lab Environment",
            created_by=admin_user.id,
            verification_status="VERIFIED",
            scope_token="SCP-LAB-ADMIN-VERIFIED",
        )
        session.add(lab_scope)

        assessment_id = f"a-{uuid.uuid4().hex[:8]}"
        assessment = Assessment(
            id=assessment_id,
            name="Admin Lab Scope Test",
            status="QUEUED",
            authorization_confirmed=True,
            created_by=admin_user.id,
        )
        target = AssessmentTarget(
            assessment=assessment,
            url="https://lab-target.reconshield.io",
            hostname="lab-target.reconshield.io",
            protocol="https",
            port=443,
            authorization_confirmed=True,
            verification_token="rs-verify-labtoken",
            verification_status="UNVERIFIED",
            verification_expires_at=datetime.now(timezone.utc) + timedelta(days=30),
        )
        job = AssessmentJob(
            assessment=assessment,
            status="QUEUED",
            attempts=0,
            queued_at=datetime.now(timezone.utc),
        )
        session.add_all([assessment, target, job])
        await session.commit()
        job_id = job.id

    # No TXT and no HTTP file hosted
    runner = PipelineRunner(
        session_factory=TestSessionLocal,
        txt_resolver=lambda _: [],
        network_client=MagicMock(get=AsyncMock(return_value=Response(status_code=404, text=""))),
    )
    result = await runner.run(job_id)
    assert result == "COMPLETED"

    async with TestSessionLocal() as session:
        t = (await session.execute(select(AssessmentTarget).where(AssessmentTarget.hostname == "lab-target.reconshield.io"))).scalars().first()
        assert t is not None
        assert t.verification_status == "VERIFIED"
        assert t.verification_method == "LAB_SCOPE"


@pytest.mark.asyncio
async def test_stage2_dns_collection_and_assets_created():
    """
    Stage 2: Permitted Domain and DNS Information Collection.
    Queries A, AAAA, MX, TXT, CAA, SPF, DMARC, DNSSEC.
    Creates DOMAIN and SUBDOMAIN Asset records with is_in_scope=True.
    """
    token = "rs-verify-dnsstage2test"
    async with TestSessionLocal() as session:
        admin_user = (await session.execute(select(User).where(User.email == "admin@reconshield.io"))).scalars().first()
        assessment_id = f"a-{uuid.uuid4().hex[:8]}"
        assessment = Assessment(
            id=assessment_id,
            name="DNS Collection Stage 2 Test",
            status="QUEUED",
            authorization_confirmed=True,
            created_by=admin_user.id if admin_user else None,
        )
        target = AssessmentTarget(
            assessment=assessment,
            url="https://api.tested-domain.org",
            hostname="api.tested-domain.org",
            protocol="https",
            port=443,
            authorization_confirmed=True,
            verification_token=token,
            verification_status="VERIFIED",
            verification_method="DNS_TXT",
            verified_at=datetime.now(timezone.utc),
            verification_expires_at=datetime.now(timezone.utc) + timedelta(days=30),
        )
        job = AssessmentJob(
            assessment=assessment,
            status="QUEUED",
            attempts=0,
            queued_at=datetime.now(timezone.utc),
        )
        session.add_all([assessment, target, job])
        await session.commit()
        job_id = job.id

    def mock_dns_query(qname: str, rdtype: str):
        if qname == "api.tested-domain.org":
            if rdtype == "A":
                return ["198.51.100.25"]
            elif rdtype == "AAAA":
                return ["2001:db8::25"]
            elif rdtype == "MX":
                return ["10 mail.tested-domain.org."]
            elif rdtype == "TXT":
                return ["v=spf1 include:_spf.tested-domain.org ~all"]
        elif qname == "_dmarc.api.tested-domain.org":
            if rdtype == "TXT":
                return ["v=DMARC1; p=reject; rua=mailto:dmarc@tested-domain.org"]
        elif qname == "_reconshield-verify.api.tested-domain.org":
            return [token]
        return []

    runner = PipelineRunner(
        session_factory=TestSessionLocal,
        txt_resolver=lambda _: [token],
        dns_query_func=mock_dns_query,
        dnssec_func=lambda _: True,
    )
    result = await runner.run(job_id)
    assert result == "COMPLETED"

    async with TestSessionLocal() as session:
        # 1. Apex domain asset created
        apex_asset = (await session.execute(select(Asset).where(Asset.hostname == "tested-domain.org"))).scalars().first()
        assert apex_asset is not None
        assert apex_asset.asset_type == "DOMAIN"
        assert apex_asset.is_in_scope is True
        assert apex_asset.scope == "in_scope"

        # 2. Target subdomain asset created with resolved IP
        sub_asset = (await session.execute(select(Asset).where(Asset.hostname == "api.tested-domain.org"))).scalars().first()
        assert sub_asset is not None
        assert sub_asset.asset_type == "SUBDOMAIN"
        assert sub_asset.is_in_scope is True
        assert sub_asset.scope == "in_scope"
        assert sub_asset.ip_address == "198.51.100.25"

        # 3. Honest Step message recorded
        steps = (await session.execute(select(AssessmentStep).where(AssessmentStep.assessment_id == assessment_id).order_by(AssessmentStep.order_index.asc()))).scalars().all()
        step1 = next(s for s in steps if s.order_index == 1)
        assert step1.state == "completed"
        assert "1 A" in (step1.message or "")
        assert "SPF=yes" in (step1.message or "")
        assert "DMARC=yes" in (step1.message or "")
        assert "DNSSEC=yes" in (step1.message or "")


@pytest.mark.asyncio
async def test_stage2_passive_cert_transparency_discovery_and_out_of_scope_handling(monkeypatch):
    """
    Stage 2 Passive Certificate Transparency:
    Discovered subdomains outside approved scope are stored with is_in_scope=False (scope_status='requires_authorization').
    Out-of-scope discovered names are left untouched and NEVER probed.
    """
    monkeypatch.setattr(settings, "ENABLE_CERT_TRANSPARENCY_DISCOVERY", True)
    token = "rs-verify-ctdiscoverytest"

    async with TestSessionLocal() as session:
        admin_user = (await session.execute(select(User).where(User.email == "admin@reconshield.io"))).scalars().first()
        assessment_id = f"a-{uuid.uuid4().hex[:8]}"
        assessment = Assessment(
            id=assessment_id,
            name="CT Discovery Scope Handling Test",
            status="QUEUED",
            authorization_confirmed=True,
            created_by=admin_user.id if admin_user else None,
        )
        target = AssessmentTarget(
            assessment=assessment,
            url="https://approved.company.com",
            hostname="approved.company.com",
            protocol="https",
            port=443,
            authorization_confirmed=True,
            verification_token=token,
            verification_status="VERIFIED",
            verification_method="DNS_TXT",
            verified_at=datetime.now(timezone.utc),
            verification_expires_at=datetime.now(timezone.utc) + timedelta(days=30),
        )
        job = AssessmentJob(
            assessment=assessment,
            status="QUEUED",
            attempts=0,
            queued_at=datetime.now(timezone.utc),
        )
        session.add_all([assessment, target, job])
        await session.commit()
        job_id = job.id

    def mock_ct_discovery(apex: str):
        # Discovers the target, plus an unapproved host
        return ["approved.company.com", "unauthorized-partner.company.com"]

    probed_hosts = []

    def mock_dns_query(qname: str, rdtype: str):
        probed_hosts.append(qname)
        if qname == "_reconshield-verify.approved.company.com":
            return [token]
        return ["198.51.100.50"] if rdtype == "A" else []

    runner = PipelineRunner(
        session_factory=TestSessionLocal,
        txt_resolver=lambda _: [token],
        dns_query_func=mock_dns_query,
        ct_discovery_func=mock_ct_discovery,
    )
    result = await runner.run(job_id)
    assert result == "COMPLETED"

    async with TestSessionLocal() as session:
        # Check out-of-scope asset created with is_in_scope=False
        out_scope_asset = (await session.execute(select(Asset).where(Asset.hostname == "unauthorized-partner.company.com"))).scalars().first()
        assert out_scope_asset is not None
        assert out_scope_asset.is_in_scope is False
        assert out_scope_asset.scope == "requires_authorization"

        # Verify that out-of-scope host was NEVER probed
        assert "unauthorized-partner.company.com" not in probed_hosts


@pytest.mark.asyncio
async def test_target_verification_api_endpoints(client: AsyncClient, assessor_headers: dict, viewer_headers: dict):
    """
    API Endpoints for Target Ownership Verification:
    - POST /targets/{id}/verification (create/refresh challenge)
    - GET /targets/{id}/verification (status and instructions)
    - POST /targets/{id}/verification/check (execute verification)
    - RBAC enforcement (Viewers cannot create or trigger verification)
    """
    # 1. Create a draft assessment and target
    create_resp = await client.post(
        "/assessments",
        headers=assessor_headers,
        json={
            "targetUrl": "https://api.example.com",
            "profile": "standard",
            "authorized": True,
            "notes": "Testing verification API",
        },
    )
    assert create_resp.status_code == 201

    # Retrieve target ID from database for this assessment
    async with TestSessionLocal() as session:
        t_row = (await session.execute(select(AssessmentTarget).where(AssessmentTarget.hostname == "api.example.com"))).scalars().first()
        assert t_row is not None
        target_id = str(t_row.id)

    # 2. GET verification challenge status
    status_resp = await client.get(f"/targets/{target_id}/verification", headers=assessor_headers)
    assert status_resp.status_code == 200
    body = status_resp.json()["data"]
    assert body["hostname"] == "api.example.com"
    assert body["token"].startswith("rs-verify-")
    assert body["dnsRecord"] == "_reconshield-verify.api.example.com"
    assert "/.well-known/reconshield-verification.txt" in body["httpUrl"]

    # 3. POST /targets/{id}/verification/check
    check_resp = await client.post(f"/targets/{target_id}/verification/check", headers=assessor_headers)
    assert check_resp.status_code == 200
    check_data = check_resp.json()["data"]
    assert "status" in check_data
    assert check_data["status"] == "VERIFIED"

    # 4. POST /targets/{id}/verification (refreshes challenge with new token)
    old_token = body["token"]
    refresh_resp = await client.post(f"/targets/{target_id}/verification", headers=assessor_headers)
    assert refresh_resp.status_code == 201
    new_body = refresh_resp.json()["data"]
    assert new_body["token"] != old_token
    assert new_body["status"] == "UNVERIFIED"

    # 5. RBAC check: Viewers cannot create or check challenges
    viewer_create_resp = await client.post(f"/targets/{target_id}/verification", headers=viewer_headers)
    assert viewer_create_resp.status_code == 403

    viewer_check_resp = await client.post(f"/targets/{target_id}/verification/check", headers=viewer_headers)
    assert viewer_check_resp.status_code == 403


@pytest.mark.asyncio
async def test_stage1_verification_candidate_scope_token_success():
    """
    Verifies that when target.verification_token was generated randomly, but target.scope_definition
    or an authorized AssessmentScope contains an rs-verify token,
    HTTP .well-known verification recognizes the candidate token, updates target.verification_token,
    and successfully transitions to VERIFIED with HTTP_WELL_KNOWN method.
    """
    configured_scope_token = "rs-verify-testscope0001"
    random_initial_token = "rs-verify-initial0002"

    async with TestSessionLocal() as session:
        admin_user = (await session.execute(select(User).where(User.email == "admin@reconshield.io"))).scalars().first()
        assessment_id = f"a-{uuid.uuid4().hex[:8]}"
        assessment = Assessment(
            id=assessment_id,
            name="Candidate Scope Token Test",
            status="QUEUED",
            authorization_confirmed=True,
            created_by=admin_user.id if admin_user else None,
        )
        target = AssessmentTarget(
            assessment=assessment,
            url="https://candidate-app.example.com",
            hostname="candidate-app.example.com",
            protocol="https",
            port=443,
            authorization_confirmed=True,
            scope_definition=configured_scope_token,
            verification_token=random_initial_token,
            verification_status="UNVERIFIED",
            verification_expires_at=datetime.now(timezone.utc) + timedelta(days=30),
        )
        job = AssessmentJob(
            assessment=assessment,
            status="QUEUED",
            attempts=0,
            queued_at=datetime.now(timezone.utc),
        )
        session.add_all([assessment, target, job])
        await session.commit()
        job_id = job.id

    # Mock HTTP client returning the hosted file containing the candidate token
    mock_net = MagicMock()
    mock_net.get = AsyncMock(return_value=Response(status_code=200, text=f"{configured_scope_token}\n"))

    runner = PipelineRunner(
        session_factory=TestSessionLocal,
        txt_resolver=lambda _: [],
        network_client=mock_net,
    )
    result = await runner.run(job_id)
    assert result == "COMPLETED"

    async with TestSessionLocal() as session:
        t = (await session.execute(select(AssessmentTarget).where(AssessmentTarget.hostname == "candidate-app.example.com"))).scalars().first()
        assert t is not None
        assert t.verification_status == "VERIFIED"
        assert t.verification_method == "HTTP_WELL_KNOWN"
        assert t.verification_token == configured_scope_token

