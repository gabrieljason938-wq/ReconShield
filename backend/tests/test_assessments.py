import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_list_assessments_paginated(client: AsyncClient, assessor_headers: dict):
    response = await client.get("/assessments?page=1&pageSize=10", headers=assessor_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["isMock"] is False
    assert body["page"] == 1
    assert body["pageSize"] == 10
    assert body["total"] >= 3
    assert len(body["data"]) >= 3
    assert "steps" in body["data"][0]


@pytest.mark.asyncio
async def test_list_assessments_filter_by_status(client: AsyncClient, assessor_headers: dict):
    response = await client.get("/assessments?status=completed", headers=assessor_headers)
    assert response.status_code == 200
    body = response.json()
    assert len(body["data"]) > 0
    assert all(a["status"] == "completed" for a in body["data"])


@pytest.mark.asyncio
async def test_list_assessments_search_and_sort(client: AsyncClient, assessor_headers: dict):
    response = await client.get(
        "/assessments?search=demo.example.com&sortBy=startedAt&sortDir=desc",
        headers=assessor_headers,
    )
    assert response.status_code == 200
    body = response.json()
    assert len(body["data"]) >= 1
    for a in body["data"]:
        assert "demo.example.com" in a["targetUrl"] or "demo.example.com" in a["reportId"]


@pytest.mark.asyncio
async def test_list_assessments_date_range_filter(client: AsyncClient, assessor_headers: dict):
    # From past date to future date
    response = await client.get(
        "/assessments?startDate=2026-01-01T00:00:00Z&endDate=2030-01-01T00:00:00Z",
        headers=assessor_headers,
    )
    assert response.status_code == 200
    body = response.json()
    assert len(body["data"]) >= 3

    # Past date range that matches nothing
    empty_res = await client.get(
        "/assessments?startDate=2020-01-01T00:00:00Z&endDate=2020-01-02T00:00:00Z",
        headers=assessor_headers,
    )
    assert empty_res.status_code == 200
    assert empty_res.json()["total"] == 0


@pytest.mark.asyncio
async def test_get_assessment_by_id(client: AsyncClient, assessor_headers: dict):
    response = await client.get("/assessments/a-001", headers=assessor_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["data"]["id"] == "a-001"
    assert body["data"]["reportId"] == "RS-2026-0024"
    assert body["data"]["targetUrl"] == "https://demo.example.com"
    assert len(body["data"]["steps"]) == 5
    assert body["data"]["steps"][0]["key"] == "enumeration"


@pytest.mark.asyncio
async def test_get_assessment_not_found(client: AsyncClient, assessor_headers: dict):
    response = await client.get("/assessments/a-999-nonexistent", headers=assessor_headers)
    assert response.status_code == 404
    body = response.json()
    assert body["code"] == "NOT_FOUND"


@pytest.mark.asyncio
async def test_create_assessment_in_scope_success(client: AsyncClient, assessor_headers: dict):
    response = await client.post(
        "/assessments",
        headers=assessor_headers,
        json={
            "targetUrl": "https://api.example.com",
            "profile": "standard",
            "authorized": True,
            "notes": "Verified API pen-test",
        },
    )
    assert response.status_code == 201
    body = response.json()
    assert body["data"]["targetUrl"] == "https://api.example.com"
    # Create strictly creates assessment in DRAFT status
    assert body["data"]["status"] == "draft"
    assert len(body["data"]["steps"]) == 5
    # With no engine running, steps remain pending
    assert all(s["state"] == "pending" for s in body["data"]["steps"])
    assert body["data"]["progress"] == 0


@pytest.mark.asyncio
async def test_start_assessment_valid_transition(client: AsyncClient, assessor_headers: dict):
    # 1. Create a draft assessment
    create_res = await client.post(
        "/assessments",
        headers=assessor_headers,
        json={
            "targetUrl": "https://api.example.com",
            "profile": "basic",
            "authorized": True,
        },
    )
    assert create_res.status_code == 201
    assessment_id = create_res.json()["data"]["id"]
    assert create_res.json()["data"]["status"] == "draft"

    # 2. Start the draft assessment -> transitions to queued and dispatches to engine
    start_res = await client.post(f"/assessments/{assessment_id}/start", headers=assessor_headers)
    assert start_res.status_code == 200
    body = start_res.json()
    assert body["data"]["status"] == "queued"
    # Unconfigured engine leaves assessment queued and steps pending with no fake progress
    assert all(s["state"] == "pending" for s in body["data"]["steps"])
    assert body["data"]["progress"] == 0


@pytest.mark.asyncio
async def test_start_assessment_illegal_transition_conflict(client: AsyncClient, assessor_headers: dict):
    # a-001 is already COMPLETED -> cannot start
    res1 = await client.post("/assessments/a-001/start", headers=assessor_headers)
    assert res1.status_code == 409
    assert res1.json()["code"] == "CONFLICT"
    assert "only DRAFT assessments can be started" in res1.json()["message"]

    # a-003 is already RUNNING -> cannot start
    res2 = await client.post("/assessments/a-003/start", headers=assessor_headers)
    assert res2.status_code == 409
    assert res2.json()["code"] == "CONFLICT"


@pytest.mark.asyncio
async def test_create_assessment_out_of_scope_forbidden(client: AsyncClient, assessor_headers: dict):
    # Target domain not in verified authorized_scopes table
    response = await client.post(
        "/assessments",
        headers=assessor_headers,
        json={
            "targetUrl": "https://malicious-or-unauthorized-target.org",
            "profile": "standard",
            "authorized": True,
        },
    )
    assert response.status_code == 403
    body = response.json()
    assert body["code"] == "FORBIDDEN"
    assert "outside verified testing scope" in body["message"]


@pytest.mark.asyncio
async def test_create_assessment_unauthorized_attestation_failure(
    client: AsyncClient, assessor_headers: dict
):
    # authorized = False must be rejected
    response = await client.post(
        "/assessments",
        headers=assessor_headers,
        json={
            "targetUrl": "https://demo.example.com",
            "profile": "standard",
            "authorized": False,
        },
    )
    assert response.status_code == 403
    body = response.json()
    assert body["code"] == "FORBIDDEN"
    assert "explicitly confirmed" in body["message"] or "attested" in body["message"]


@pytest.mark.asyncio
async def test_create_assessment_invalid_scan_profile_rejected(client: AsyncClient, assessor_headers: dict):
    # Unrestricted scan mode must be rejected with 422
    response = await client.post(
        "/assessments",
        headers=assessor_headers,
        json={
            "targetUrl": "https://demo.example.com",
            "profile": "unrestricted_exploit_mode",
            "authorized": True,
        },
    )
    assert response.status_code == 422
    body = response.json()
    assert body["code"] == "VALIDATION_ERROR"


@pytest.mark.asyncio
async def test_create_assessment_ssrf_private_ip_blocked(client: AsyncClient, assessor_headers: dict):
    # SSRF loopback attempt
    response = await client.post(
        "/assessments",
        headers=assessor_headers,
        json={
            "targetUrl": "http://127.0.0.1:8080/admin",
            "profile": "basic",
            "authorized": True,
        },
    )
    assert response.status_code in (403, 422)


@pytest.mark.asyncio
async def test_create_assessment_already_running_conflict(client: AsyncClient, assessor_headers: dict):
    # a-003 is already running for https://demo.example.com
    response = await client.post(
        "/assessments",
        headers=assessor_headers,
        json={
            "targetUrl": "https://demo.example.com",
            "profile": "standard",
            "authorized": True,
        },
    )
    assert response.status_code == 409
    body = response.json()
    assert body["code"] == "ASSESSMENT_ALREADY_RUNNING"
    assert "already currently running" in body["message"]


@pytest.mark.asyncio
async def test_forbidden_roles_viewer_cannot_mutate(
    client: AsyncClient, viewer_headers: dict, assessor_headers: dict
):
    # 1. Viewer cannot create
    res_create = await client.post(
        "/assessments",
        headers=viewer_headers,
        json={
            "targetUrl": "https://demo.example.com",
            "profile": "standard",
            "authorized": True,
        },
    )
    assert res_create.status_code == 403

    # 2. Viewer cannot start
    res_start = await client.post("/assessments/a-001/start", headers=viewer_headers)
    assert res_start.status_code == 403

    # 3. Viewer cannot cancel
    res_cancel = await client.post("/assessments/a-003/cancel", headers=viewer_headers)
    assert res_cancel.status_code == 403

    # 4. Viewer CAN list assessments (read-only audit perspective)
    res_list = await client.get("/assessments", headers=viewer_headers)
    assert res_list.status_code == 200
    assert len(res_list.json()["data"]) >= 3


@pytest.mark.asyncio
async def test_cancel_assessment_active_success(client: AsyncClient, assessor_headers: dict):
    # a-003 is currently 'running' and owned by assessor u-001
    response = await client.post("/assessments/a-003/cancel", headers=assessor_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["data"]["status"] == "cancelled"


@pytest.mark.asyncio
async def test_cancel_assessment_already_completed_conflict(
    client: AsyncClient, assessor_headers: dict
):
    # a-001 is already 'completed'
    response = await client.post("/assessments/a-001/cancel", headers=assessor_headers)
    assert response.status_code == 409
    body = response.json()
    assert body["code"] == "CONFLICT"
    assert "cannot be cancelled" in body["message"]


@pytest.mark.asyncio
async def test_ownership_rules_and_draft_privacy(
    client: AsyncClient,
    assessor_headers: dict,
    admin_headers: dict,
):
    # 1. Register a second assessor to test cross-assessor ownership boundaries
    reg_res = await client.post(
        "/auth/register",
        json={
            "email": "sarah.connor@acmesecurity.io",
            "password": "AssessorPassword123!",
            "name": "Sarah Connor",
        },
    )
    assert reg_res.status_code == 201
    user2_id = reg_res.json()["data"]["id"]

    # Admin promotes Sarah to ASSESSOR role
    promote_res = await client.patch(
        f"/users/{user2_id}/role",
        headers=admin_headers,
        json={"role": "ASSESSOR"},
    )
    assert promote_res.status_code == 200

    # Login as Sarah
    login_res = await client.post(
        "/auth/login",
        json={
            "email": "sarah.connor@acmesecurity.io",
            "password": "AssessorPassword123!",
        },
    )
    assert login_res.status_code == 200
    sarah_token = login_res.json()["data"]["token"]
    sarah_headers = {"Authorization": f"Bearer {sarah_token}"}

    # 2. Assessor 1 (Jason) creates a draft assessment
    create_res = await client.post(
        "/assessments",
        headers=assessor_headers,
        json={
            "targetUrl": "https://api.example.com",
            "profile": "extended",
            "authorized": True,
            "notes": "Private Assessor 1 Draft",
        },
    )
    assert create_res.status_code == 201
    draft_id = create_res.json()["data"]["id"]

    # 3. Sarah attempts to view Jason's draft -> 403 Forbidden
    res_other_get = await client.get(f"/assessments/{draft_id}", headers=sarah_headers)
    assert res_other_get.status_code == 403

    # 4. Sarah attempts to start Jason's draft -> 403 Forbidden
    res_other_start = await client.post(f"/assessments/{draft_id}/start", headers=sarah_headers)
    assert res_other_start.status_code == 403

    # 5. Sarah attempts to cancel Jason's draft -> 403 Forbidden
    res_other_cancel = await client.post(f"/assessments/{draft_id}/cancel", headers=sarah_headers)
    assert res_other_cancel.status_code == 403

    # 6. System Administrator CAN start any draft assessment
    res_admin_start = await client.post(f"/assessments/{draft_id}/start", headers=admin_headers)
    assert res_admin_start.status_code == 200
    assert res_admin_start.json()["data"]["status"] == "queued"

    # 7. System Administrator CAN cancel any active assessment
    res_admin_cancel = await client.post(f"/assessments/{draft_id}/cancel", headers=admin_headers)
    assert res_admin_cancel.status_code == 200
    assert res_admin_cancel.json()["data"]["status"] == "cancelled"


@pytest.mark.asyncio
async def test_get_pipeline_stages_canonical_keys(client: AsyncClient, assessor_headers: dict):
    """
    Verifies that GET /api/v1/assessments/stages returns the exact five UI stage keys
    without any legacy duplicate keys.
    """
    resp = await client.get("/assessments/stages", headers=assessor_headers)
    assert resp.status_code == 200
    stages = resp.json()["data"]
    assert len(stages) == 5

    canonical_keys = [
        "enumeration",
        "port_scan",
        "vulnerability_probe",
        "threat_analysis",
        "report_generation",
    ]

    returned_keys = [s["step_key"] for s in stages]
    assert returned_keys == canonical_keys

    # Confirm no legacy alias_key is present
    for s in stages:
        assert "alias_key" not in s
        assert s["step_key"] in canonical_keys
        assert len(s["ui_stage_name"]) > 0
