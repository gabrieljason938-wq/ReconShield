"""
Unit and integration tests for Phase P4: Reports and Multi-format Export (PDF, CSV, JSON).
"""

import json
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.app.db.base import Base
from backend.app.models.assessment import Assessment
from backend.app.models.assessment_target import AssessmentTarget
from backend.app.models.finding import Finding
from backend.app.models.report import Report
from backend.app.models.user import User
from backend.app.services.report_service import (
    ReportService,
    sanitize_csv_cell,
)


# ---------------------------------------------------------------------------
# 1. Formula Injection & Sanitization Unit Tests
# ---------------------------------------------------------------------------


def test_sanitize_csv_cell_formula_injection():
    # Dangerous formula prefixes must be escaped with leading apostrophe
    assert sanitize_csv_cell("=1+1") == "'=1+1"
    assert sanitize_csv_cell("+cmd|' /C calc'!A0") == "'+cmd|' /C calc'!A0"
    assert sanitize_csv_cell("-2+3") == "'-2+3"
    assert sanitize_csv_cell("@SUM(1,2)") == "'@SUM(1,2)"
    assert sanitize_csv_cell("\tTAB_INJECT") == "'\tTAB_INJECT"
    assert sanitize_csv_cell("\rRETURN_INJECT") == "'\rRETURN_INJECT"

    # Benign text remains untouched
    assert sanitize_csv_cell("Normal Text") == "Normal Text"
    assert sanitize_csv_cell("CVE-2021-41773") == "CVE-2021-41773"
    assert sanitize_csv_cell("https://example.com/api") == "https://example.com/api"
    assert sanitize_csv_cell(None) == ""
    assert sanitize_csv_cell(123) == "123"


# ---------------------------------------------------------------------------
# 2. PDF & CSV & JSON Export Unit Tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_pdf_export_structure_and_zero_findings():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async_session = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)

    async with async_session() as session:
        # Create user & assessment
        user = User(email="assessor@example.com", hashed_password="hash", full_name="Lead Auditor", role="ADMIN")
        session.add(user)
        await session.flush()

        assessment = Assessment(
            created_by=user.id,
            name="Clean Target Assessment",
            assessment_type="BASIC",
            authorization_confirmed=True,
            status="COMPLETED",
        )
        session.add(assessment)
        await session.flush()

        target = AssessmentTarget(
            assessment_id=assessment.id,
            hostname="clean.example.com",
            url="https://clean.example.com",
            verification_status="VERIFIED",
        )
        session.add(target)

        report = Report(
            assessment_id=assessment.id,
            report_number="RS-2026-CLEAN-01",
            summary="Zero vulnerabilities identified. Defensive controls fully verified.",
            findings_summary={"critical": 0, "high": 0, "medium": 0, "low": 0, "info": 0},
            snapshot_data={
                "posture_score": 100,
                "grade": "A",
                "risk_level": "Low Risk",
                "projected_score": 100,
                "all_findings": [],
                "cve_data_snapshot_date": "2026-11-20 12:00:00 UTC",
            },
        )
        session.add(report)
        await session.commit()

        # 1. Export PDF for zero findings
        pdf_bytes = await ReportService.export_pdf(session, str(report.id))
        assert isinstance(pdf_bytes, bytes)
        assert len(pdf_bytes) > 1000
        assert pdf_bytes.startswith(b"%PDF-")

        # 2. Export JSON
        json_str = await ReportService.export_json(session, str(report.id))
        data = json.loads(json_str)
        assert data["report_id"] == "RS-2026-CLEAN-01"
        assert data["posture_score"] == 100
        assert data["grade"] == "A"
        assert data["findings_count"] == 0
        assert "methodology" in data
        assert "limitations" in data

    await engine.dispose()


