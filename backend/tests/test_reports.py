import csv
import io
import pytest
from httpx import AsyncClient
from sqlalchemy import select
from backend.app.models.assessment import Assessment
from backend.app.models.audit_log import AuditLog
from backend.app.models.finding import Finding
from backend.tests.conftest import TestSessionLocal


@pytest.mark.asyncio
async def test_list_reports(client: AsyncClient, assessor_headers: dict, viewer_headers: dict):
    # Both ASSESSOR and VIEWER can list reports
    res_assessor = await client.get("/reports", headers=assessor_headers)
    assert res_assessor.status_code == 200
    body = res_assessor.json()
    assert body["isMock"] is False
    assert len(body["data"]) >= 2
    assert "reportId" in body["data"][0]

    res_viewer = await client.get("/reports", headers=viewer_headers)
    assert res_viewer.status_code == 200
    assert len(res_viewer.json()["data"]) >= 2

    # Unauthenticated rejected
    res_unauth = await client.get("/reports")
    assert res_unauth.status_code == 401


@pytest.mark.asyncio
async def test_get_report_by_assessment_and_report_id(
    client: AsyncClient, assessor_headers: dict, viewer_headers: dict
):
    # Get by assessment ID
    res = await client.get("/reports/a-001", headers=assessor_headers)
    assert res.status_code == 200
    data = res.json()["data"]
    assert data["assessmentId"] == "a-001"
    assert data["reportId"] == "RS-2026-0024"
    assert data["targetUrl"] == "https://demo.example.com"
    report_uuid = data["id"]

    # VIEWER can read report by report UUID
    res_viewer = await client.get(f"/reports/{report_uuid}", headers=viewer_headers)
    assert res_viewer.status_code == 200
    assert res_viewer.json()["data"]["id"] == report_uuid

    # Non-existent ID returns 404
    res_404 = await client.get("/reports/non-existent-report-id", headers=assessor_headers)
    assert res_404.status_code == 404


@pytest.mark.asyncio
async def test_create_report_permissions(
    client: AsyncClient,
    admin_headers: dict,
    assessor_headers: dict,
    viewer_headers: dict,
):
    # 1. ASSESSOR can create report -> 201 Created
    res_assessor = await client.post(
        "/reports",
        headers=assessor_headers,
        json={"assessmentId": "a-001", "summary": "Assessor generated report"},
    )
    assert res_assessor.status_code == 201
    assert res_assessor.json()["data"]["assessmentId"] == "a-001"

    # 2. ADMIN can create report -> 201 Created
    res_admin = await client.post(
        "/reports",
        headers=admin_headers,
        json={"assessmentId": "a-002", "summary": "Admin generated report"},
    )
    assert res_admin.status_code == 201
    assert res_admin.json()["data"]["assessmentId"] == "a-002"

    # 3. VIEWER is forbidden from creating report -> 403 Forbidden
    res_viewer = await client.post(
        "/reports",
        headers=viewer_headers,
        json={"assessmentId": "a-001", "summary": "Viewer trying to create"},
    )
    assert res_viewer.status_code == 403
    assert res_viewer.json()["code"] == "FORBIDDEN"

    # 4. Unauthenticated is unauthorized -> 401
    res_unauth = await client.post(
        "/reports",
        json={"assessmentId": "a-001"},
    )
    assert res_unauth.status_code == 401


