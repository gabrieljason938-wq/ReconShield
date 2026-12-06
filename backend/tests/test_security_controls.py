import pytest
from httpx import AsyncClient
from backend.app.core.security import hash_password, verify_password


@pytest.mark.asyncio
async def test_security_headers_present(client: AsyncClient):
    response = await client.get("/health")
    assert response.status_code == 200
    assert response.headers.get("x-content-type-options") == "nosniff"
    assert response.headers.get("x-frame-options") == "DENY"
    assert response.headers.get("x-xss-protection") == "1; mode=block"
    assert "x-request-id" in response.headers


@pytest.mark.asyncio
async def test_correlation_id_preserved_when_passed(client: AsyncClient):
    custom_req_id = "req_custom_trace_987654"
    response = await client.get("/health", headers={"x-request-id": custom_req_id})
    assert response.status_code == 200
    assert response.headers.get("x-request-id") == custom_req_id


@pytest.mark.asyncio
async def test_argon2_password_hashing():
    raw_password = "SuperSecretPassword123!"
    hashed = hash_password(raw_password)
    assert hashed != raw_password
    assert hashed.startswith("$argon2id$")
    assert verify_password(raw_password, hashed) is True
    assert verify_password("WrongPassword!", hashed) is False


@pytest.mark.asyncio
async def test_no_stack_trace_leakage_on_error(client: AsyncClient, assessor_headers: dict):
    # Malformed endpoint or triggering error
    response = await client.get("/assessments/invalid-id-does-not-exist", headers=assessor_headers)
    assert response.status_code == 404
    body = response.json()
    assert "Traceback" not in response.text
    assert "File \"" not in response.text
    assert body["code"] == "NOT_FOUND"
    assert "statusCode" in body
    assert "message" in body


@pytest.mark.asyncio
async def test_input_validation_errors(client: AsyncClient, assessor_headers: dict):
    # Target URL missing protocol or invalid
    response = await client.post(
        "/assessments",
        headers=assessor_headers,
        json={"targetUrl": "not a valid url at all", "authorized": True},
    )
    # Pydantic or schema validation returns 422
    assert response.status_code == 422
    body = response.json()
    assert body["code"] == "VALIDATION_ERROR"
    assert "fieldErrors" in body
    assert len(body["fieldErrors"]) > 0