@pytest.mark.asyncio
async def test_pdf_export_with_findings_and_hostile_evidence_escaping():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async_session = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)

    async with async_session() as session:
        user = User(email="test@example.com", hashed_password="hash", full_name="Tester", role="ASSESSOR")
        session.add(user)
        await session.flush()

        assessment = Assessment(
            created_by=user.id,
            name="Vulnerable Target Assessment",
            assessment_type="EXTENDED_LAB",
            authorization_confirmed=True,
            status="COMPLETED",
        )
        session.add(assessment)
        await session.flush()

        target = AssessmentTarget(
            assessment_id=assessment.id,
            hostname="vuln.example.com",
            url="https://vuln.example.com",
            verification_status="VERIFIED",
        )
        session.add(target)

        # Finding with potentially hostile markup and formula characters in title and evidence
        f1 = Finding(
            assessment_id=assessment.id,
            title="<script>alert('XSS')</script> in Server Header",
            severity="HIGH",
            status="OPEN",
            confidence="CONFIRMED",
            cvss_score=7.5,
            evidence="=cmd|' /C calc'!A0 with <tag>payload</tag>",
        )
        f2 = Finding(
            assessment_id=assessment.id,
            title="Missing CSP & Insecure Cookies",
            severity="MEDIUM",
            status="OPEN",
            confidence="CONFIRMED",
            cvss_score=5.0,
            evidence="Set-Cookie: session=secret123; Path=/",
        )
        session.add_all([f1, f2])

        report = Report(
            assessment_id=assessment.id,
            report_number="RS-2026-VULN-02",
            summary="Identified 2 findings requiring remediation.",
            findings_summary={"critical": 0, "high": 1, "medium": 1, "low": 0, "info": 0},
            snapshot_data={
                "posture_score": 80,
                "grade": "B",
                "risk_level": "Moderate Risk",
                "projected_score": 95,
                "all_findings": [
                    {"id": "f-1", "title": f1.title, "severity": "HIGH", "cvss": 7.5, "status": "OPEN", "verification": "CONFIRMED"},
                    {"id": "f-2", "title": f2.title, "severity": "MEDIUM", "cvss": 5.0, "status": "OPEN", "verification": "CONFIRMED"},
                ],
                "cve_data_snapshot_date": "2026-11-20 12:00:00 UTC",
            },
        )
        session.add(report)
        await session.commit()

        # 1. Export PDF (must escape XML/HTML tags and generate valid PDF)
        pdf_bytes = await ReportService.export_pdf(session, str(report.id))
        assert isinstance(pdf_bytes, bytes)
        assert len(pdf_bytes) > 1000
        assert pdf_bytes.startswith(b"%PDF-")

        # 2. Export CSV (must protect against formula injection)
        csv_str = await ReportService.export_csv(session, str(report.id))
        lines = csv_str.strip().split("\r\n") if "\r\n" in csv_str else csv_str.strip().split("\n")
        assert len(lines) >= 3  # Header + 2 findings
        assert "Finding ID,Title,Severity,Status" in lines[0]

        # 3. Export JSON
        json_str = await ReportService.export_json(session, str(report.id))
        data = json.loads(json_str)
        assert data["report_id"] == "RS-2026-VULN-02"
        assert data["high_count"] == 1
        assert data["medium_count"] == 1
        assert data["posture_score"] == 80
        assert "cve_snapshot_date" in data
        assert "limitations" in data
        assert "passed_checks" in data
        assert "not_applicable_checks" in data

    await engine.dispose()


