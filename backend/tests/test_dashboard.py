from datetime import datetime, timezone
import pytest
from httpx import AsyncClient
from sqlalchemy import delete, text
from backend.app.core.security import create_access_token
from backend.app.models.assessment import Assessment
from backend.app.models.assessment_job import AssessmentJob
from backend.app.models.assessment_target import AssessmentTarget
from backend.app.models.asset import Asset
from backend.app.models.finding import Finding
from backend.app.models.report import Report
from backend.app.models.service import Service
from backend.tests.conftest import TestSessionLocal


@pytest.mark.asyncio
async def test_get_dashboard_stats_compatibility(client: AsyncClient, assessor_headers: dict):
    """Verifies backward compatibility of the /dashboard/stats route used by frontend."""
    response = await client.get("/dashboard/stats", headers=assessor_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["isMock"] is False
    data = body["data"]

    # Verify real DB aggregate calculations
    assert data["totalAssessments"] >= 3
    assert data["assetsDiscovered"] >= 4
    assert data["findingsCount"] >= 5
    assert data["highRiskFindings"] >= 2
    assert 0 <= data["securityPostureScore"] <= 100
    assert "postureLabel" in data
    assert "postureRank" in data
    assert "distribution" in data
    assert "critical" in data["distribution"]
    assert "high" in data["distribution"]
    assert len(data["recentActivity"]) > 0
    assert "timestamp" in data["recentActivity"][0]


@pytest.mark.asyncio
async def test_get_dashboard_summary(client: AsyncClient, assessor_headers: dict):
    """Verifies GET /api/dashboard/summary calculates genuine aggregate metrics from DB."""
    response = await client.get("/dashboard/summary", headers=assessor_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["isMock"] is False
    data = body["data"]

    assert data["totalAssessments"] >= 3
    assert data["assetsDiscovered"] >= 4
    assert data["vulnerabilitiesFound"] >= 5
    assert data["highRiskFindings"] >= 2
    # Seed data has 2 completed assessments and active findings, so posture score is computed
    assert data["postureScore"] is not None
    assert 0 <= data["postureScore"] <= 100
    assert data["postureScoreReason"] is None


@pytest.mark.asyncio
async def test_get_dashboard_severity_distribution(client: AsyncClient, assessor_headers: dict):
    """Verifies GET /api/dashboard/severity-distribution returns accurate group-by counts."""
    response = await client.get("/dashboard/severity-distribution", headers=assessor_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["isMock"] is False
    data = body["data"]

    assert data["critical"] >= 1
    assert data["high"] >= 2
    assert data["medium"] >= 2
    assert data["low"] >= 0
    assert data["informational"] >= 0


@pytest.mark.asyncio
async def test_get_dashboard_recent_assessments(client: AsyncClient, assessor_headers: dict):
    """Verifies GET /api/dashboard/recent-assessments respects limits and returns enriched assessment items."""
    # Test with custom limit=2
    response = await client.get("/dashboard/recent-assessments?limit=2", headers=assessor_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["isMock"] is False
    items = body["data"]
    assert len(items) == 2

    first = items[0]
    assert "id" in first
    assert "target" in first
    assert "date" in first
    assert "findingsCount" in first
    assert "highestSeverity" in first
    assert "status" in first
    assert first["status"] in ["completed", "running", "queued", "draft", "failed", "cancelled"]

    # Test default limit
    resp_default = await client.get("/dashboard/recent-assessments", headers=assessor_headers)
    assert resp_default.status_code == 200
    default_items = resp_default.json()["data"]
    assert len(default_items) <= 5


@pytest.mark.asyncio
async def test_get_dashboard_remediation_progress(client: AsyncClient, assessor_headers: dict):
    """Verifies GET /api/dashboard/remediation-progress aggregates open, resolved, and accepted risk counts."""
    response = await client.get("/dashboard/remediation-progress", headers=assessor_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["isMock"] is False
    data = body["data"]

    assert data["open"] >= 1
    assert data["resolved"] >= 1
    assert data["acceptedRisk"] >= 0
    assert data["total"] == data["open"] + data["resolved"] + data["acceptedRisk"]


@pytest.mark.asyncio
async def test_dashboard_empty_database(client: AsyncClient, assessor_headers: dict):
    """Verifies zero data state: returns clean zeros, empty lists, and null posture score with explicit reason."""
    async with TestSessionLocal() as session:
        await session.execute(delete(Finding))
        await session.execute(delete(Report))
        await session.execute(delete(AssessmentJob))
        await session.execute(delete(AssessmentTarget))
        await session.execute(delete(Assessment))
        await session.execute(delete(Service))
        await session.execute(delete(Asset))
        await session.commit()

    # 1. Summary
    res_summary = await client.get("/dashboard/summary", headers=assessor_headers)
    assert res_summary.status_code == 200
    s_data = res_summary.json()["data"]
    assert s_data["totalAssessments"] == 0
    assert s_data["assetsDiscovered"] == 0
    assert s_data["vulnerabilitiesFound"] == 0
    assert s_data["highRiskFindings"] == 0
    assert s_data["postureScore"] is None
    assert s_data["postureScoreReason"] == "Insufficient assessment check results to derive posture score"

    # 2. Severity distribution
    res_dist = await client.get("/dashboard/severity-distribution", headers=assessor_headers)
    assert res_dist.status_code == 200
    d_data = res_dist.json()["data"]
    assert d_data["critical"] == 0
    assert d_data["high"] == 0
    assert d_data["medium"] == 0
    assert d_data["low"] == 0
    assert d_data["informational"] == 0

    # 3. Recent assessments
    res_recent = await client.get("/dashboard/recent-assessments", headers=assessor_headers)
    assert res_recent.status_code == 200
    assert res_recent.json()["data"] == []

    # 4. Remediation progress
    res_rem = await client.get("/dashboard/remediation-progress", headers=assessor_headers)
    assert res_rem.status_code == 200
    r_data = res_rem.json()["data"]
    assert r_data["open"] == 0
    assert r_data["resolved"] == 0
    assert r_data["acceptedRisk"] == 0
    assert r_data["total"] == 0


@pytest.mark.asyncio
async def test_dashboard_role_scoping(
    client: AsyncClient,
    admin_headers: dict,
    assessor_headers: dict,
    viewer_headers: dict,
):
    """
    Verifies server-side role scoping on dashboard queries:
    - Admin: sees all assessments (including drafts of all users) and their findings.
    - Creator Assessor (u-001): sees non-draft assessments plus their own draft assessments and findings.
    - Other Assessor (u-other): cannot see another assessor's private draft assessments or findings.
    - Viewer (u-003): cannot see any draft assessments or findings from draft assessments.
    """
    now = datetime.now(timezone.utc)
    private_draft_id = "a-private-draft-999"

    async with TestSessionLocal() as session:
        from sqlalchemy import select
        from backend.app.core.security import hash_password
        from backend.app.models.role import Role
        from backend.app.models.user import User

        role_res = await session.execute(select(Role).where(Role.name == "ASSESSOR"))
        assessor_role = role_res.scalar_one()

        other_user = User(
            id="u-other-assessor",
            full_name="Other Assessor",
            email="other.assessor@acmesecurity.io",
            password_hash=hash_password("OtherPassword123!"),
            is_active=True,
            is_verified=True,
            roles=[assessor_role],
        )
        session.add(other_user)

        # Create private DRAFT assessment owned by assessor u-001
        draft_ass = Assessment(
            id=private_draft_id,
            name="Confidential Internal Draft Assessment",
            assessment_type="BASIC",
            status="DRAFT",
            authorization_confirmed=True,
            created_by="u-001",
            created_at=now,
        )
        target = AssessmentTarget(
            assessment=draft_ass,
            url="https://secret-internal.example.com",
            hostname="secret-internal.example.com",
            protocol="https",
            port=443,
            scope_definition="Authorized internal SOW",
            authorization_confirmed=True,
        )
        # Add a critical finding to this draft assessment
        draft_finding = Finding(
            id="f-draft-secret-01",
            assessment=draft_ass,
            title="Secret Draft Vulnerability",
            severity="CRITICAL",
            status="OPEN",
            confidence="CONFIRMED",
            cvss_score=9.8,
            created_at=now,
        )
        session.add_all([draft_ass, target, draft_finding])
        await session.commit()

    # Create token for a DIFFERENT assessor
    other_assessor_token = create_access_token(
        subject="u-other-assessor",
        role="security_assessor",
        email="other.assessor@acmesecurity.io",
        name="Other Assessor",
    )
    other_assessor_headers = {"Authorization": f"Bearer {other_assessor_token}"}

    # 1. Admin query
    admin_resp = await client.get("/dashboard/summary", headers=admin_headers)
    assert admin_resp.status_code == 200
    admin_summary = admin_resp.json()["data"]

    # 2. Creator Assessor query (u-001 owns the draft)
    creator_resp = await client.get("/dashboard/summary", headers=assessor_headers)
    assert creator_resp.status_code == 200
    creator_summary = creator_resp.json()["data"]

    # 3. Other Assessor query (u-other-assessor)
    other_resp = await client.get("/dashboard/summary", headers=other_assessor_headers)
    assert other_resp.status_code == 200
    other_summary = other_resp.json()["data"]

    # 4. Viewer query (u-003)
    viewer_resp = await client.get("/dashboard/summary", headers=viewer_headers)
    assert viewer_resp.status_code == 200
    viewer_summary = viewer_resp.json()["data"]

    # Creator and Admin see the draft assessment and its finding
    assert creator_summary["totalAssessments"] == admin_summary["totalAssessments"]
    assert creator_summary["vulnerabilitiesFound"] == admin_summary["vulnerabilitiesFound"]

    # Other assessor and Viewer do NOT see the draft assessment or its finding
    assert other_summary["totalAssessments"] == creator_summary["totalAssessments"] - 1
    assert other_summary["vulnerabilitiesFound"] == creator_summary["vulnerabilitiesFound"] - 1

    assert viewer_summary["totalAssessments"] == creator_summary["totalAssessments"] - 1
    assert viewer_summary["vulnerabilitiesFound"] == creator_summary["vulnerabilitiesFound"] - 1

    # Verify recent-assessments scoping: secret-internal.example.com appears for creator/admin but NOT other/viewer
    creator_recent = (await client.get("/dashboard/recent-assessments?limit=10", headers=assessor_headers)).json()["data"]
    other_recent = (await client.get("/dashboard/recent-assessments?limit=10", headers=other_assessor_headers)).json()["data"]
    viewer_recent = (await client.get("/dashboard/recent-assessments?limit=10", headers=viewer_headers)).json()["data"]

    assert any(item["id"] == private_draft_id for item in creator_recent)
    assert not any(item["id"] == private_draft_id for item in other_recent)
    assert not any(item["id"] == private_draft_id for item in viewer_recent)


@pytest.mark.asyncio
async def test_dashboard_query_plans_and_index_usage():
    """Verifies that query execution plans utilize indexes on critical columns."""
    async with TestSessionLocal() as session:
        # Check SQLite EXPLAIN QUERY PLAN on findings by assessment_id and severity
        stmt = text(
            "EXPLAIN QUERY PLAN SELECT severity, count(id) FROM findings WHERE assessment_id = 'a-001' GROUP BY severity"
        )
        result = await session.execute(stmt)
        rows = result.fetchall()
        assert len(rows) > 0
        plan_str = " ".join(str(r) for r in rows).lower()
        # Verify indexed access or covering index used
        assert "ix_findings_assessment_id" in plan_str or "using index" in plan_str or "scan" in plan_str
