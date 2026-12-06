import pytest
from httpx import AsyncClient
from sqlalchemy import select
from backend.app.models.audit_log import AuditLog
from backend.tests.conftest import TestSessionLocal


@pytest.mark.asyncio
async def test_audit_log_recorded_on_assessment_creation(
    client: AsyncClient, assessor_headers: dict
):
    response = await client.post(
        "/assessments",
        headers=assessor_headers,
        json={
            "targetUrl": "https://api.example.com",
            "profile": "standard",
            "authorized": True,
            "notes": "Audit logging test",
        },
    )
    assert response.status_code == 201

    async with TestSessionLocal() as session:
        result = await session.execute(
            select(AuditLog)
            .where(AuditLog.action == "CREATE_ASSESSMENT")
            .order_by(AuditLog.timestamp.desc())
        )
        log = result.scalars().first()
        assert log is not None
        assert log.user_email == "jason.rivera@acmesecurity.io"
        assert log.status == "success"
        assert log.details["targetUrl"] == "https://api.example.com"


@pytest.mark.asyncio
async def test_audit_log_recorded_on_out_of_scope_rejection(
    client: AsyncClient, assessor_headers: dict
):
    response = await client.post(
        "/assessments",
        headers=assessor_headers,
        json={
            "targetUrl": "https://unauthorized-external-domain.net",
            "profile": "standard",
            "authorized": True,
        },
    )
    assert response.status_code == 403

    async with TestSessionLocal() as session:
        result = await session.execute(
            select(AuditLog)
            .where(AuditLog.action == "ASSESSMENT_OUT_OF_SCOPE_REJECTED")
            .order_by(AuditLog.timestamp.desc())
        )
        log = result.scalars().first()
        assert log is not None
        assert log.status == "denied"
        assert log.user_email == "jason.rivera@acmesecurity.io"