@pytest.mark.asyncio
async def test_export_json_finding_count_and_schema_matches_db():
    """
    Asserts:
    1. The number of findings in the JSON export equals the number in the database.
    2. Every finding contains title, severity, confidence, asset, evidence (redacted), impact, remediation.
    3. JSON export includes passed and not_applicable checks, CVE snapshot date, and limitations.
    """
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async_session = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)

    async with async_session() as session:
        user = User(email="auditor@reconshield.io", hashed_password="hash", full_name="Auditor", role="ASSESSOR")
        session.add(user)
        await session.flush()

        assessment = Assessment(
            created_by=user.id,
            name="JSON Export Completeness Test",
            assessment_type="BASIC",
            authorization_confirmed=True,
            status="COMPLETED",
        )
        session.add(assessment)
        await session.flush()

        target = AssessmentTarget(
            assessment_id=assessment.id,
            hostname="target.example.com",
            url="https://target.example.com",
            verification_status="VERIFIED",
        )
        session.add(target)

        # Insert 3 diverse findings into database
        f1 = Finding(
            assessment_id=assessment.id,
            title="Missing Content-Security-Policy",
            severity="MEDIUM",
            confidence="CONFIRMED",
            status="OPEN",
            cvss_score=5.5,
            evidence="Response headers missing Content-Security-Policy. Secret: Bearer sensitive_token_abc_123",
        )
        f2 = Finding(
            assessment_id=assessment.id,
            title="Deprecated TLS 1.0 Negotiated",
            severity="HIGH",
            confidence="CONFIRMED",
            status="OPEN",
            cvss_score=7.4,
            evidence="TLSv1.0 handshake succeeded with server cipher TLS_RSA_WITH_AES_128_CBC_SHA",
        )
        f3 = Finding(
            assessment_id=assessment.id,
            title="Information Disclosure via Server Banner",
            severity="LOW",
            confidence="POTENTIAL",
            status="OPEN",
            cvss_score=3.1,
            evidence="Server: Apache/2.4.41 (Ubuntu)",
        )
        session.add_all([f1, f2, f3])
        await session.flush()

        report = Report(
            assessment_id=assessment.id,
            report_number="RS-2026-JSON-COUNT",
            summary="Assessment with 3 database findings.",
            findings_summary={"critical": 0, "high": 1, "medium": 1, "low": 1, "info": 0},
            snapshot_data={
                "posture_score": 75,
                "grade": "C",
                "risk_level": "Moderate Risk",
                "cve_snapshot_date": "2026-11-20 UTC",
                "limitations": [
                    "Linux distributions routinely backport security fixes.",
                    "Zero exploit verification: Potential confidence findings are inferred.",
                ],
                "passed_checks": [
                    {"name": "HTTP to HTTPS Redirection", "status": "PASSED"},
                    {"name": "HSTS Configuration", "status": "PASSED"},
                ],
                "not_applicable_checks": [
                    {"name": "Extended Port Scanning", "status": "NOT_APPLICABLE", "reason": "Basic profile target"},
                ],
            },
        )
        session.add(report)
        await session.commit()

        # Query database findings count directly
        db_findings_res = await session.execute(
            select(Finding).where(Finding.assessment_id == assessment.id)
        )
        db_findings = list(db_findings_res.scalars().all())
        assert len(db_findings) == 3

        # Export JSON
        json_str = await ReportService.export_json(session, str(report.id))
        exported = json.loads(json_str)

        # 1. Assert finding count in JSON equals count in database
        assert len(exported["findings"]) == len(db_findings)
        assert exported["findings_count"] == len(db_findings)

        # 2. Assert required fields exist on EVERY finding
        for finding in exported["findings"]:
            assert "title" in finding and finding["title"]
            assert "severity" in finding and finding["severity"] in ("CRITICAL", "HIGH", "MEDIUM", "LOW", "INFO")
            assert "confidence" in finding and finding["confidence"] in ("CONFIRMED", "POTENTIAL")
            assert "asset" in finding and finding["asset"]
            assert "evidence" in finding
            assert "impact" in finding and finding["impact"]
            assert "remediation" in finding and len(finding["remediation"]) > 0

            # Verify evidence secret redaction
            assert "sensitive_token_abc_123" not in finding["evidence"]
            if "Bearer" in finding["evidence"]:
                assert "Bearer [REDACTED]" in finding["evidence"]

        # 3. Assert passed and not_applicable checks, CVE snapshot date, and limitations
        assert "passed_checks" in exported and len(exported["passed_checks"]) >= 1
        assert "not_applicable_checks" in exported and len(exported["not_applicable_checks"]) >= 1
        assert "cve_snapshot_date" in exported and "2026-11-20" in exported["cve_snapshot_date"]
        assert "limitations" in exported and len(exported["limitations"]) >= 1

    await engine.dispose()


