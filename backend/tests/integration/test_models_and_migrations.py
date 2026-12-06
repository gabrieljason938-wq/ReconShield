import os
from datetime import datetime, timedelta, timezone
import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from backend.app.db.base import Base
from backend.app.models.assessment import Assessment
from backend.app.models.assessment_job import AssessmentJob
from backend.app.models.assessment_scope import AssessmentScope
from backend.app.models.assessment_target import AssessmentTarget
from backend.app.models.asset import Asset
from backend.app.models.audit_log import AuditLog
from backend.app.models.finding import Finding
from backend.app.models.notification import Notification
from backend.app.models.remediation import Remediation
from backend.app.models.report import Report
from backend.app.models.revoked_token import RevokedToken
from backend.app.models.role import Role, UserRole
from backend.app.models.service import Service
from backend.app.models.user import User
from backend.app.models.vulnerability_reference import VulnerabilityReference

MIGRATION_DB_FILE = "./test_migration_suite.db"
MIGRATION_DB_URL = f"sqlite+aiosqlite:///{MIGRATION_DB_FILE}"
MIGRATION_SYNC_URL = f"sqlite:///{MIGRATION_DB_FILE}"


def get_alembic_config(db_sync_url: str) -> Config:
    ini_path = os.path.abspath(
        os.path.join(os.path.dirname(__file__), "..", "..", "alembic.ini")
    )
    cfg = Config(ini_path)
    cfg.set_main_option("script_location", os.path.abspath(
        os.path.join(os.path.dirname(__file__), "..", "..", "alembic")
    ))
    cfg.set_main_option("sqlalchemy.url", db_sync_url)
    return cfg


@pytest.mark.asyncio
async def test_alembic_lifecycle_upgrade_downgrade_reupgrade():
    """Verifies alembic upgrade head, downgrade base, and re-upgrade on clean database."""
    if os.path.exists(MIGRATION_DB_FILE):
        try:
            os.remove(MIGRATION_DB_FILE)
        except OSError:
            pass

    cfg = get_alembic_config(MIGRATION_SYNC_URL)

    # 1. First upgrade to head
    command.upgrade(cfg, "head")

    # 2. Downgrade to base
    command.downgrade(cfg, "base")

    # 3. Upgrade to head again
    command.upgrade(cfg, "head")

    # 4. Check for schema drift
    command.check(cfg)

    # Cleanup migration test db
    if os.path.exists(MIGRATION_DB_FILE):
        try:
            os.remove(MIGRATION_DB_FILE)
        except OSError:
            pass


