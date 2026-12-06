import pytest
from httpx import AsyncClient
from sqlalchemy import delete, select
from backend.app.models.audit_log import AuditLog
from backend.app.models.finding import Finding
from backend.app.models.notification import Notification
from backend.app.models.remediation import Remediation
from backend.app.models.vulnerability_reference import VulnerabilityReference
from backend.tests.conftest import TestSessionLocal


@pytest.mark.asyncio
async def test_list_findings_paginated(client: AsyncClient, assessor_headers: dict):
    response = await client.get("/findings?page=1&pageSize=3", headers=assessor_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["isMock"] is False
    assert body["page"] == 1
    assert body["pageSize"] == 3
    assert len(body["data"]) == 3
    assert body["total"] >= 5
    assert body["hasNextPage"] is True
    assert "severity" in body["data"][0]
    assert "status" in body["data"][0]
    assert "verification" in body["data"][0]


@pytest.mark.asyncio
async def test_list_findings_filter_by_severity(client: AsyncClient, assessor_headers: dict):
    response = await client.get("/findings?severity=critical", headers=assessor_headers)
    assert response.status_code == 200
    body = response.json()
    assert len(body["data"]) > 0
    assert all(f["severity"] == "critical" for f in body["data"])


@pytest.mark.asyncio
async def test_list_findings_filter_by_status(client: AsyncClient, assessor_headers: dict):
    response = await client.get("/findings?status=open", headers=assessor_headers)
    assert response.status_code == 200
    body = response.json()
    assert all(f["status"] == "open" for f in body["data"])


@pytest.mark.asyncio
async def test_list_findings_filter_by_assessment(client: AsyncClient, assessor_headers: dict):
    response = await client.get("/findings?assessmentId=a-001", headers=assessor_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["total"] >= 1
    assert all(f["assessmentId"] == "a-001" for f in body["data"])


@pytest.mark.asyncio
async def test_list_findings_filter_by_asset(client: AsyncClient, assessor_headers: dict):
    response = await client.get("/findings?assetId=ast-001", headers=assessor_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["total"] >= 1
    assert all(f["assetId"] == "ast-001" for f in body["data"])


@pytest.mark.asyncio
async def test_list_findings_search(client: AsyncClient, assessor_headers: dict):
    # Search by CVE
    response = await client.get("/findings?search=CVE-2023-44487", headers=assessor_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["total"] >= 1
    assert any("HTTP/2" in f["title"] for f in body["data"])

    # Search by title keyword
    res_title = await client.get("/findings?search=Rapid Reset", headers=assessor_headers)
    assert res_title.status_code == 200
    assert res_title.json()["total"] >= 1


@pytest.mark.asyncio
async def test_list_findings_sorting_by_severity(client: AsyncClient, assessor_headers: dict):
    # Sort severity desc -> CRITICAL should be first
    response = await client.get("/findings?sortBy=severity&sortDir=desc", headers=assessor_headers)
    assert response.status_code == 200
    items = response.json()["data"]
    severities = [f["severity"] for f in items]
    sev_rank = {"critical": 5, "high": 4, "medium": 3, "low": 2, "informational": 1}
    ranks = [sev_rank.get(s, 0) for s in severities]
    # Check non-ascending order (ranks are sorted descending)
    assert ranks == sorted(ranks, reverse=True)


@pytest.mark.asyncio
async def test_list_findings_sorting_by_date(client: AsyncClient, assessor_headers: dict):
    response = await client.get("/findings?sortBy=date&sortDir=desc", headers=assessor_headers)
    assert response.status_code == 200
    items = response.json()["data"]
    dates = [f["detectedAt"] for f in items]
    assert dates == sorted(dates, reverse=True)


@pytest.mark.asyncio
async def test_list_findings_sorting_by_risk(client: AsyncClient, assessor_headers: dict):
    response = await client.get("/findings?sortBy=cvss&sortDir=desc", headers=assessor_headers)
    assert response.status_code == 200
    items = response.json()["data"]
    scores = [f["cvss"] for f in items if f["cvss"] is not None]
    assert scores == sorted(scores, reverse=True)


@pytest.mark.asyncio
async def test_get_finding_by_id_full_details(client: AsyncClient, assessor_headers: dict):
    response = await client.get("/findings/f-001", headers=assessor_headers)
    assert response.status_code == 200
    body = response.json()
    finding = body["data"]

    assert finding["id"] == "f-001"
    assert "HTTP/2 Rapid Reset" in finding["title"]
    assert finding["cve"] == "CVE-2023-44487"
    assert finding["cvss"] == 8.8
    # Verification and confidence
    assert finding["verification"] == "confirmed"
    assert finding["confidence"] == "CONFIRMED"
    # Evidence and impact
    assert finding["evidence"] is not None
    assert finding["impact"] is not None
    # Recommendation and remediation
    assert finding["recommendation"] is not None
    assert len(finding["remediation"]) > 0
    # Linked vulnerability references
    assert "vulnerabilityReferences" in finding
    assert len(finding["vulnerabilityReferences"]) > 0
    first_ref = finding["vulnerabilityReferences"][0]
    assert first_ref["referenceUrl"] is not None
    assert first_ref["cveId"] == "CVE-2023-44487"


@pytest.mark.asyncio
async def test_update_finding_patch_and_status_route(client: AsyncClient, assessor_headers: dict):
    # Test PATCH /findings/{id}
    res_patch = await client.patch(
        "/findings/f-001",
        headers=assessor_headers,
        json={
            "status": "in_progress",
            "notes": "Assessor initiated remediation review with infrastructure team.",
        },
    )
    assert res_patch.status_code == 200
    body = res_patch.json()
    assert body["data"]["status"] == "in_progress"
    assert "Assessor initiated" in body["data"]["notes"]

    # Test PATCH /findings/{id}/status alias route
    res_alias = await client.patch(
        "/findings/f-001/status",
        headers=assessor_headers,
        json={"status": "remediated", "notes": "Patch deployed and confirmed resolved."},
    )
    assert res_alias.status_code == 200
    assert res_alias.json()["data"]["status"] == "remediated"


@pytest.mark.asyncio
async def test_update_finding_assignment(client: AsyncClient, assessor_headers: dict):
    # Assign finding f-001 to assessor u-001
    res = await client.patch(
        "/findings/f-001",
        headers=assessor_headers,
        json={"assignedTo": "u-001", "notes": "Assigned to primary security engineer."},
    )
    assert res.status_code == 200
    body = res.json()["data"]
    assert body["assignedTo"] == "u-001"


@pytest.mark.asyncio
async def test_update_finding_status_transitions_valid_and_invalid(
    client: AsyncClient, assessor_headers: dict
):
    # Transition f-002: OPEN -> IN_PROGRESS -> RESOLVED -> OPEN
    res1 = await client.patch(
        "/findings/f-002",
        headers=assessor_headers,
        json={"status": "in_progress"},
    )
    assert res1.status_code == 200
    assert res1.json()["data"]["status"] == "in_progress"

    res2 = await client.patch(
        "/findings/f-002",
        headers=assessor_headers,
        json={"status": "resolved"},
    )
    assert res2.status_code == 200
    assert res2.json()["data"]["status"] == "remediated"

    # Transition to false_positive from open
    # Re-open first
    res3 = await client.patch(
        "/findings/f-002",
        headers=assessor_headers,
        json={"status": "open"},
    )
    assert res3.status_code == 200
    assert res3.json()["data"]["status"] == "open"

    res4 = await client.patch(
        "/findings/f-002",
        headers=assessor_headers,
        json={"status": "false_positive"},
    )
    assert res4.status_code == 200
    assert res4.json()["data"]["status"] == "false_positive"

    # Direct transition FALSE_POSITIVE -> RESOLVED is invalid and must be rejected with 422
    res_invalid = await client.patch(
        "/findings/f-002",
        headers=assessor_headers,
        json={"status": "resolved"},
    )
    assert res_invalid.status_code == 422
    assert res_invalid.json()["code"] == "VALIDATION_ERROR"


@pytest.mark.asyncio
async def test_update_finding_sets_and_clears_resolved_at(
    client: AsyncClient, assessor_headers: dict
):
    # Setting to resolved sets resolved_at timestamp
    res_resolved = await client.patch(
        "/findings/f-003",
        headers=assessor_headers,
        json={"status": "remediated"},
    )
    assert res_resolved.status_code == 200
    body = res_resolved.json()["data"]
    assert body["resolvedAt"] is not None

    # Reopening clears resolved_at
    res_reopen = await client.patch(
        "/findings/f-003",
        headers=assessor_headers,
        json={"status": "open"},
    )
    assert res_reopen.status_code == 200
    assert res_reopen.json()["data"]["resolvedAt"] is None


@pytest.mark.asyncio
async def test_update_finding_audit_logging_and_notifications(
    client: AsyncClient, assessor_headers: dict
):
    # Perform an update
    res = await client.patch(
        "/findings/f-004",
        headers=assessor_headers,
        json={
            "status": "remediated",
            "notes": "Verified cipher suite hardening applied to TLS listeners.",
        },
    )
    assert res.status_code == 200

    # Verify audit log record exists in database
    async with TestSessionLocal() as session:
        audit_stmt = (
            select(AuditLog)
            .where(
                AuditLog.action == "UPDATE_FINDING",
                AuditLog.entity_type == "Finding",
            )
            .order_by(AuditLog.created_at.desc())
        )
        audit_res = await session.execute(audit_stmt)
        latest_audit = audit_res.scalars().first()
        assert latest_audit is not None
        assert latest_audit.user_id is not None
        assert latest_audit.log_metadata["newStatus"] == "RESOLVED"

        # Verify notification was generated
        notif_stmt = (
            select(Notification)
            .order_by(Notification.created_at.desc())
        )
        notif_res = await session.execute(notif_stmt)
        latest_notif = notif_res.scalars().first()
        assert latest_notif is not None
        assert "Finding" in latest_notif.title


@pytest.mark.asyncio
async def test_update_finding_viewer_forbidden(client: AsyncClient, viewer_headers: dict):
    response = await client.patch(
        "/findings/f-001",
        headers=viewer_headers,
        json={"status": "remediated"},
    )
    assert response.status_code == 403
    assert response.json()["code"] == "FORBIDDEN"


@pytest.mark.asyncio
async def test_empty_findings_table_returns_empty_paginated_response(
    client: AsyncClient, assessor_headers: dict
):
    async with TestSessionLocal() as session:
        await session.execute(delete(Remediation))
        await session.execute(delete(VulnerabilityReference))
        await session.execute(delete(Finding))
        await session.commit()

    response = await client.get("/findings?page=1&pageSize=20", headers=assessor_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["data"] == []
    assert body["total"] == 0
    assert body["page"] == 1
    assert body["pageSize"] == 20
    assert body["hasNextPage"] is False
    assert body["hasPrevPage"] is False
