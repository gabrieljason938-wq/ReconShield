import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_get_settings(client: AsyncClient, assessor_headers: dict):
    response = await client.get("/settings", headers=assessor_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["isMock"] is False
    assert body["data"]["userId"] == "u-001"
    assert body["data"]["defaultScanProfile"] == "standard"
    assert body["data"]["reportFormat"] == "pdf"


@pytest.mark.asyncio
async def test_update_settings(client: AsyncClient, assessor_headers: dict):
    response = await client.patch(
        "/settings",
        headers=assessor_headers,
        json={"defaultScanProfile": "deep", "timezone": "America/New_York"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["data"]["defaultScanProfile"] == "deep"
    assert body["data"]["timezone"] == "America/New_York"
