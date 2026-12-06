#!/usr/bin/env python3
"""
scripts/seed_dev.py
Idempotent development database seeder for ReconShield.

Capabilities:
1. Refuses to run if APP_ENV is set to 'production'.
2. Idempotently creates or updates the three standard development accounts:
   - Administrator (admin)
   - Security Assessor (assessor)
   - Read-only Auditor (viewer)
3. Passwords are sourced from environment variables (SEED_ADMIN_PASSWORD,
   SEED_ASSESSOR_PASSWORD, SEED_VIEWER_PASSWORD) or securely generated and
   printed to stdout once.
4. With the explicit '--with-demo' flag, creates a small set of synthetic
   demonstration records whose names and descriptions begin with 'DEMO DATA'.
   Never queries any external host or mixes demo records with real assessment data.
"""

import argparse
import asyncio
import os
import secrets
import string
import sys
import uuid
from datetime import datetime, timedelta, timezone
from typing import Dict, Optional, Tuple

# Set Windows Selector event loop policy if running on Windows
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

# Refuse to run immediately if APP_ENV is set to anything other than development/testing
raw_env = os.getenv("APP_ENV", "development").strip().lower()
if raw_env not in ("development", "dev", "test", "testing"):
    print(
        f"ERROR: scripts/seed_dev.py cannot be run in non-development environment (APP_ENV={raw_env}). Aborting.",
        file=sys.stderr,
    )
    sys.exit(1)

# Ensure root directory is on PYTHONPATH
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from sqlalchemy import select
from backend.app.core.config import settings
from backend.app.core.security import hash_password, validate_password_policy
from backend.app.db.base import Base
from backend.app.db.session import AsyncSessionLocal, async_engine
from backend.app.models.assessment import Assessment, AssessmentStatus, AssessmentType
from backend.app.models.assessment_job import AssessmentJob, JobStatus
from backend.app.models.assessment_scope import AssessmentScope
from backend.app.models.assessment_target import AssessmentTarget
from backend.app.models.asset import Asset, AssetType
from backend.app.models.finding import Finding, FindingSeverity, FindingStatus
from backend.app.models.notification import Notification, NotificationType
from backend.app.models.report import Report
from backend.app.models.role import Role, RoleName
from backend.app.models.service import Service
from backend.app.models.user import User


def generate_compliant_password(length: int = 16) -> str:
    """Generates a secure password complying with the platform password policy."""
    uppers = string.ascii_uppercase
    lowers = string.ascii_lowercase
    digits = string.digits
    specials = "!@#$%^&*-_=+"
    all_chars = uppers + lowers + digits + specials

    # Ensure at least one character from each required category
    password_chars = [
        secrets.choice(uppers),
        secrets.choice(lowers),
        secrets.choice(digits),
        secrets.choice(specials),
    ]
    # Fill remaining characters
    password_chars += [secrets.choice(all_chars) for _ in range(max(length - 4, 8))]
    secrets.SystemRandom().shuffle(password_chars)
    password = "".join(password_chars)

    valid, err = validate_password_policy(password)
    if not valid:
        return f"RS_{secrets.token_hex(4)}!Aa1"
    return password


async def seed_roles(session) -> Dict[str, Role]:
    """Ensures baseline roles (ADMIN, ASSESSOR, VIEWER) exist in the database."""
    roles_map: Dict[str, Role] = {}
    role_descriptions = {
        RoleName.ADMIN: "System Administrator with full platform configuration privileges",
        RoleName.ASSESSOR: "Security Assessor authorized to run scoped evaluations",
        RoleName.VIEWER: "Read-only auditor with access to reports and findings",
    }

    for role_enum in [RoleName.ADMIN, RoleName.ASSESSOR, RoleName.VIEWER]:
        stmt = select(Role).where(Role.name == role_enum.value)
        result = await session.execute(stmt)
        role = result.scalar_one_or_none()
        if not role:
            role = Role(
                name=role_enum.value,
                description=role_descriptions[role_enum],
            )
            session.add(role)
            await session.flush()
        roles_map[role_enum.value] = role

    return roles_map