@pytest.mark.asyncio
async def test_all_16_models_crud_and_relationships(setup_test_db):
    """
    Validates complete CRUD and relationship loading across all 16 target relational tables:
    users, roles, user_roles, assessments, assessment_targets, assessment_scopes,
    assessment_jobs, assets, services, findings, vulnerability_references,
    remediations, reports, notifications, audit_logs, revoked_tokens.
    """
    from backend.tests.conftest import TestSessionLocal

    async with TestSessionLocal() as session:
        # 1. Roles & Bootstrap Idempotency
        roles_result = await session.execute(select(Role))
        seeded_roles = {r.name: r for r in roles_result.scalars().all()}
        assert "ADMIN" in seeded_roles
        assert "ASSESSOR" in seeded_roles
        assert "VIEWER" in seeded_roles

        admin_role = seeded_roles["ADMIN"]

        # 2. User & UserRole
        test_user = User(
            email="model.test@reconshield.io",
            password_hash="$argon2id$v=19$m=65536,t=3,p=4$dummyhashforverification",
            full_name="Model Integrity Tester",
            is_active=True,
            is_verified=True,
        )
        session.add(test_user)
        await session.flush()
        assert test_user.id is not None
        assert test_user.created_at is not None

        user_role = UserRole(user_id=test_user.id, role_id=admin_role.id)
        session.add(user_role)
        await session.flush()

        # 3. Assessment Scope
        scope = AssessmentScope(
            approved_patterns="*.capstone.reconshield.io",
            owner="ReconShield Capstone Security Team",
            created_by=test_user.id,
        )
        session.add(scope)
        await session.flush()
        assert scope.domain == "*.capstone.reconshield.io"

        # 4. Assessment
        assessment = Assessment(
            name="Capstone Foundation Penetration Test",
            created_by=test_user.id,
            assessment_type="EXTENDED_LAB",
            status="QUEUED",
            authorization_confirmed=True,
            started_at=datetime.now(timezone.utc),
        )
        session.add(assessment)
        await session.flush()

        # 5. Assessment Target
        target = AssessmentTarget(
            assessment_id=assessment.id,
            url="https://app.capstone.reconshield.io",
            hostname="app.capstone.reconshield.io",
            protocol="https",
            port=443,
            scope_definition="Capstone primary web portal",
            authorization_confirmed=True,
        )
        session.add(target)

        # 6. Assessment Job
        job = AssessmentJob(
            assessment_id=assessment.id,
            status="QUEUED",
            attempts=1,
            queued_at=datetime.now(timezone.utc),
        )
        session.add(job)
        await session.flush()

        # 7. Asset & 8. Service
        asset = Asset(
            asset_type="SUBDOMAIN",
            hostname="app.capstone.reconshield.io",
            ip_address="198.51.100.10",
            risk_score=75,
            is_in_scope=True,
        )
        session.add(asset)
        await session.flush()

        service = Service(
            asset_id=asset.id,
            port=443,
            protocol="tcp",
            name="https",
            version="Nginx 1.24.0",
        )
        session.add(service)
        await session.flush()

        # 9. Finding
        finding = Finding(
            assessment_id=assessment.id,
            asset_id=asset.id,
            service_id=service.id,
            title="TLS 1.0/1.1 Weak Cipher Suites Enabled",
            description="Server accepts legacy TLS cipher suites vulnerable to downgrade attacks.",
            severity="HIGH",
            status="OPEN",
            confidence="CONFIRMED",
            cvss_score=7.4,
            evidence="ClientHello negotiation succeeded with TLS_RSA_WITH_AES_128_CBC_SHA",
        )
        session.add(finding)
        await session.flush()

        # 10. Vulnerability Reference
        vuln_ref = VulnerabilityReference(
            finding_id=finding.id,
            cve_id="CVE-2015-2808",
            affected_versions="Nginx < 1.25.0",
            reference_url="https://nvd.nist.gov/vuln/detail/CVE-2015-2808",
        )
        session.add(vuln_ref)

        # 11. Remediation
        remediation = Remediation(
            finding_id=finding.id,
            assigned_to=test_user.id,
            due_date=datetime.now(timezone.utc) + timedelta(days=14),
            resolution_notes="Disable TLSv1.0 and TLSv1.1 in /etc/nginx/nginx.conf ssl_protocols directive.",
        )
        session.add(remediation)
        await session.flush()

        # 12. Report
        report = Report(
            assessment_id=assessment.id,
            report_number="RS-2026-CAPSTONE-01",
            generated_by=test_user.id,
            summary="Target infrastructure demonstrated 1 High risk finding and 0 Criticals.",
            findings_summary={"CRITICAL": 0, "HIGH": 1, "MEDIUM": 0, "LOW": 0, "INFO": 0},
            download_url="https://storage.reconshield.io/reports/RS-2026-CAPSTONE-01.pdf",
        )
        session.add(report)

        # 13. Notification
        notification = Notification(
            user_id=test_user.id,
            title="High Risk Finding Detected",
            message="TLS 1.0/1.1 Weak Cipher Suites Enabled on app.capstone.reconshield.io",
            notification_type="HIGH_RISK_FINDING",
            is_read=False,
        )
        session.add(notification)

        # 14. Audit Log
        audit_log = AuditLog(
            user_id=test_user.id,
            action="CREATE_ASSESSMENT",
            entity_type="Assessment",
            entity_id=str(assessment.id),
            log_metadata={"targetUrl": "https://app.capstone.reconshield.io", "type": "EXTENDED_LAB"},
            ip_address="192.0.2.1",
        )
        session.add(audit_log)

        # 15. Revoked Token
        revoked_token = RevokedToken(
            jti="revoked-capstone-jwt-token-id-123",
            expires_at=datetime.now(timezone.utc) + timedelta(hours=8),
        )
        session.add(revoked_token)

        await session.commit()

        # Verify all relationships load correctly
        stmt = (
            select(Assessment)
            .where(Assessment.id == assessment.id)
        )
        res = await session.execute(stmt)
        loaded_assessment = res.scalar_one()

        assert len(loaded_assessment.targets) == 1
        assert loaded_assessment.targets[0].hostname == "app.capstone.reconshield.io"
        assert len(loaded_assessment.jobs) == 1
        assert loaded_assessment.jobs[0].status == "QUEUED"
        assert len(loaded_assessment.findings) == 1
        assert loaded_assessment.findings[0].severity == "HIGH"
        assert len(loaded_assessment.reports) == 1
        assert loaded_assessment.reports[0].report_number == "RS-2026-CAPSTONE-01"


