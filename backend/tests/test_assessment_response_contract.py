import pytest
import httpx

@pytest.mark.asyncio
async def test_assessment_response_pydantic_serialization_contract(client: httpx.AsyncClient, admin_headers: dict):
    """
    Verifies that the serialized AssessmentResponse produced by POST /assessments:
    1. Returns HTTP 201 Created.
    2. Has camelCase aliases for all properties (reportId, targetUrl, etc.).
    3. Nullable fields are explicitly serialized as None (JSON null) when draft.
    4. Steps array contains properly structured step objects with camelCase keys.
    """
    res = await client.post(
        "/assessments",
        headers=admin_headers,
        json={
            "targetUrl": "https://api.example.com",
            "profile": "basic",
            "authorized": True,
            "notes": "Testing contract serialization",
        },
    )
    assert res.status_code == 201, f"Expected 201, got {res.status_code}: {res.text}"
    json_data = res.json()
    assert "data" in json_data
    data = json_data["data"]

    # Verify required keys and camelCase formatting
    expected_camel_keys = [
        "id", "reportId", "targetUrl", "profile", "status",
        "startedAt", "finishedAt", "progress", "steps",
        "highestSeverity", "findingsCount", "criticalCount",
        "highCount", "mediumCount", "lowCount", "informationalCount",
        "assetsDiscovered", "initiatedBy", "notes", "errorMessage",
    ]
    for key in expected_camel_keys:
        assert key in data, f"Missing key in response: {key}"

    # Verify draft state expectations
    assert data["status"] == "draft"
    assert data["progress"] == 0
    assert data["startedAt"] is None
    assert data["finishedAt"] is None
    assert data["highestSeverity"] is None
    assert data["errorMessage"] is None
    assert isinstance(data["steps"], list)
    assert len(data["steps"]) >= 5

    # Verify step keys and nullability
    for step in data["steps"]:
        assert "key" in step
        assert "label" in step
        assert "state" in step
        assert step["state"] == "pending"
        assert "startedAt" in step and step["startedAt"] is None
        assert "completedAt" in step and step["completedAt"] is None
        assert "durationSeconds" in step and step["durationSeconds"] is None
        assert "message" in step and step["message"] is None