async def seed_users(
    session, roles_map: Dict[str, Role]
) -> Tuple[Dict[str, User], Dict[str, Tuple[str, bool]]]:
    """
    Idempotently seeds development users.
    Returns:
      users_map: dict of role_name -> User
      credentials: dict of role_name -> (password, was_generated)
    """
    now = datetime.now(timezone.utc)
    configs = [
        {
            "role_name": RoleName.ADMIN.value,
            "default_email": "admin@reconshield.io",
            "env_email_key": "SEED_ADMIN_EMAIL",
            "env_pass_key": "SEED_ADMIN_PASSWORD",
            "full_name": "System Administrator",
        },
        {
            "role_name": RoleName.ASSESSOR.value,
            "default_email": "assessor@reconshield.io",
            "env_email_key": "SEED_ASSESSOR_EMAIL",
            "env_pass_key": "SEED_ASSESSOR_PASSWORD",
            "full_name": "Security Assessor",
        },
        {
            "role_name": RoleName.VIEWER.value,
            "default_email": "viewer@reconshield.io",
            "env_email_key": "SEED_VIEWER_EMAIL",
            "env_pass_key": "SEED_VIEWER_PASSWORD",
            "full_name": "Auditor Viewer",
        },
    ]

    users_map: Dict[str, User] = {}
    credentials: Dict[str, Tuple[str, bool]] = {}

    for cfg in configs:
        role_name = cfg["role_name"]
        email = os.getenv(cfg["env_email_key"], cfg["default_email"]).strip().lower()
        role = roles_map[role_name]

        # Check if user already exists
        stmt = select(User).where(User.email == email)
        result = await session.execute(stmt)
        user = result.scalar_one_or_none()

        env_pass = os.getenv(cfg["env_pass_key"], "").strip()
        is_placeholder = (
            not env_pass
            or (env_pass.startswith("<") and env_pass.endswith(">"))
            or "change_me" in env_pass.lower()
            or "placeholder" in env_pass.lower()
        )
        if not is_placeholder:
            password = env_pass
            was_generated = False
        else:
            password = generate_compliant_password()
            was_generated = True

        # Validate password policy
        valid, err = validate_password_policy(password)
        if not valid:
            password = generate_compliant_password()
            was_generated = True

        credentials[role_name] = (password, was_generated)

        if user:
            # Ensure assigned role matches
            if role not in user.roles:
                user.roles.append(role)
            users_map[role_name] = user
        else:
            # Create new user
            user = User(
                email=email,
                full_name=cfg["full_name"],
                password_hash=hash_password(password),
                is_active=True,
                is_verified=True,
                created_at=now,
                last_login_at=None,
                roles=[role],
            )
            session.add(user)
            await session.flush()
            users_map[role_name] = user

    return users_map, credentials


