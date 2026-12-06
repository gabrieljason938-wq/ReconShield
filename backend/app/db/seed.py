import logging
import os
import secrets
from datetime import datetime, timedelta, timezone
from sqlalchemy import select
from backend.app.core.config import settings
from backend.app.core.security import hash_password
from backend.app.db.session import AsyncSessionLocal
from backend.app.models.assessment import Assessment
from backend.app.models.assessment_job import AssessmentJob
from backend.app.models.assessment_scope import AssessmentScope
from backend.app.models.assessment_step import AssessmentStep
from backend.app.models.assessment_target import AssessmentTarget
from backend.app.models.asset import Asset
from backend.app.models.audit_log import AuditLog
from backend.app.models.finding import Finding
from backend.app.models.notification import Notification
from backend.app.models.remediation import Remediation
from backend.app.models.report import Report
from backend.app.models.role import Role, RoleName
from backend.app.models.service import Service
from backend.app.models.user import User
from backend.app.models.vulnerability_reference import VulnerabilityReference
from backend.app.services.pipeline_runner import CANONICAL_STAGES
from backend.app.services.report_service import build_report_snapshot

logger = logging.getLogger("reconshield.seed")

ALLOWED_SEED_ENVIRONMENTS = {"development", "dev", "test", "testing"}


def _is_placeholder(value: str) -> bool:
    lowered = value.strip().lower()
    return (
        not lowered
        or (lowered.startswith("<") and lowered.endswith(">"))
        or "change_me" in lowered
        or "changeme" in lowered
        or "placeholder" in lowered
    )


def _resolve_seed_password(env_key: str) -> str:
    """
    Loads a development/test seed password from the environment.
    If unset or still a template placeholder, generates a random high-entropy password
    so no hardcoded default credentials ever exist in source code or runtime accounts.
    """
    raw = os.getenv(env_key, "").strip()
    if not _is_placeholder(raw):
        return raw
    return f"Rs!{secrets.token_urlsafe(18)}9a"


def _resolve_seed_email(env_key: str, default_email: str) -> str:
    raw = os.getenv(env_key, "").strip().lower()
    return raw if raw and "@" in raw else default_email


