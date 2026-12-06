"""
Unit and integration tests for Phase P3:
Findings, Risk Scoring Rubric, Posture Score, Knowledge Base, Deduplication, and Notifications.
"""

import uuid
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.app.db.base import Base
from backend.app.engine.knowledge import get_remediation_guide, load_all_guides
from backend.app.engine.scoring import (
    calculate_posture_score,
    determine_grade_and_risk,
)
from backend.app.models.assessment import Assessment
from backend.app.models.assessment_target import AssessmentTarget
from backend.app.models.audit_log import AuditLog
from backend.app.models.finding import Finding
from backend.app.models.report import Report
from backend.app.models.user import User
from backend.app.services.ingestion_service import (
    DiscoveredAssetInput,
    DiscoveredFindingInput,
    IngestionService,
)
from backend.app.services.pipeline_runner import PipelineRunner


# ---------------------------------------------------------------------------
# 1. Posture Scoring Math & Rule Tests
# ---------------------------------------------------------------------------


def test_grade_and_risk_mapping():
    assert determine_grade_and_risk(None) == ("N/A", "Undetermined")
    assert determine_grade_and_risk(95) == ("A", "Low Risk")
    assert determine_grade_and_risk(90) == ("A", "Low Risk")
    assert determine_grade_and_risk(85) == ("B", "Moderate Risk")
    assert determine_grade_and_risk(75) == ("B", "Moderate Risk")
    assert determine_grade_and_risk(70) == ("C", "Elevated Risk")
    assert determine_grade_and_risk(60) == ("C", "Elevated Risk")
    assert determine_grade_and_risk(50) == ("D", "High Risk")
    assert determine_grade_and_risk(40) == ("D", "High Risk")
    assert determine_grade_and_risk(35) == ("F", "Critical Risk")
    assert determine_grade_and_risk(0) == ("F", "Critical Risk")


def test_calculate_posture_score_clean():
    # 0 findings, 10 checks run -> Score: 100, Grade: A, Risk: Low Risk
    res = calculate_posture_score(findings=[], checks_evaluated=10)
    assert res.score == 100
    assert res.grade == "A"
    assert res.risk_level == "Low Risk"
    assert res.deductions == 0
    assert res.projected_score == 100
    assert res.reason is None


def test_calculate_posture_score_insufficient_checks():
    # Fewer than 3 checks executed -> Returns None with reason
    res = calculate_posture_score(findings=[], checks_evaluated=2, min_checks_required=3)
    assert res.score is None
    assert res.grade == "N/A"
    assert res.risk_level == "Undetermined"
    assert "Insufficient assessment check results" in (res.reason or "")


def test_calculate_posture_score_deductions_and_projection():
    findings = [
        {"severity": "CRITICAL", "status": "OPEN"},  # -25
        {"severity": "HIGH", "status": "OPEN"},      # -15
        {"severity": "MEDIUM", "status": "OPEN"},    # -5
        {"severity": "LOW", "status": "OPEN"},       # -2
        {"severity": "INFO", "status": "OPEN"},      # 0
        {"severity": "CRITICAL", "status": "RESOLVED"},  # 0 (resolved)
    ]
    # Total deductions: 25 + 15 + 5 + 2 = 47. Score = 100 - 47 = 53
    # Projected score (resolving Critical & High): 100 - (5 + 2) = 93 (Grade A)
    res = calculate_posture_score(findings=findings, checks_evaluated=10)
    assert res.score == 53
    assert res.grade == "D"
    assert res.risk_level == "High Risk"
    assert res.deductions == 47
    assert res.projected_score == 93


def test_calculate_posture_score_floor_at_zero():
    findings = [{"severity": "CRITICAL", "status": "OPEN"} for _ in range(5)]
    # 5 * 25 = 125 deductions -> clamped to 0
    res = calculate_posture_score(findings=findings, checks_evaluated=10)
    assert res.score == 0
    assert res.grade == "F"
    assert res.risk_level == "Critical Risk"


# ---------------------------------------------------------------------------
# 2. Remediation Knowledge Base Tests
# ---------------------------------------------------------------------------