async def seed_demo_data(session, users_map: Dict[str, User]) -> None:
    """
    Creates synthetic demonstration records for interface testing.
    All demo entities are strictly prefixed with 'DEMO DATA' and use RFC reserved
    domain/documentation IPs, ensuring zero impact on external systems.
    """
    now = datetime.now(timezone.utc)
    admin_user = users_map[RoleName.ADMIN.value]
    assessor_user = users_map[RoleName.ASSESSOR.value]

    demo_domain = "demo-lab.reconshield.internal"
    demo_ip = "192.0.2.10"  # RFC 5737 TEST-NET-1 (Safe Documentation IP)

    # 1. Demo Scope
    stmt_scope = select(AssessmentScope).where(AssessmentScope.pattern == demo_domain)
    scope_res = await session.execute(stmt_scope)
    scope = scope_res.scalar_one_or_none()

    if not scope:
        scope = AssessmentScope(
            pattern=demo_domain,
            owner="DEMO DATA - Authorized Laboratory Scope",
            created_by=admin_user.id,
            verification_status="VERIFIED",
            scope_token="DEMO DATA - SCP-DEMO-2026-TOKEN",
            created_at=now - timedelta(days=7),
        )
        session.add(scope)
        await session.flush()

    # 2. Demo Asset
    stmt_asset = select(Asset).where(Asset.hostname == demo_domain)
    asset_res = await session.execute(stmt_asset)
    asset = asset_res.scalar_one_or_none()

    if not asset:
        asset = Asset(
            hostname=demo_domain,
            ip_address=demo_ip,
            asset_type=AssetType.DOMAIN.value,
            risk_score=42,
            is_in_scope=True,
            created_at=now - timedelta(days=7),
        )
        session.add(asset)
        await session.flush()

    # 3. Demo Service
    stmt_svc = select(Service).where(
        Service.asset_id == asset.id, Service.port == 443, Service.protocol == "tcp"
    )
    svc_res = await session.execute(stmt_svc)
    service = svc_res.scalar_one_or_none()

    if not service:
        service = Service(
            asset_id=asset.id,
            name="DEMO DATA - HTTPS Service",
            port=443,
            protocol="tcp",
            version="DEMO DATA - OpenSSL/1.1.1u",
            banner="DEMO DATA - Nginx / ReconShield Lab Server",
            created_at=now - timedelta(days=7),
        )
        session.add(service)
        await session.flush()

    # 4. Demo Assessment
    demo_asm_name = "DEMO DATA - Authorized Demonstration Security Scan"
    stmt_asm = select(Assessment).where(Assessment.name == demo_asm_name)
    asm_res = await session.execute(stmt_asm)
    assessment = asm_res.scalar_one_or_none()

    if not assessment:
        assessment = Assessment(
            name=demo_asm_name,
            created_by=assessor_user.id,
            assessment_type=AssessmentType.BASIC.value,
            status=AssessmentStatus.COMPLETED.value,
            authorization_confirmed=True,
            started_at=now - timedelta(days=1),
            completed_at=now - timedelta(days=1, minutes=-15),
            created_at=now - timedelta(days=1),
        )
        session.add(assessment)
        await session.flush()

        # Assessment Target
        target = AssessmentTarget(
            assessment_id=assessment.id,
            url=f"https://{demo_domain}",
            hostname=demo_domain,
            protocol="https",
            port=443,
            scope_definition="DEMO DATA - Lab Scope",
            authorization_confirmed=True,
            created_at=now - timedelta(days=1),
        )
        session.add(target)

        # Assessment Job
        job = AssessmentJob(
            assessment_id=assessment.id,
            status=JobStatus.COMPLETED.value,
            attempts=1,
            queued_at=now - timedelta(days=1),
            started_at=now - timedelta(days=1),
            finished_at=now - timedelta(days=1, minutes=-15),
        )
        session.add(job)

        # 5. Demo Findings
        fnd1 = Finding(
            assessment_id=assessment.id,
            asset_id=asset.id,
            service_id=service.id,
            title="DEMO DATA - Missing Strict-Transport-Security (HSTS) Header",
            description=(
                "DEMO DATA - The test endpoint does not send the Strict-Transport-Security "
                "header, allowing potential protocol downgrade and cookie interception attacks."
            ),
            severity=FindingSeverity.LOW.value,
            status=FindingStatus.OPEN.value,
            confidence="CONFIRMED",
            cvss_score=3.5,
            evidence="DEMO DATA - Headers inspected: Server: nginx. HSTS header was absent.",
            created_at=now - timedelta(days=1),
        )

        fnd2 = Finding(
            assessment_id=assessment.id,
            asset_id=asset.id,
            service_id=service.id,
            title="DEMO DATA - Deprecated TLS 1.0/1.1 Protocols Enabled",
            description=(
                "DEMO DATA - The cryptographic endpoint permits connections using legacy TLS 1.0 "
                "and TLS 1.1 protocol versions vulnerable to cryptographic weaknesses."
            ),
            severity=FindingSeverity.MEDIUM.value,
            status=FindingStatus.OPEN.value,
            confidence="CONFIRMED",
            cvss_score=5.3,
            evidence="DEMO DATA - Handshake negotiated TLSv1.0 (Cipher: ECDHE-RSA-AES128-SHA).",
            created_at=now - timedelta(days=1),
        )
        session.add_all([fnd1, fnd2])
        await session.flush()

        # 6. Demo Report
        report = Report(
            assessment_id=assessment.id,
            report_number="DEMO DATA - RS-REP-2026-DEMO-01",
            generated_by=assessor_user.id,
            summary=(
                "DEMO DATA - Demonstration executive report detailing baseline findings "
                "for the authorized lab target demo-lab.reconshield.internal."
            ),
            findings_summary={"LOW": 1, "MEDIUM": 1, "total": 2},
            snapshot_data={
                "metadata": {
                    "assessment_name": demo_asm_name,
                    "target_url": f"https://{demo_domain}",
                    "generated_at": now.isoformat(),
                },
                "findings_by_severity": {"counts": {"LOW": 1, "MEDIUM": 1}},
            },
            created_at=now - timedelta(days=1),
        )
        session.add(report)

        # 7. Demo Notification
        notification = Notification(
            user_id=assessor_user.id,
            type=NotificationType.ASSESSMENT_COMPLETED.value,
            title="DEMO DATA - Assessment Completed",
            message=f"DEMO DATA - Baseline scan for {demo_domain} has finished.",
            is_read=False,
            notification_metadata={
                "assessment_id": str(assessment.id),
                "target": f"https://{demo_domain}",
            },
            created_at=now - timedelta(days=1),
        )
        session.add(notification)
        await session.flush()


