import os
import sys
import asyncio
from typing import AsyncGenerator
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

if sys.platform == "win32":
    try:
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    except Exception:
        pass

worker_id = os.environ.get("PYTEST_XDIST_WORKER", "")
db_suffix = f"_{worker_id}" if worker_id else ""
TEST_DB_FILE = f"./test_reconshield{db_suffix}.db"
TEST_DATABASE_URL = f"sqlite+aiosqlite:///{TEST_DB_FILE}"

os.environ.setdefault(
    "JWT_SECRET_KEY",
    "test_only_ephemeral_jwt_signing_key_not_for_production_use_0001",
)
os.environ["APP_ENV"] = "testing"
os.environ["DATABASE_URL"] = TEST_DATABASE_URL
os.environ["SEED_ADMIN_EMAIL"] = "admin@reconshield.io"
os.environ["SEED_ADMIN_PASSWORD"] = "TestAdminPass123!"
os.environ["SEED_ASSESSOR_PASSWORD"] = "SecretPassword123!"
os.environ["SEED_VIEWER_EMAIL"] = "viewer@acmesecurity.io"
os.environ["SEED_VIEWER_PASSWORD"] = "ViewerPassword123!"

from backend.app.core.security import create_access_token  # noqa: E402
from backend.app.db.base import Base  # noqa: E402
from backend.app.db.session import get_db  # noqa: E402
from backend.app.main import app  # noqa: E402
import backend.app.main  # noqa: E402
import backend.app.db.session  # noqa: E402

test_engine = create_async_engine(
    TEST_DATABASE_URL,
    connect_args={"check_same_thread": False},
    echo=False,
)

TestSessionLocal = async_sessionmaker(
    bind=test_engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


@pytest_asyncio.fixture(scope="function", autouse=True)
async def setup_test_db():
    """Sets up an isolated SQLite database before each test and seeds baseline data."""
    from backend.app.core.rate_limit import reset_rate_limits
    from backend.app.core.config import settings

    await reset_rate_limits()
    settings.ALLOWED_LAB_SCOPES = []
    settings.ENGINE_KILL_SWITCH = False
    settings.QUOTA_MIN_INTERVAL_SAME_TARGET_SECONDS = 0

    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)

    # Patch sessionmaker in seed to use test engine
    from backend.app.db import seed

    orig_sessionmaker = seed.AsyncSessionLocal
    seed.AsyncSessionLocal = TestSessionLocal

    try:
        await seed.seed_database()
    finally:
        seed.AsyncSessionLocal = orig_sessionmaker

    yield

    await reset_rate_limits()
    settings.ALLOWED_LAB_SCOPES = []
    settings.ENGINE_KILL_SWITCH = False
    settings.QUOTA_MIN_INTERVAL_SAME_TARGET_SECONDS = 0

    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
    async with TestSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


app.dependency_overrides[get_db] = override_get_db
backend.app.main.AsyncSessionLocal = TestSessionLocal
backend.app.db.session.AsyncSessionLocal = TestSessionLocal


@pytest_asyncio.fixture
async def client() -> AsyncGenerator[AsyncClient, None]:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver/api/v1") as ac:
        yield ac


@pytest.fixture
def assessor_token() -> str:
    return create_access_token(
        subject="u-001",
        role="security_assessor",
        email="jason.rivera@acmesecurity.io",
        name="Jason Rivera",
    )


@pytest.fixture
def admin_token() -> str:
    return create_access_token(
        subject="u-002",
        role="admin",
        email="admin@reconshield.io",
        name="System Administrator",
    )


@pytest.fixture
def viewer_token() -> str:
    return create_access_token(
        subject="u-003",
        role="viewer",
        email="viewer@acmesecurity.io",
        name="Auditor Viewer",
    )


@pytest.fixture
def assessor_headers(assessor_token: str) -> dict:
    return {"Authorization": f"Bearer {assessor_token}"}


@pytest.fixture
def admin_headers(admin_token: str) -> dict:
    return {"Authorization": f"Bearer {admin_token}"}


@pytest.fixture
def viewer_headers(viewer_token: str) -> dict:
    return {"Authorization": f"Bearer {viewer_token}"}