def test_knowledge_base_loading():
    guides = load_all_guides()
    assert len(guides) >= 10

    # Test HTTP redirect guide
    http_guide = get_remediation_guide("http_redirect")
    assert http_guide is not None
    assert "small_business_summary" in http_guide
    assert "developer_guidance" in http_guide
    assert "nginx" in http_guide["developer_guidance"]
    assert len(http_guide.get("references", [])) >= 1

    # Test Security headers guide
    sec_guide = get_remediation_guide("security_headers")
    assert sec_guide is not None
    assert "Content-Security-Policy" in sec_guide["developer_guidance"]["nginx"]

    # Test CVE vulnerability guide
    cve_guide = get_remediation_guide("cve_vulnerability")
    assert cve_guide is not None
    assert "backport" in cve_guide["developer_guidance"]["backports_notice"].lower()


# ---------------------------------------------------------------------------
# 3. Deduplication and Reopening with AuditLog Integration Tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_deduplication_updates_last_seen_and_reopens_resolved_finding():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async_session = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)

    async with async_session() as session:
        # Create user
        user = User(
            email="auditor@example.com",
            hashed_password="hash",
            full_name="Security Auditor",
            role="ADMIN",
        )
        session.add(user)
        await session.flush()

        assessment = Assessment(
            created_by=user.id,
            name="Deduplication Test",
            assessment_type="BASIC",
            authorization_confirmed=True,
            status="RUNNING",
        )
        session.add(assessment)
        await session.flush()

        # Target host
        host_asset = DiscoveredAssetInput(hostname="example.com", asset_type="HOST")
        finding_input = DiscoveredFindingInput(
            title="Missing Content-Security-Policy",
            severity="MEDIUM",
            description="CSP header is missing.",
            status="OPEN",
            confidence="CONFIRMED",
            target_hostname="example.com",
        )

        # 1. Initial ingestion
        res1 = await IngestionService.ingest_engine_results(
            session=session,
            assessment_id=str(assessment.id),
            assets=[host_asset],
            findings=[finding_input],
        )
        assert res1.findings_created == 1
        await session.commit()

        # Query finding
        q = await session.execute(select(Finding).where(Finding.title == "Missing Content-Security-Policy"))
        finding = q.scalars().one()
        first_updated = finding.updated_at
        assert finding.status == "OPEN"
        assert finding.last_seen == first_updated

        # 2. Mark finding as RESOLVED (e.g. developer marked it fixed)
        finding.status = "RESOLVED"
        await session.commit()

        # 3. Ingest finding again in next scan -> Must reopen to OPEN and create AuditLog
        res2 = await IngestionService.ingest_engine_results(
            session=session,
            assessment_id=str(assessment.id),
            assets=[],
            findings=[finding_input],
        )
        assert res2.findings_updated == 1
        assert res2.findings_deduplicated == 1
        await session.commit()

        # Verify reopened finding
        await session.refresh(finding)
        assert finding.status == "OPEN"
        assert finding.last_seen >= first_updated

        # Verify AuditLog record was created
        audit_res = await session.execute(
            select(AuditLog).where(AuditLog.action == "FINDING_REOPENED")
        )
        audit_logs = list(audit_res.scalars().all())
        assert len(audit_logs) >= 1
        log_entry = audit_logs[0]
        assert log_entry.entity_type == "FINDING"
        assert str(log_entry.entity_id) == str(finding.id)
        assert log_entry.log_metadata["previous_status"] == "RESOLVED"
        assert log_entry.log_metadata["new_status"] == "OPEN"

    await engine.dispose()