async def seed_database() -> None:
    """
    Seeds baseline roles, development/testing users, verified scopes, and sample data.
    Strictly disabled outside development/testing environments to prevent creating
    default accounts in production or staging.
    """
    app_env = (getattr(settings, "APP_ENV", None) or os.getenv("APP_ENV", "development")).strip().lower()
    if app_env not in ALLOWED_SEED_ENVIRONMENTS:
        logger.warning(
            "Refusing to run baseline seed_database() in non-development environment (APP_ENV=%s).",
            app_env,
        )
        return

    assessor_email = _resolve_seed_email("SEED_LEGACY_ASSESSOR_EMAIL", "jason.rivera@acmesecurity.io")
    admin_email = _resolve_seed_email("SEED_ADMIN_EMAIL", "admin@reconshield.io")
    viewer_email = _resolve_seed_email("SEED_VIEWER_EMAIL", "viewer@acmesecurity.io")

    assessor_password = _resolve_seed_password("SEED_ASSESSOR_PASSWORD")
    admin_password = _resolve_seed_password("SEED_ADMIN_PASSWORD")
    viewer_password = _resolve_seed_password("SEED_VIEWER_PASSWORD")

    async with AsyncSessionLocal() as session:
        # Check if already seeded
        existing_user = await session.execute(
            select(User).where(User.email.in_([assessor_email, admin_email]))
        )
        if existing_user.scalars().first() is not None:
            logger.info("Database already seeded. Skipping initial migration seed.")
            return

        logger.info("Seeding initial database state with verified baseline data...")
        now = datetime.now(timezone.utc)

        # ----------------------------------------------------------------------
        # 1. Roles (Idempotent seed/lookup)
        # ----------------------------------------------------------------------
        roles_map = {}
        for r_name in [RoleName.ADMIN, RoleName.ASSESSOR, RoleName.VIEWER]:
            stmt = select(Role).where(Role.name == r_name.value)
            role_res = await session.execute(stmt)
            role_obj = role_res.scalar_one_or_none()
            if not role_obj:
                role_obj = Role(
                    name=r_name.value,
                    description=f"{r_name.value} role permissions",
                )
                session.add(role_obj)
                await session.flush()
            roles_map[r_name.value] = role_obj

        # ----------------------------------------------------------------------
        # 2. Users (Credentials sourced from environment variables or CSPRNG)
        # ----------------------------------------------------------------------
        assessor = User(
            id="u-001",
            full_name="Jason Rivera",
            email=assessor_email,
            password_hash=hash_password(assessor_password),
            is_active=True,
            is_verified=True,
            created_at=now - timedelta(days=90),
            last_login_at=now - timedelta(hours=2),
            roles=[roles_map["ASSESSOR"]],
        )

        admin = User(
            id="u-002",
            full_name="System Administrator",
            email=admin_email,
            password_hash=hash_password(admin_password),
            is_active=True,
            is_verified=True,
            created_at=now - timedelta(days=120),
            last_login_at=now - timedelta(hours=5),
            roles=[roles_map["ADMIN"]],
        )

        viewer = User(
            id="u-003",
            full_name="Auditor Viewer",
            email=viewer_email,
            password_hash=hash_password(viewer_password),
            is_active=True,
            is_verified=True,
            created_at=now - timedelta(days=45),
            last_login_at=now - timedelta(days=1),
            roles=[roles_map["VIEWER"]],
        )

        session.add_all([assessor, admin, viewer])
        await session.flush()

        # ----------------------------------------------------------------------
        # 3. Assessment Scopes (Zero-Trust Verified Boundaries)
        # ----------------------------------------------------------------------
        scopes = [
            AssessmentScope(
                id="scp-001",
                pattern="demo.example.com",
                owner="Acme Security Corp",
                created_by=admin.id,
                verification_status="VERIFIED",
                scope_token="SCP-88219-AUTH (SOW Verified)",  # nosec: B106
                created_at=now - timedelta(days=60),
            ),
            AssessmentScope(
                id="scp-002",
                pattern="api.example.com",
                owner="Acme Security Corp",
                created_by=admin.id,
                verification_status="VERIFIED",
                scope_token="SCP-90124-AUTH (SOW Verified)",  # nosec: B106
                created_at=now - timedelta(days=50),
            ),
            AssessmentScope(
                id="scp-003",
                pattern="acmesecurity.io",
                owner="Acme Security Corp",
                created_by=admin.id,
                verification_status="VERIFIED",
                scope_token="SCP-10293-AUTH (Primary Domain)",  # nosec: B106
                created_at=now - timedelta(days=80),
            ),
            AssessmentScope(
                id="scp-004",
                pattern="reconshield.io",
                owner="ReconShield Global",
                created_by=admin.id,
                verification_status="VERIFIED",
                scope_token="SCP-00001-CORE (Platform Scope)",  # nosec: B106
                created_at=now - timedelta(days=120),
            ),
        ]
        session.add_all(scopes)
        await session.flush()

        # ----------------------------------------------------------------------
        # 4. Assets & Services
        # ----------------------------------------------------------------------
        ast1 = Asset(
            id="ast-001",
            hostname="demo.example.com",
            ip_address="198.51.100.45",
            asset_type="SUBDOMAIN",
            is_in_scope=True,
            risk_score=78,
            created_at=now - timedelta(days=30),
        )
        ast2 = Asset(
            id="ast-002",
            hostname="api.example.com",
            ip_address="198.51.100.46",
            asset_type="SUBDOMAIN",
            is_in_scope=True,
            risk_score=62,
            created_at=now - timedelta(days=25),
        )
        ast3 = Asset(
            id="ast-003",
            hostname="auth.example.com",
            ip_address="198.51.100.47",
            asset_type="SUBDOMAIN",
            is_in_scope=True,
            risk_score=45,
            created_at=now - timedelta(days=20),
        )
        ast4 = Asset(
            id="ast-004",
            hostname="staging.example.com",
            ip_address="198.51.100.48",
            asset_type="SUBDOMAIN",
            is_in_scope=False,
            risk_score=15,
            created_at=now - timedelta(days=15),
        )
        session.add_all([ast1, ast2, ast3, ast4])
        await session.flush()

        svc1 = Service(
            asset_id=ast1.id,
            name="Nginx",
            port=443,
            protocol="tcp",
            version="1.24.0",
            banner="nginx/1.24.0",
        )
        svc2 = Service(
            asset_id=ast1.id,
            name="HTTP",
            port=80,
            protocol="tcp",
            version="1.24.0",
        )
        svc3 = Service(
            asset_id=ast2.id,
            name="Envoy",
            port=443,
            protocol="tcp",
            version="1.28.1",
        )
        session.add_all([svc1, svc2, svc3])
        await session.flush()

        # ----------------------------------------------------------------------
        # 5. Assessments, Targets & Jobs
        # ----------------------------------------------------------------------
        a1 = Assessment(
            id="a-001",
            name="Quarterly Comprehensive Penetration Test",
            assessment_type="BASIC",
            status="COMPLETED",
            authorization_confirmed=True,
            started_at=now - timedelta(days=1, hours=3),
            completed_at=now - timedelta(days=1, hours=2),
            created_by=assessor.id,
        )
        t1 = AssessmentTarget(
            assessment=a1,
            url="https://demo.example.com",
            hostname="demo.example.com",
            protocol="https",
            port=443,
            scope_definition="demo.example.com SOW verified",
            authorization_confirmed=True,
            verification_token="rs-verify-demoexamplecom1234567890abcdef",  # nosec: B106
            verification_status="VERIFIED",
            verification_method="LAB_SCOPE",
            verified_at=now - timedelta(days=1, hours=4),
            verification_expires_at=now + timedelta(days=29),
        )
        j1 = AssessmentJob(
            assessment=a1,
            status="COMPLETED",
            attempts=1,
            queued_at=now - timedelta(days=1, hours=3, minutes=2),
            started_at=now - timedelta(days=1, hours=3),
            finished_at=now - timedelta(days=1, hours=2),
        )

        a2 = Assessment(
            id="a-002",
            name="API Gateway Route & Auth Review",
            assessment_type="BASIC",
            status="COMPLETED",
            authorization_confirmed=True,
            started_at=now - timedelta(days=3, hours=5),
            completed_at=now - timedelta(days=3, hours=4),
            created_by=assessor.id,
        )
        t2 = AssessmentTarget(
            assessment=a2,
            url="https://api.example.com",
            hostname="api.example.com",
            protocol="https",
            port=443,
            scope_definition="api.example.com SOW verified",
            authorization_confirmed=True,
            verification_token="rs-verify-apiexamplecom1234567890abcdef",  # nosec: B106
            verification_status="VERIFIED",
            verification_method="LAB_SCOPE",
            verified_at=now - timedelta(days=3, hours=6),
            verification_expires_at=now + timedelta(days=27),
        )
        j2 = AssessmentJob(
            assessment=a2,
            status="COMPLETED",
            attempts=1,
            queued_at=now - timedelta(days=3, hours=5, minutes=1),
            started_at=now - timedelta(days=3, hours=5),
            finished_at=now - timedelta(days=3, hours=4),
        )

        a3 = Assessment(
            id="a-003",
            name="Scheduled Pipeline Probe",
            assessment_type="EXTENDED_LAB",
            status="RUNNING",
            authorization_confirmed=True,
            started_at=now - timedelta(minutes=8),
            created_by=assessor.id,
        )
        t3 = AssessmentTarget(
            assessment=a3,
            url="https://demo.example.com",
            hostname="demo.example.com",
            protocol="https",
            port=443,
            scope_definition="demo.example.com",
            authorization_confirmed=True,
            verification_token="rs-verify-demoexamplelab123456789abcdef",  # nosec: B106
            verification_status="VERIFIED",
            verification_method="LAB_SCOPE",
            verified_at=now - timedelta(minutes=10),
            verification_expires_at=now + timedelta(days=30),
        )
        j3 = AssessmentJob(
            assessment=a3,
            status="RUNNING",
            attempts=1,
            queued_at=now - timedelta(minutes=9),
            started_at=now - timedelta(minutes=8),
            heartbeat_at=now,
        )

        # Seed real AssessmentStep records for seeded assessments
        for stage in CANONICAL_STAGES:
            # For a1 (COMPLETED)
            a1.steps.append(
                AssessmentStep(
                    assessment=a1,
                    step_key=stage["step_key"],
                    label=stage["label"],
                    state="completed",
                    message=stage["honest_message"],
                    order_index=stage["order_index"],
                    started_at=a1.started_at,
                    finished_at=a1.completed_at,
                    duration_seconds=12,
                )
            )
            # For a2 (COMPLETED)
            a2.steps.append(
                AssessmentStep(
                    assessment=a2,
                    step_key=stage["step_key"],
                    label=stage["label"],
                    state="completed",
                    message=stage["honest_message"],
                    order_index=stage["order_index"],
                    started_at=a2.started_at,
                    finished_at=a2.completed_at,
                    duration_seconds=10,
                )
            )
            # For a3 (RUNNING)
            idx = stage["order_index"]
            a3_state = "completed" if idx == 0 else ("in_progress" if idx == 1 else "pending")
            a3_msg = stage["honest_message"] if idx == 0 else (f"{stage['label']} in progress" if idx == 1 else None)
            a3.steps.append(
                AssessmentStep(
                    assessment=a3,
                    step_key=stage["step_key"],
                    label=stage["label"],
                    state=a3_state,
                    message=a3_msg,
                    order_index=stage["order_index"],
                    started_at=a3.started_at if a3_state in ("completed", "in_progress") else None,
                    finished_at=(a3.started_at + timedelta(minutes=2)) if (a3_state == "completed" and a3.started_at) else None,
                    duration_seconds=120 if a3_state == "completed" else None,
                )
            )

        session.add_all([a1, t1, j1, a2, t2, j2, a3, t3, j3])
        await session.flush()

        # ----------------------------------------------------------------------
        # 6. Findings, References & Remediations
        # ----------------------------------------------------------------------
        f1 = Finding(
            id="f-001",
            assessment_id=a1.id,
            asset_id=ast1.id,
            service_id=svc1.id,
            title="HTTP/2 Rapid Reset Denial of Service (RST_STREAM Flooding)",
            description="Server accepted rapid stream multiplexing without throttling.",
            severity="CRITICAL",
            status="OPEN",
            confidence="CONFIRMED",
            cvss_score=8.8,
            evidence="Server responded to rapid stream multiplexing without thresholds.",
            created_at=now - timedelta(days=1, hours=2, minutes=30),
        )
        ref1 = VulnerabilityReference(
            finding=f1,
            cve_id="CVE-2023-44487",
            affected_versions="Nginx < 1.25.3",
            reference_url="https://nvd.nist.gov/vuln/detail/CVE-2023-44487",
        )
        rem1 = Remediation(
            finding=f1,
            assigned_to=assessor.id,
            due_date=now + timedelta(days=7),
            resolution_notes="Update Nginx reverse proxy to version 1.25.3 or higher.",
        )

        f2 = Finding(
            id="f-002",
            assessment_id=a1.id,
            asset_id=ast1.id,
            service_id=svc1.id,
            title="Improper Input Sanitization in Search Query Endpoint",
            description="Payload reflected unfiltered in JSON response body.",
            severity="HIGH",
            status="IN_PROGRESS",
            confidence="CONFIRMED",
            cvss_score=7.5,
            evidence="Payload <script>alert(1)</script> reflected in response.",
            created_at=now - timedelta(days=1, hours=2, minutes=20),
        )
        ref2 = VulnerabilityReference(
            finding=f2,
            cve_id="CVE-2024-21413",
            reference_url="https://owasp.org/www-community/attacks/xss/",
        )
        rem2 = Remediation(
            finding=f2,
            assigned_to=assessor.id,
            due_date=now + timedelta(days=14),
            resolution_notes="Apply contextual HTML/JSON entity encoding.",
        )

        f3 = Finding(
            id="f-003",
            assessment_id=a1.id,
            asset_id=ast1.id,
            service_id=svc1.id,
            title="Missing HTTP Strict Transport Security (HSTS) Header",
            description="Response header Strict-Transport-Security was missing.",
            severity="MEDIUM",
            status="RESOLVED",
            confidence="CONFIRMED",
            cvss_score=5.3,
            evidence="Header missing in TLS handshake response.",
            created_at=now - timedelta(days=1, hours=2, minutes=10),
        )
        ref3 = VulnerabilityReference(
            finding=f3,
            reference_url="https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Strict-Transport-Security",
        )
        rem3 = Remediation(
            finding=f3,
            assigned_to=assessor.id,
            resolved_at=now - timedelta(hours=6),
            resolution_notes="Strict-Transport-Security header configured and deployed.",
        )

        f4 = Finding(
            id="f-004",
            assessment_id=a2.id,
            asset_id=ast2.id,
            service_id=svc3.id,
            title="Broken Object Level Authorization (BOLA) in User Profile API",
            description="Token A read profile attributes belonging to user token B.",
            severity="HIGH",
            status="OPEN",
            confidence="CONFIRMED",
            cvss_score=8.1,
            evidence="Horizontal privilege escalation verified on /users/{id}/profile.",
            created_at=now - timedelta(days=3, hours=4, minutes=30),
        )
        ref4 = VulnerabilityReference(
            finding=f4,
            reference_url="https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/",
        )
        rem4 = Remediation(
            finding=f4,
            assigned_to=assessor.id,
            due_date=now + timedelta(days=10),
            resolution_notes="Implement server-side ownership validation.",
        )

        f5 = Finding(
            id="f-005",
            assessment_id=a2.id,
            asset_id=ast2.id,
            service_id=svc3.id,
            title="Rate Limiting Bypass via IP Spoofing Headers",
            description="API honored client-supplied X-Forwarded-For headers.",
            severity="MEDIUM",
            status="OPEN",
            confidence="CONFIRMED",
            cvss_score=6.1,
            evidence="Rate limiting counter reset via spoofed headers.",
            created_at=now - timedelta(days=3, hours=4, minutes=15),
        )
        ref5 = VulnerabilityReference(
            finding=f5,
            reference_url="https://owasp.org/API-Security/editions/2023/en/0xa4-unrestricted-resource-consumption/",
        )
        rem5 = Remediation(
            finding=f5,
            assigned_to=assessor.id,
            due_date=now + timedelta(days=21),
            resolution_notes="Strip client-supplied X-Forwarded-For headers at gateway.",
        )

        session.add_all([f1, ref1, rem1, f2, ref2, rem2, f3, ref3, rem3, f4, ref4, rem4, f5, ref5, rem5])
        await session.flush()

        # ----------------------------------------------------------------------
        # 7. Reports
        # ----------------------------------------------------------------------
        rep1 = Report(
            id="rep-001",
            assessment_id=a1.id,
            report_number="RS-2026-0024",
            generated_by=assessor.id,
            summary="Quarterly comprehensive penetration test of perimeter web services.",
            findings_summary={"CRITICAL": 1, "HIGH": 1, "MEDIUM": 1, "LOW": 0, "INFO": 0},
            snapshot_data=build_report_snapshot(
                assessment=a1,
                findings=[f1, f2, f3],
                user_id=str(assessor.id),
                summary="Quarterly comprehensive penetration test of perimeter web services.",
            ),
            download_url=f"/reports/{a1.id}/export",
            created_at=a1.completed_at or now,
        )
        rep2 = Report(
            id="rep-002",
            assessment_id=a2.id,
            report_number="RS-2026-0023",
            generated_by=assessor.id,
            summary="API Gateway route fuzzing and JWT authorization boundary review.",
            findings_summary={"CRITICAL": 0, "HIGH": 1, "MEDIUM": 1, "LOW": 0, "INFO": 0},
            snapshot_data=build_report_snapshot(
                assessment=a2,
                findings=[f4, f5],
                user_id=str(assessor.id),
                summary="API Gateway route fuzzing and JWT authorization boundary review.",
            ),
            download_url=f"/reports/{a2.id}/export",
            created_at=a2.completed_at or now,
        )
        session.add_all([rep1, rep2])
        await session.flush()

        # ----------------------------------------------------------------------
        # 8. Notifications
        # ----------------------------------------------------------------------
        n1 = Notification(
            id="n-001",
            user_id=assessor.id,
            type="ASSESSMENT_COMPLETED",
            title="Assessment Completed",
            message="Assessment RS-2026-0024 on demo.example.com finished with 1 Critical finding.",
            is_read=False,
            notification_metadata={"resource_id": str(a1.id), "resource_type": "Assessment"},
            created_at=now - timedelta(days=1, hours=2),
        )
        n2 = Notification(
            id="n-002",
            user_id=assessor.id,
            type="HIGH_RISK_FINDING",
            title="Critical Vulnerability Detected",
            message="HTTP/2 Rapid Reset DoS (CVE-2023-44487) flagged on demo.example.com.",
            is_read=False,
            notification_metadata={"resource_id": str(f1.id), "resource_type": "Finding"},
            created_at=now - timedelta(days=1, hours=2, minutes=30),
        )
        n3 = Notification(
            id="n-003",
            user_id=assessor.id,
            type="SYSTEM",
            title="Report Generated",
            message="Executive PDF and CSV exports for RS-2026-0024 are ready for download.",
            is_read=True,
            notification_metadata={"resource_id": str(rep1.id), "resource_type": "Report"},
            created_at=now - timedelta(days=1, hours=2),
        )
        session.add_all([n1, n2, n3])
        await session.flush()

        # ----------------------------------------------------------------------
        # 9. Audit Logs
        # ----------------------------------------------------------------------
        audit_entries = [
            AuditLog(
                id="aud-init-01",
                user_id=assessor.id,
                action="CREATE_ASSESSMENT",
                entity_type="Assessment",
                entity_id=str(a2.id),
                log_metadata={"targetUrl": a2.target_url, "profile": a2.profile},
                ip_address="192.168.1.104",
                created_at=now - timedelta(days=3, hours=5),
            ),
            AuditLog(
                id="aud-init-02",
                user_id=assessor.id,
                action="CREATE_ASSESSMENT",
                entity_type="Assessment",
                entity_id=str(a1.id),
                log_metadata={"targetUrl": a1.target_url, "profile": a1.profile},
                ip_address="192.168.1.104",
                created_at=now - timedelta(days=1, hours=3),
            ),
            AuditLog(
                id="aud-init-03",
                user_id=assessor.id,
                action="UPDATE_FINDING_STATUS",
                entity_type="Finding",
                entity_id=str(f3.id),
                log_metadata={"status": "remediated", "notes": "HSTS header verified in production."},
                ip_address="192.168.1.104",
                created_at=now - timedelta(hours=6),
            ),
            AuditLog(
                id="aud-init-04",
                user_id=assessor.id,
                action="CREATE_ASSESSMENT",
                entity_type="Assessment",
                entity_id=str(a3.id),
                log_metadata={"targetUrl": a3.target_url, "profile": a3.profile},
                ip_address="192.168.1.104",
                created_at=now - timedelta(minutes=8),
            ),
        ]
        session.add_all(audit_entries)

        await session.commit()
        logger.info("Database seeding successfully completed with relational models.")