@pytest.mark.asyncio
async def test_report_snapshot_stability(client: AsyncClient, assessor_headers: dict):
    """
    Verifies that a report stores an immutable snapshot of assessment findings.
    When subsequent findings are added or modified in the database, the snapshot
    remains completely stable and unchanged in report retrieval and CSV export.
    """
    # 1. Create a fresh report for a-001
    create_res = await client.post(
        "/reports",
        headers=assessor_headers,
        json={"assessmentId": "a-001", "summary": "Baseline assessment report snapshot"},
    )
    assert create_res.status_code == 201
    created_data = create_res.json()["data"]
    report_id = created_data["id"]
    initial_findings_count = created_data["findingsCount"]
    initial_critical_count = created_data["criticalCount"]
    initial_high_count = created_data["highCount"]
    initial_snapshot = created_data["snapshot"]

    assert initial_snapshot is not None
    assert "metadata" in initial_snapshot
    assert "findings_by_severity" in initial_snapshot
    assert "top_issues" in initial_snapshot
    assert "remediation_priorities" in initial_snapshot
    assert "resolved_vs_open" in initial_snapshot
    assert "appendix" in initial_snapshot

    # 2. Mutate assessment findings in the database directly
    async with TestSessionLocal() as session:
        # Find assessment UUID
        as_stmt = select(Assessment).where(Assessment.id == "a-001")
        as_obj = (await session.execute(as_stmt)).scalar_one()

        # Add a new CRITICAL finding to assessment a-001
        new_finding = Finding(
            assessment_id=as_obj.id,
            title="Late Emerging Zero-Day Vulnerability",
            description="Finding injected after initial report generation",
            severity="CRITICAL",
            status="OPEN",
            confidence="CONFIRMED",
            cvss_score=9.8,
        )
        session.add(new_finding)
        await session.commit()

    # 3. Retrieve report again via GET /reports/{id}
    fetch_res = await client.get(f"/reports/{report_id}", headers=assessor_headers)
    assert fetch_res.status_code == 200
    fetched_data = fetch_res.json()["data"]

    # Verify counts remain identical to the frozen snapshot
    assert fetched_data["findingsCount"] == initial_findings_count
    assert fetched_data["criticalCount"] == initial_critical_count
    assert fetched_data["highCount"] == initial_high_count
    assert fetched_data["snapshot"]["all_findings"] == initial_snapshot["all_findings"]

    # 4. Verify CSV export from report reflects the frozen snapshot
    csv_res = await client.get(f"/reports/{report_id}/export.csv", headers=assessor_headers)
    assert csv_res.status_code == 200
    csv_text = csv_res.text
    assert "Late Emerging Zero-Day Vulnerability" not in csv_text


