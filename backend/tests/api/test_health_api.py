import pytest
from httpx import ASGITransport, AsyncClient
from unittest.mock import patch
from backend.app.main import app


@pytest.mark.asyncio
async def test_get_health():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        res = await client.get("/api/health")
        assert res.status_code == 200
        data = res.json()
        assert data["status"] == "healthy"
        assert data["service"] == "ReconShield Assessment Engine"
        assert "environment" in data


@pytest.mark.asyncio
async def test_get_health_database_connected():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        res = await client.get("/api/health/database")
        assert res.status_code == 200
        data = res.json()
        assert data["status"] == "healthy"
        assert data["database"] == "connected"


@pytest.mark.asyncio
async def test_get_health_database_degraded_when_unreachable():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        # Simulate database ping failure
        with patch("backend.app.main.AsyncSessionLocal") as mock_session_maker:
            mock_session = mock_session_maker.return_value.__aenter__.return_value
            mock_session.execute.side_effect = ConnectionRefusedError("Database host unreachable on port 5432")

            res = await client.get("/api/health/database")
            assert res.status_code == 503
            data = res.json()
            assert data["status"] == "degraded"
            assert data["database"] == "unreachable"
            assert "Database connection check failed" in data["message"]


@pytest.mark.asyncio
async def test_interactive_docs_accessible_in_dev():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        res = await client.get("/docs")
        assert res.status_code == 200
        assert "swagger" in res.text.lower() or "html" in res.text.lower()

        res_openapi = await client.get("/openapi.json")
        assert res_openapi.status_code == 200
        spec = res_openapi.json()
        assert spec["info"]["title"] == "ReconShield Assessment Engine"
        # Verify required tags are defined
        tag_names = [t["name"] for t in spec.get("tags", [])]
        for expected_tag in [
            "Authentication",
            "Users",
            "Dashboard",
            "Assessments",
            "Targets",
            "Assets",
            "Findings",
            "Reports",
            "Notifications",
            "Health",
        ]:
            assert expected_tag in tag_names