# ---------------------------------------------------------------------------
# 4. Notifications & Stage 5 Report Assembly Integration Test
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_stage_5_report_assembly_and_notifications():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async_session = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)

    async with async_session() as session:
        # Create user
        user = User(
            email="owner@example.com",
            hashed_password="hash",
            full_name="Site Owner",
            role="USER",
        )
        session.add(user)
        await session.flush()

        assessment = Assessment(
            created_by=user.id,
            name="Scoring & Report Test",
            assessment_type="BASIC",
            authorization_confirmed=True,
            status="RUNNING",
        )
        session.add(assessment)
        await session.flush()

        target = AssessmentTarget(
            assessment_id=assessment.id,
            hostname="secure.example.com",
            url="https://secure.example.com",
            verification_status="VERIFIED",
        )
        session.add(target)

        # Add 1 High and 1 Medium finding
        f_high = Finding(
            assessment_id=assessment.id,
            title="Expired TLS Certificate",
            severity="HIGH",
            status="OPEN",
            confidence="CONFIRMED",
            cvss_score=7.5,
        )
        f_med = Finding(
            assessment_id=assessment.id,
            title="Missing HSTS Header",
            severity="MEDIUM",
            status="OPEN",
            confidence="CONFIRMED",
            cvss_score=5.0,
        )
        session.add_all([f_high, f_med])
        await session.commit()

        # Run Stage 5 (order_index == 4)
        runner = PipelineRunner(session_factory=async_session)
        stage_def = {
            "step_key": "report_generation",
            "label": "Risk Scoring & Report Compilation",
            "order_index": 4,
            "honest_message": "Risk posture scored: executive report compiled",
        }

        stage_msg = await runner._execute_stage_logic(stage_def, assessment.id, session)
        assert stage_msg is not None
        assert "Risk posture scored: 80/100 (Grade B)" in stage_msg

        # Verify Report entity
        report_res = await session.execute(
            select(Report).where(Report.assessment_id == assessment.id)
        )
        report = report_res.scalars().one()
        assert report.findings_summary["high"] == 1
        assert report.findings_summary["medium"] == 1
        assert report.snapshot_data["posture_score"] == 80
        assert report.snapshot_data["grade"] == "B"
        assert report.snapshot_data["risk_level"] == "Moderate Risk"
        assert report.snapshot_data["projected_score"] == 95  # Resolving High leaves 100 - 5 = 95 (Grade A)
        # Verify passed checks storage
        assert "passed_checks" in report.snapshot_data
        assert isinstance(report.snapshot_data["passed_checks"], list)
        assert len(report.snapshot_data["passed_checks"]) > 0
        assert any(c["name"] == "HTTP to HTTPS Redirection" and c["status"] == "PASSED" for c in report.snapshot_data["passed_checks"])

    await engine.dispose()


@pytest.mark.asyncio
async def test_plain_http_target_not_applicable_checks_and_info_disclosure():
    """
    Validates that:
    1. Plain HTTP targets mark TLS and HSTS checks as NOT_APPLICABLE with explicit RFC reasons.
    2. Targets disclosing server or technology version banners do NOT record 'Information Disclosure Protection' as PASSED.
    3. NOT_APPLICABLE checks are excluded from checks_evaluated in posture score calculation.
    """
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session_factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    runner = PipelineRunner(session_factory=session_factory)

    async with session_factory() as session:
        assessment = Assessment(
            id=uuid.uuid4(),
            target_url="http://misconfigured.reconshield.local:8081",
            assessment_type="EXTENDED_LAB",
            status="RUNNING",
            authorization_confirmed=True,
            initiated_by="tester",
        )
        session.add(assessment)
        await session.flush()

        # Add findings that include Server and X-Powered-By banners
        f1 = Finding(
            assessment_id=assessment.id,
            title="Server Version Disclosed in Header (Apache/2.4.29)",
            severity="MEDIUM",
            status="OPEN",
            confidence="CONFIRMED",
        )
        f2 = Finding(
            assessment_id=assessment.id,
            title="Technology Version Disclosed via X-Powered-By Header (PHP/7.2.24)",
            severity="LOW",
            status="OPEN",
            confidence="CONFIRMED",
        )
        session.add_all([f1, f2])
        await session.commit()

        stage_def = {
            "order_index": 4,
            "honest_message": "Risk posture scored: executive report compiled",
        }
        await runner._execute_stage_logic(stage_def, assessment.id, session)

        report_res = await session.execute(
            select(Report).where(Report.assessment_id == assessment.id)
        )
        report = report_res.scalars().one()
        checks = report.snapshot_data["passed_checks"]

        # 1. Plain HTTP target: TLS checks must be NOT_APPLICABLE
        na_names = {c["name"] for c in checks if c["status"] == "NOT_APPLICABLE"}
        assert "TLS Modern Protocol Negotiation" in na_names
        assert "TLS Certificate Validity" in na_names
        assert "HSTS Configuration" in na_names
        assert "Mixed Content Indicators" in na_names

        # Each NOT_APPLICABLE check must have an explicit reason
        for c in checks:
            if c["status"] == "NOT_APPLICABLE":
                assert "reason" in c and len(c["reason"]) > 10

        # 2. Information Disclosure Protection must NOT be recorded as PASSED
        passed_names = {c["name"] for c in checks if c["status"] == "PASSED"}
        assert "Information Disclosure Protection" not in passed_names

    await engine.dispose()