@pytest.mark.asyncio
async def test_csv_formula_injection_escaping(client: AsyncClient, assessor_headers: dict):
    """
    Guards against OWASP CSV / Formula Injection vulnerabilities (CWE-1236).
    Cells starting with =, +, -, @, \\t, \\r must be prepended with a single quote.
    """
    # 1. Create an assessment with malicious formula injection payload findings
    async with TestSessionLocal() as session:
        as_stmt = select(Assessment).where(Assessment.id == "a-001")
        as_obj = (await session.execute(as_stmt)).scalar_one()

        f_inj_eq = Finding(
            assessment_id=as_obj.id,
            title="=cmd|'/C calc'!A0",
            severity="HIGH",
            status="OPEN",
        )
        f_inj_plus = Finding(
            assessment_id=as_obj.id,
            title="+1234567890",
            severity="HIGH",
            status="OPEN",
        )
        f_inj_minus = Finding(
            assessment_id=as_obj.id,
            title="-2+3+cmd|'/C calc'!A0",
            severity="HIGH",
            status="OPEN",
        )
        f_inj_at = Finding(
            assessment_id=as_obj.id,
            title="@SUM(1,5)*cmd|' /C notepad'!A0",
            severity="MEDIUM",
            status="OPEN",
        )
        f_safe = Finding(
            assessment_id=as_obj.id,
            title="Safe Finding Title Without Formulas",
            severity="LOW",
            status="OPEN",
        )
        session.add_all([f_inj_eq, f_inj_plus, f_inj_minus, f_inj_at, f_safe])
        await session.flush()

        from backend.app.models.vulnerability_reference import VulnerabilityReference
        ref1 = VulnerabilityReference(finding_id=f_inj_eq.id, cve_id="+CVE-2026-9999", reference_url="https://cve.org")
        ref2 = VulnerabilityReference(finding_id=f_inj_at.id, cve_id="@CVE-2026-0001", reference_url="https://cve.org")
        ref3 = VulnerabilityReference(finding_id=f_safe.id, cve_id="CVE-2024-1111", reference_url="https://cve.org")
        session.add_all([ref1, ref2, ref3])
        await session.commit()

    # 2. Generate a new report for this assessment
    create_res = await client.post(
        "/reports",
        headers=assessor_headers,
        json={"assessmentId": "a-001", "summary": "Formula Injection Security Test"},
    )
    assert create_res.status_code == 201
    report_id = create_res.json()["data"]["id"]

    # 3. Export CSV directly
    csv_res = await client.get(f"/reports/{report_id}/export.csv", headers=assessor_headers)
    assert csv_res.status_code == 200
    assert "text/csv" in csv_res.headers.get("content-type", "")

    csv_reader = csv.reader(io.StringIO(csv_res.text))
    rows = list(csv_reader)
    header = rows[0]
    assert "Title" in header
    assert "CVE" in header

    title_idx = header.index("Title")
    cve_idx = header.index("CVE")

    titles = [r[title_idx] for r in rows[1:]]
    cves = [r[cve_idx] for r in rows[1:]]

    # Verify all formula trigger characters (=, +, -, @) are escaped with a prepended single quote
    assert "'=cmd|'/C calc'!A0" in titles
    assert "'+1234567890" in titles
    assert "'-2+3+cmd|'/C calc'!A0" in titles
    assert "'@SUM(1,5)*cmd|' /C notepad'!A0" in titles
    assert "Safe Finding Title Without Formulas" in titles
    # Ensure safe title was NOT escaped
    assert not any(t.startswith("'Safe") for t in titles)

    assert "'+CVE-2026-9999" in cves
    assert "'@CVE-2026-0001" in cves
    assert "CVE-2024-1111" in cves

    # 4. Direct unit verification of sanitize_csv_cell function
    from backend.app.services.report_service import sanitize_csv_cell
    assert sanitize_csv_cell("=1+1") == "'=1+1"
    assert sanitize_csv_cell("+123") == "'+123"
    assert sanitize_csv_cell("-cmd") == "'-cmd"
    assert sanitize_csv_cell("@SUM(A1:A5)") == "'@SUM(A1:A5)"
    assert sanitize_csv_cell("\t=1+1") == "'=1+1"
    assert sanitize_csv_cell("\r+2") == "'+2"
    assert sanitize_csv_cell("  =cmd") == "'=cmd"
    assert sanitize_csv_cell("Normal Text") == "Normal Text"
    assert sanitize_csv_cell(None) == ""
    assert sanitize_csv_cell(9.8) == "9.8"


@pytest.mark.asyncio
async def test_export_report_pdf_success(client: AsyncClient, assessor_headers: dict):
    """Direct PDF export returns 200 OK with binary application/pdf content."""
    response = await client.get("/reports/rep-001/export.pdf", headers=assessor_headers)
    assert response.status_code == 200
    assert "application/pdf" in response.headers.get("content-type", "")
    assert response.content.startswith(b"%PDF")


@pytest.mark.asyncio
async def test_report_audit_logging(client: AsyncClient, assessor_headers: dict):
    """Audit logs are recorded on report generation and CSV export."""
    # 1. Generate report
    res = await client.post(
        "/reports",
        headers=assessor_headers,
        json={"assessmentId": "a-001", "summary": "Audit Logging Verification Report"},
    )
    assert res.status_code == 201
    rep_id = res.json()["data"]["id"]

    # 2. Export CSV
    export_res = await client.get(f"/reports/{rep_id}/export.csv", headers=assessor_headers)
    assert export_res.status_code == 200

    # 3. Check AuditLog table in DB
    async with TestSessionLocal() as session:
        gen_stmt = (
            select(AuditLog)
            .where(
                AuditLog.action == "GENERATE_REPORT",
                AuditLog.entity_id == str(rep_id),
            )
        )
        gen_log = (await session.execute(gen_stmt)).scalar_one_or_none()
        assert gen_log is not None
        assert gen_log.entity_type == "Report"
        assert gen_log.user_id is not None

        csv_stmt = (
            select(AuditLog)
            .where(
                AuditLog.action == "GENERATE_REPORT_CSV",
                AuditLog.entity_id == str(rep_id),
            )
        )
        csv_log = (await session.execute(csv_stmt)).scalar_one_or_none()
        assert csv_log is not None
        assert csv_log.entity_type == "Report"