async def run_seed(with_demo: bool = False) -> None:
    """Executes the seeding process with validation and idempotency."""
    # Safety Check: Refuse execution outside development/testing
    app_env = getattr(settings, "APP_ENV", os.getenv("APP_ENV", "development")).strip().lower()
    if app_env not in ("development", "dev", "test", "testing"):
        print(
            f"ERROR: scripts/seed_dev.py cannot be run in non-development environment (APP_ENV={app_env}). Aborting.",
            file=sys.stderr,
        )
        sys.exit(1)

    print("=" * 70)
    print("ReconShield Development Database Seeder")
    print(f"Environment: {app_env}")
    print(f"Demo Records Included: {with_demo}")
    print("=" * 70)

    # Initialize tables if necessary
    async with async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with AsyncSessionLocal() as session:
        try:
            # 1. Seed Roles
            roles_map = await seed_roles(session)

            # 2. Seed Users
            users_map, credentials = await seed_users(session, roles_map)

            # 3. Seed Demo Data (Optional)
            if with_demo:
                await seed_demo_data(session, users_map)

            await session.commit()
            print("\n[+] Database seeding completed successfully.")

            print("\n" + "-" * 70)
            print("DEVELOPMENT ACCOUNTS:")
            print("-" * 70)
            for role_name, user in users_map.items():
                password, was_generated = credentials[role_name]
                pwd_type = "GENERATED" if was_generated else "CONFIGURED"
                print(f"[{role_name}] {user.email}")
                print(f"    Name:     {user.full_name}")
                print(f"    Password: {password} ({pwd_type})")
                print(f"    Role:     {user.role}")
            print("-" * 70)

            if with_demo:
                print("\n[+] Demonstration records created (all prefixed with 'DEMO DATA').")
            else:
                print("\n[*] Demonstration records skipped (run with '--with-demo' to include).")

        except Exception as e:
            await session.rollback()
            print(f"\n[-] Seeding failed: {e}", file=sys.stderr)
            raise


def main():
    parser = argparse.ArgumentParser(
        description="ReconShield Idempotent Development Database Seeder"
    )
    parser.add_argument(
        "--with-demo",
        action="store_true",
        help="Include synthetic demonstration records prefixed with 'DEMO DATA'",
    )
    args = parser.parse_args()

    asyncio.run(run_seed(with_demo=args.with_demo))


if __name__ == "__main__":
    main()