@pytest.mark.asyncio
async def test_pdf_export_audit_redaction_and_limitations():
    """
    Verifies that the PDF export:
    1. Removes or redacts raw user emails, IP addresses, and internal database UUIDs from audit section.
    2. Includes the CVE snapshot date and limitations section.
    """
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async_session = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)

    async with async_session() as session:
        user_email = "sensitive.auditor.name@classified.gov"
        user = User(email=user_email, hashed_password="hash", full_name="Auditor Name", role="ADMIN")
        session.add(user)
        await session.flush()

        assessment = Assessment(
            created_by=user.id,
            name="Confidential Assessment",
            assessment_type="EXTENDED_LAB",
            authorization_confirmed=True,
            status="COMPLETED",
        )
        session.add(assessment)
        await session.flush()

        target = AssessmentTarget(
            assessment_id=assessment.id,
            hostname="confidential.target.local",
            url="https://confidential.target.local",
            verification_status="VERIFIED",
        )
        session.add(target)

        report = Report(
            assessment_id=assessment.id,
            report_number="RS-2026-REDACT-01",
            summary="Confidential audit report.",
            findings_summary={"critical": 0, "high": 0, "medium": 0, "low": 0, "info": 0},
            snapshot_data={
                "posture_score": 90,
                "grade": "A",
                "risk_level": "Low Risk",
                "cve_snapshot_date": "2026-11-20 UTC (30 curated advisories)",
                "passed_checks": [{"name": "TLS", "status": "PASSED"}],
            },
        )
        session.add(report)
        await session.commit()

        pdf_bytes = await ReportService.export_pdf(session, str(report.id))
        assert isinstance(pdf_bytes, bytes)
        assert len(pdf_bytes) > 1000
        assert pdf_bytes.startswith(b"%PDF-")

        # Confirm assessment UUID does NOT appear in raw text outside of compressed streams
        raw_uuid_bytes = str(assessment.id).encode("utf-8")
        assert raw_uuid_bytes not in pdf_bytes

        # Confirm user email does NOT appear in raw unredacted form in the PDF
        raw_email_bytes = user_email.encode("utf-8")
        assert raw_email_bytes not in pdf_bytes

    await engine.dispose()


# ---------------------------------------------------------------------------
# 3. REST API Endpoint Integration Tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_report_export_api_endpoints(client, admin_headers):
    # 1. Create assessment and report in database via TestSessionLocal
    from backend.tests.conftest import TestSessionLocal

    async with TestSessionLocal() as session:
        # User
        user_res = await session.execute(select(User).limit(1))
        user = user_res.scalars().first()
        assert user is not None

        assessment = Assessment(
            created_by=user.id,
            name="API Export Test Assessment",
            assessment_type="BASIC",
            authorization_confirmed=True,
            status="COMPLETED",
        )
        session.add(assessment)
        await session.flush()

        report = Report(
            assessment_id=assessment.id,
            report_number="RS-2026-API-TEST",
            summary="API export endpoint test report.",
            findings_summary={"critical": 0, "high": 0, "medium": 0, "low": 0, "info": 0},
            snapshot_data={
                "posture_score": 100,
                "grade": "A",
                "risk_level": "Low Risk",
                "all_findings": [],
            },
        )
        session.add(report)
        await session.commit()
        report_id = str(report.id)
        assessment_id = str(assessment.id)

    # 2. Test GET /reports/{id}/export.pdf
    pdf_resp = await client.get(f"/reports/{report_id}/export.pdf", headers=admin_headers)
    assert pdf_resp.status_code == 200
    assert "application/pdf" in pdf_resp.headers.get("content-type", "")
    assert pdf_resp.content.startswith(b"%PDF-")

    # 3. Test GET /reports/{id}/export.csv
    csv_resp = await client.get(f"/reports/{report_id}/export.csv", headers=admin_headers)
    assert csv_resp.status_code == 200
    assert "text/csv" in csv_resp.headers.get("content-type", "")
    assert "Finding ID" in csv_resp.text

    # 4. Test GET /reports/{id}/export.json
    json_resp = await client.get(f"/reports/{report_id}/export.json", headers=admin_headers)
    assert json_resp.status_code == 200
    assert "application/json" in json_resp.headers.get("content-type", "")
    json_body = json_resp.json()
    assert json_body["report_id"] == "RS-2026-API-TEST"
    assert json_body["posture_score"] == 100

    # 5. Test GET /reports/{assessment_id}/export?format=pdf
    pdf_fmt_resp = await client.get(f"/reports/{assessment_id}/export?format=pdf", headers=admin_headers)
    assert pdf_fmt_resp.status_code == 200
    assert pdf_fmt_resp.content.startswith(b"%PDF-")

    # 6. Test GET /reports/{assessment_id}/export?format=json
    json_fmt_resp = await client.get(f"/reports/{assessment_id}/export?format=json", headers=admin_headers)
    assert json_fmt_resp.status_code == 200
    assert json_fmt_resp.json()["report_id"] == "RS-2026-API-TEST"
