import argparse
import asyncio
import os
import sys
from backend.app.core.security import hash_password, validate_password_policy
from backend.app.db.session import AsyncSessionLocal
from backend.app.models.role import Role
from backend.app.models.user import User
from backend.app.repositories.user_repository import UserRepository
from backend.app.services.audit_service import AuditService


async def bootstrap_admin(email: str, password: str, name: str) -> None:
    """Bootstraps or updates the initial platform administrator account."""
    clean_email = email.lower().strip()
    clean_name = name.strip()

    valid, err_msg = validate_password_policy(password)
    if not valid:
        print(f"[ERROR] Insecure password: {err_msg}", file=sys.stderr)
        sys.exit(1)

    async with AsyncSessionLocal() as session:
        # Ensure ADMIN role exists
        admin_role = await UserRepository.get_role_by_name(session, "ADMIN")
        if not admin_role:
            admin_role = Role(
                name="ADMIN",
                description="Full administrative access to all assessment tenant controls and user accounts",
            )
            session.add(admin_role)
            await session.flush()

        # Check if user with target email exists
        user = await UserRepository.get_by_email(session, clean_email)
        new_hash = hash_password(password)

        if user:
            print(f"[*] User '{clean_email}' already exists. Promoting to ADMIN and updating password...")
            user.full_name = clean_name or user.full_name
            user.password_hash = new_hash
            user.is_active = True
            user.is_verified = True
            user.roles = [admin_role]
            action = "ADMIN_PROMOTED"
        else:
            print(f"[*] Creating new initial administrator '{clean_email}'...")
            user = User(
                full_name=clean_name,
                email=clean_email,
                password_hash=new_hash,
                is_active=True,
                is_verified=True,
                roles=[admin_role],
            )
            session.add(user)
            await session.flush()
            action = "ADMIN_BOOTSTRAP"

        await AuditService.log_event(
            session=session,
            action=action,
            resource_type="User",
            resource_id=user.id,
            user_id=user.id,
            user_email=user.email,
            details={"email": clean_email, "name": clean_name},
            status="success",
        )

        await session.commit()
        print(f"[+] Administrator '{clean_email}' successfully configured with ADMIN role.")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="ReconShield One-Time Administrator Bootstrap Command"
    )
    parser.add_argument(
        "--email",
        type=str,
        default=os.environ.get("ADMIN_BOOTSTRAP_EMAIL", "admin@reconshield.io"),
        help="Email address for initial administrator (default: env ADMIN_BOOTSTRAP_EMAIL or admin@reconshield.io)",
    )
    parser.add_argument(
        "--password",
        type=str,
        default=os.environ.get("ADMIN_BOOTSTRAP_PASSWORD"),
        help="Password for administrator account (must meet password policy; default: env ADMIN_BOOTSTRAP_PASSWORD)",
    )
    parser.add_argument(
        "--name",
        type=str,
        default=os.environ.get("ADMIN_BOOTSTRAP_NAME", "System Administrator"),
        help="Full name for administrator (default: env ADMIN_BOOTSTRAP_NAME or System Administrator)",
    )

    args = parser.parse_args()

    if not args.password:
        import getpass
        password = getpass.getpass("Enter administrator password: ")
        args.password = password

    asyncio.run(bootstrap_admin(email=args.email, password=args.password, name=args.name))


if __name__ == "__main__":
    main()
