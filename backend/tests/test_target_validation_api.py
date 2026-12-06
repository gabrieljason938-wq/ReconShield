import pytest
from httpx import AsyncClient

from backend.app.db.session import AsyncSessionLocal
from backend.app.repositories.scope_repository import ScopeRepository
from backend.app.services.target_validation import PinnedTarget, TargetValidator


@pytest.mark.asyncio
async def test_api_ssrf_blocking_endpoints(client: AsyncClient, assessor_headers: dict):
    # Dotted quad loopback
    res_loopback = await client.post(
        "/assessments",
        headers=assessor_headers,
        json={"targetUrl": "http://127.0.0.1/", "profile": "standard", "authorized": True},
    )
    assert res_loopback.status_code == 422
    assert res_loopback.json()["code"] == "VALIDATION_ERROR"
    assert "targetUrl" in str(res_loopback.json()["fieldErrors"])

    # Cloud metadata IP
    res_meta = await client.post(
        "/assessments",
        headers=assessor_headers,
        json={"targetUrl": "http://169.254.169.254/latest/meta-data/", "profile": "standard", "authorized": True},
    )
    assert res_meta.status_code == 422
    assert res_meta.json()["code"] == "VALIDATION_ERROR"

    # Bracketed IPv6 loopback
    res_ipv6 = await client.post(
        "/assessments",
        headers=assessor_headers,
        json={"targetUrl": "http://[::1]/", "profile": "standard", "authorized": True},
    )
    assert res_ipv6.status_code == 422

    # Hexadecimal IP trick
    res_hex = await client.post(
        "/assessments",
        headers=assessor_headers,
        json={"targetUrl": "http://0x7f000001/", "profile": "standard", "authorized": True},
    )
    assert res_hex.status_code == 422

    # Decimal integer IP trick
    res_dec = await client.post(
        "/assessments",
        headers=assessor_headers,
        json={"targetUrl": "http://2130706433/", "profile": "standard", "authorized": True},
    )
    assert res_dec.status_code == 422

    # Userinfo in URL
    res_userinfo = await client.post(
        "/assessments",
        headers=assessor_headers,
        json={"targetUrl": "http://admin:secret@demo.example.com/", "profile": "standard", "authorized": True},
    )
    assert res_userinfo.status_code == 422
    assert "user credentials" in str(res_userinfo.json()).lower()

    # Non-http scheme
    res_ftp = await client.post(
        "/assessments",
        headers=assessor_headers,
        json={"targetUrl": "ftp://demo.example.com/", "profile": "standard", "authorized": True},
    )
    assert res_ftp.status_code == 422

    # Port outside allowlist (port 22 SSH)
    res_port = await client.post(
        "/assessments",
        headers=assessor_headers,
        json={"targetUrl": "https://demo.example.com:22/", "profile": "standard", "authorized": True},
    )
    assert res_port.status_code == 422
    assert "allowlist" in str(res_port.json()).lower()


@pytest.mark.asyncio
async def test_scope_validation_and_database_persistence(setup_test_db):
    from backend.app.repositories.user_repository import UserRepository

    async with AsyncSessionLocal() as session:
        user = await UserRepository.get_by_email(session, "jason.rivera@acmesecurity.io")
        assert user is not None

        # 1. Target with verified scope
        pinned = PinnedTarget(
            original_url="https://demo.example.com",
            normalized_url="https://demo.example.com/",
            scheme="https",
            hostname="demo.example.com",
            port=443,
            path="/",
            resolved_ips=["93.184.216.34"],
            is_lab_scope=False,
        )

        # Attestation True -> passes and returns scope ID
        validated = await TargetValidator.validate_scope(
            session=session,
            user=user,
            pinned_target=pinned,
            authorized_attestation=True,
        )
        assert validated.approved_scope_id is not None
        assert validated.scope_token is not None

        # 2. Lab-scope exception persists to assessment_scopes
        pinned_lab = PinnedTarget(
            original_url="http://internal-test.lab.local",
            normalized_url="http://internal-test.lab.local/",
            scheme="http",
            hostname="internal-test.lab.local",
            port=80,
            path="/",
            resolved_ips=["10.10.10.5"],
            is_lab_scope=True,
        )

        validated_lab = await TargetValidator.validate_scope(
            session=session,
            user=user,
            pinned_target=pinned_lab,
            authorized_attestation=True,
        )
        assert validated_lab.approved_scope_id is not None

        # Verify persisted in database
        saved_scope = await ScopeRepository.get_by_domain(session, "internal-test.lab.local")
        assert saved_scope is not None
        assert saved_scope.verification_status == "VERIFIED"
