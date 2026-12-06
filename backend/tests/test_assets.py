import pytest
from httpx import AsyncClient
from sqlalchemy import delete
from backend.app.models.asset import Asset
from backend.app.models.finding import Finding
from backend.app.models.service import Service
from backend.tests.conftest import TestSessionLocal


@pytest.mark.asyncio
async def test_list_assets_paginated(client: AsyncClient, assessor_headers: dict):
    response = await client.get("/assets?page=1&pageSize=2", headers=assessor_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["isMock"] is False
    assert body["page"] == 1
    assert body["pageSize"] == 2
    assert len(body["data"]) == 2
    assert body["total"] >= 4
    assert body["hasNextPage"] is True
    assert "hostname" in body["data"][0]
    assert "scope" in body["data"][0]
    assert "findingsCount" in body["data"][0]


@pytest.mark.asyncio
async def test_list_assets_filter_by_scope(client: AsyncClient, assessor_headers: dict):
    response = await client.get("/assets?scope=in_scope", headers=assessor_headers)
    assert response.status_code == 200
    body = response.json()
    assert len(body["data"]) > 0
    assert all(a["scope"] == "in_scope" for a in body["data"])

    # Test alias scopeStatus
    response_alias = await client.get("/assets?scopeStatus=requires_authorization", headers=assessor_headers)
    assert response_alias.status_code == 200
    body_alias = response_alias.json()
    assert all(a["scope"] == "requires_authorization" for a in body_alias["data"])


@pytest.mark.asyncio
async def test_list_assets_filter_by_type(client: AsyncClient, assessor_headers: dict):
    response = await client.get("/assets?type=subdomain", headers=assessor_headers)
    assert response.status_code == 200
    body = response.json()
    assert len(body["data"]) > 0
    assert all(a["type"] == "subdomain" for a in body["data"])


@pytest.mark.asyncio
async def test_list_assets_filter_by_assessment(client: AsyncClient, assessor_headers: dict):
    # Assessment a-001 has findings linked to ast-001
    response = await client.get("/assets?assessmentId=a-001", headers=assessor_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["total"] >= 1
    assert any(a["id"] == "ast-001" for a in body["data"])


@pytest.mark.asyncio
async def test_list_assets_filter_by_findings_count(client: AsyncClient, assessor_headers: dict):
    response = await client.get("/assets?findingsCount=1", headers=assessor_headers)
    assert response.status_code == 200
    body = response.json()
    assert all(a["findingsCount"] >= 1 for a in body["data"])


@pytest.mark.asyncio
async def test_list_assets_search(client: AsyncClient, assessor_headers: dict):
    response = await client.get("/assets?search=demo.example.com", headers=assessor_headers)
    assert response.status_code == 200
    body = response.json()
    assert any("demo.example.com" in a["hostname"] for a in body["data"])

    # Search by service name
    res_svc = await client.get("/assets?search=Nginx", headers=assessor_headers)
    assert res_svc.status_code == 200
    assert res_svc.json()["total"] >= 1


@pytest.mark.asyncio
async def test_get_asset_by_id_and_services(client: AsyncClient, assessor_headers: dict):
    response = await client.get("/assets/ast-001", headers=assessor_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["data"]["id"] == "ast-001"
    assert body["data"]["hostname"] == "demo.example.com"
    assert 443 in body["data"]["ports"]
    assert "Nginx" in body["data"]["technologies"]
    # Check associated services structure
    assert "services" in body["data"]
    assert len(body["data"]["services"]) > 0
    first_svc = body["data"]["services"][0]
    assert "name" in first_svc
    assert "port" in first_svc
    assert "protocol" in first_svc


@pytest.mark.asyncio
async def test_get_asset_not_found(client: AsyncClient, assessor_headers: dict):
    response = await client.get("/assets/ast-nonexistent-999", headers=assessor_headers)
    assert response.status_code == 404
    assert response.json()["code"] == "NOT_FOUND"


@pytest.mark.asyncio
async def test_empty_assets_table_returns_empty_paginated_response(
    client: AsyncClient, assessor_headers: dict
):
    # Temporarily remove all assets and associated services/findings in isolated session
    async with TestSessionLocal() as session:
        await session.execute(delete(Finding))
        await session.execute(delete(Service))
        await session.execute(delete(Asset))
        await session.commit()

    response = await client.get("/assets?page=1&pageSize=20", headers=assessor_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["data"] == []
    assert body["total"] == 0
    assert body["page"] == 1
    assert body["pageSize"] == 20
    assert body["hasNextPage"] is False
    assert body["hasPrevPage"] is False