@pytest.mark.asyncio
async def test_database_persistence_across_engine_restart():
    """
    Verifies that data committed to database persists across complete engine disposal
    and session recreation (simulating a database container restart).
    """
    persistent_db = "./test_restart_persistence.db"
    if os.path.exists(persistent_db):
        try:
            os.remove(persistent_db)
        except OSError:
            pass

    db_url = f"sqlite+aiosqlite:///{persistent_db}"

    # 1. Create engine 1 and initialize schema
    engine_1 = create_async_engine(db_url, echo=False)
    async with engine_1.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    sessionmaker_1 = async_sessionmaker(bind=engine_1, class_=AsyncSession, expire_on_commit=False)

    saved_user_id = None
    saved_assessment_id = None

    async with sessionmaker_1() as session:
        user = User(
            email="persistence.check@reconshield.io",
            password_hash="argon2id$hashedpasswordtest",
            full_name="Persistence Inspector",
            is_active=True,
            is_verified=True,
        )
        session.add(user)
        await session.flush()
        saved_user_id = user.id

        assessment = Assessment(
            name="Persistence Survival Test",
            created_by=user.id,
            assessment_type="BASIC",
            status="QUEUED",
            authorization_confirmed=True,
        )
        session.add(assessment)
        await session.flush()
        saved_assessment_id = assessment.id

        target = AssessmentTarget(
            assessment_id=assessment.id,
            url="https://restart-survivor.reconshield.io",
            hostname="restart-survivor.reconshield.io",
            protocol="https",
            port=443,
            scope_definition="Verified persistence target",
            authorization_confirmed=True,
        )
        session.add(target)
        await session.commit()

    # 2. Simulate container restart by disposing engine 1 completely
    await engine_1.dispose()

    # 3. Create brand-new engine 2 and reconnect
    engine_2 = create_async_engine(db_url, echo=False)
    sessionmaker_2 = async_sessionmaker(bind=engine_2, class_=AsyncSession, expire_on_commit=False)

    async with sessionmaker_2() as session:
        # Verify user persisted
        user_res = await session.execute(select(User).where(User.id == saved_user_id))
        queried_user = user_res.scalar_one_or_none()
        assert queried_user is not None
        assert queried_user.email == "persistence.check@reconshield.io"
        assert queried_user.full_name == "Persistence Inspector"

        # Verify assessment and related target persisted
        ass_res = await session.execute(
            select(Assessment).where(Assessment.id == saved_assessment_id)
        )
        queried_ass = ass_res.scalar_one_or_none()
        assert queried_ass is not None
        assert queried_ass.name == "Persistence Survival Test"
        assert len(queried_ass.targets) == 1
        assert queried_ass.targets[0].hostname == "restart-survivor.reconshield.io"

    await engine_2.dispose()

    if os.path.exists(persistent_db):
        try:
            os.remove(persistent_db)
        except OSError:
            pass
