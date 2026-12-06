import os
from unittest.mock import patch
import pytest
from sqlalchemy import select

from backend.app.core.config import settings
from backend.app.core.security import verify_password
from backend.app.db import seed
from backend.app.db.base import Base
from backend.app.models.user import User
from backend.tests.conftest import TestSessionLocal, test_engine


async def _reset_schema() -> None:
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)


@pytest.mark.asyncio
@pytest.mark.parametrize("blocked_env", ["production", "PRODUCTION", "staging", "prod"])
async def test_seed_database_refuses_non_dev_environments(blocked_env: str):
    """
    Ensures seed_database() refuses to create default accounts or demo data
    when APP_ENV is set to production or staging.
    """
    await _reset_schema()

    orig_sessionmaker = seed.AsyncSessionLocal
    orig_env = settings.APP_ENV
    seed.AsyncSessionLocal = TestSessionLocal
    settings.APP_ENV = blocked_env
    try:
        await seed.seed_database()
    finally:
        seed.AsyncSessionLocal = orig_sessionmaker
        settings.APP_ENV = orig_env

    async with TestSessionLocal() as session:
        users = (await session.execute(select(User))).scalars().all()
        assert users == []


@pytest.mark.asyncio
async def test_seed_database_loads_env_passwords_in_dev():
    """
    Ensures seed_database() loads account passwords from environment variables
    when running in development/testing mode.
    """
    await _reset_schema()

    orig_sessionmaker = seed.AsyncSessionLocal
    orig_env = settings.APP_ENV
    seed.AsyncSessionLocal = TestSessionLocal
    settings.APP_ENV = "development"
    try:
        with patch.dict(
            os.environ,
            {
                "SEED_ADMIN_EMAIL": "custom-admin@reconshield.io",
                "SEED_ADMIN_PASSWORD": "EnvAdminPassword!987",
                "SEED_ASSESSOR_PASSWORD": "EnvAssessorPassword!987",
                "SEED_VIEWER_EMAIL": "custom-viewer@reconshield.io",
                "SEED_VIEWER_PASSWORD": "EnvViewerPassword!987",
            },
        ):
            await seed.seed_database()
    finally:
        seed.AsyncSessionLocal = orig_sessionmaker
        settings.APP_ENV = orig_env

    async with TestSessionLocal() as session:
        admin = (
            await session.execute(select(User).where(User.email == "custom-admin@reconshield.io"))
        ).scalar_one_or_none()
        viewer = (
            await session.execute(select(User).where(User.email == "custom-viewer@reconshield.io"))
        ).scalar_one_or_none()
        assert admin is not None
        assert viewer is not None
        assert verify_password("EnvAdminPassword!987", admin.password_hash) is True
        assert verify_password("EnvViewerPassword!987", viewer.password_hash) is True


@pytest.mark.asyncio
async def test_seed_database_never_uses_hardcoded_passwords_when_unset_or_placeholder():
    """
    Ensures that when SEED_*_PASSWORD env vars are missing or contain template placeholders,
    seed_database() generates high-entropy random passwords rather than insecure defaults.
    """
    await _reset_schema()

    orig_sessionmaker = seed.AsyncSessionLocal
    orig_env = settings.APP_ENV
    seed.AsyncSessionLocal = TestSessionLocal
    settings.APP_ENV = "development"
    try:
        with patch.dict(
            os.environ,
            {
                "SEED_ADMIN_EMAIL": "admin@reconshield.io",
                "SEED_ADMIN_PASSWORD": "<CHANGE_ME_DEV_ADMIN_PASSWORD>",
                "SEED_ASSESSOR_PASSWORD": "",
                "SEED_VIEWER_EMAIL": "viewer@acmesecurity.io",
                "SEED_VIEWER_PASSWORD": "<CHANGE_ME_DEV_VIEWER_PASSWORD>",
            },
        ):
            await seed.seed_database()
    finally:
        seed.AsyncSessionLocal = orig_sessionmaker
        settings.APP_ENV = orig_env

    async with TestSessionLocal() as session:
        admin = (
            await session.execute(select(User).where(User.email == "admin@reconshield.io"))
        ).scalar_one_or_none()
        assessor = (
            await session.execute(select(User).where(User.email == "jason.rivera@acmesecurity.io"))
        ).scalar_one_or_none()
        viewer = (
            await session.execute(select(User).where(User.email == "viewer@acmesecurity.io"))
        ).scalar_one_or_none()

        assert admin is not None and assessor is not None and viewer is not None
        for legacy_weak in (
            "AdminSecurePass123!",
            "AssessorSecurePass123!",
            "SecretPassword123!",
            "ViewerPassword123!",
            "ViewerSecurePass123!",
            "<CHANGE_ME_DEV_ADMIN_PASSWORD>",
            "<CHANGE_ME_DEV_VIEWER_PASSWORD>",
        ):
            assert verify_password(legacy_weak, admin.password_hash) is False
            assert verify_password(legacy_weak, assessor.password_hash) is False
            assert verify_password(legacy_weak, viewer.password_hash) is False
