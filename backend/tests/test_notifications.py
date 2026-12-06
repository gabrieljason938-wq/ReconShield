import pytest
from httpx import AsyncClient
from sqlalchemy import select
from backend.app.models.assessment import Assessment
from backend.app.models.notification import Notification
from backend.app.services.assessment_service import AssessmentService
from backend.app.services.ingestion_service import IngestionService, DiscoveredFindingInput
from backend.tests.conftest import TestSessionLocal


@pytest.mark.asyncio
async def test_list_notifications_pagination_and_unread_filter(
    client: AsyncClient, assessor_headers: dict
):
    """
    Verifies GET /api/notifications supports pagination and unread boolean filtering.
    """
    # 1. List default (assessor has 3 notifications seeded: 2 unread, 1 read)
    res = await client.get("/notifications", headers=assessor_headers)
    assert res.status_code == 200
    body = res.json()
    assert body["total"] == 3
    assert len(body["data"]) == 3
    assert body["isMock"] is False
    assert "hasNextPage" in body
    assert "hasPrevPage" in body

    # 2. Filter unread=true (should return only 2 unread notifications)
    res_unread = await client.get("/notifications?unread=true", headers=assessor_headers)
    assert res_unread.status_code == 200
    unread_body = res_unread.json()
    assert unread_body["total"] == 2
    assert len(unread_body["data"]) == 2
    for notif in unread_body["data"]:
        assert notif["isRead"] is False

    # 3. Filter unread=false (should return only 1 read notification)
    res_read = await client.get("/notifications?unread=false", headers=assessor_headers)
    assert res_read.status_code == 200
    read_body = res_read.json()
    assert read_body["total"] == 1
    assert len(read_body["data"]) == 1
    assert read_body["data"][0]["isRead"] is True

    # 4. Pagination limits
    res_paged = await client.get("/notifications?page=1&pageSize=2", headers=assessor_headers)
    assert res_paged.status_code == 200
    paged_body = res_paged.json()
    assert len(paged_body["data"]) == 2
    assert paged_body["total"] == 3
    assert paged_body["hasNextPage"] is True
    assert paged_body["hasPrevPage"] is False

    res_paged_p2 = await client.get("/notifications?page=2&pageSize=2", headers=assessor_headers)
    assert res_paged_p2.status_code == 200
    p2_body = res_paged_p2.json()
    assert len(p2_body["data"]) == 1
    assert p2_body["hasNextPage"] is False
    assert p2_body["hasPrevPage"] is True


@pytest.mark.asyncio
async def test_notification_ownership_isolation(
    client: AsyncClient, assessor_headers: dict, viewer_headers: dict
):
    """
    Users can only access their own notifications.
    Cross-user inspection and modification attempts return 404 (preventing ID enumeration).
    """
    # 1. Create a notification specifically for Viewer (u-003)
    async with TestSessionLocal() as session:
        viewer_notif = Notification(
            user_id="u-003",
            type="SYSTEM",
            title="Viewer Confidential Notification",
            message="Private audit message for viewer only",
            is_read=False,
        )
        session.add(viewer_notif)
        await session.commit()
        viewer_notif_id = str(viewer_notif.id)

    # 2. Viewer lists notifications: should only see their own notification
    res_viewer = await client.get("/notifications", headers=viewer_headers)
    assert res_viewer.status_code == 200
    viewer_items = res_viewer.json()["data"]
    assert len(viewer_items) == 1
    assert viewer_items[0]["id"] == viewer_notif_id
    assert viewer_items[0]["title"] == "Viewer Confidential Notification"

    # 3. Assessor lists notifications: should NOT see Viewer's notification
    res_assessor = await client.get("/notifications", headers=assessor_headers)
    assert res_assessor.status_code == 200
    assessor_ids = [n["id"] for n in res_assessor.json()["data"]]
    assert viewer_notif_id not in assessor_ids

    # 4. Assessor attempts to fetch Viewer's notification directly -> 404
    res_assessor_probe = await client.get(f"/notifications/{viewer_notif_id}", headers=assessor_headers)
    assert res_assessor_probe.status_code == 404

    # 5. Assessor attempts to mark Viewer's notification as read via PATCH -> 404
    res_assessor_patch = await client.patch(f"/notifications/{viewer_notif_id}/read", headers=assessor_headers)
    assert res_assessor_patch.status_code == 404

    # 6. Assessor attempts to mark Viewer's notification as read via POST -> 404
    res_assessor_post = await client.post(f"/notifications/{viewer_notif_id}/read", headers=assessor_headers)
    assert res_assessor_post.status_code == 404

    # 7. Assessor calls mark-all-as-read: should NOT touch Viewer's notification
    res_assessor_readall = await client.post("/notifications/read-all", headers=assessor_headers)
    assert res_assessor_readall.status_code == 200

    # Verify Viewer's notification is STILL unread
    res_viewer_check = await client.get(f"/notifications/{viewer_notif_id}", headers=viewer_headers)
    assert res_viewer_check.status_code == 200
    assert res_viewer_check.json()["data"]["isRead"] is False


@pytest.mark.asyncio
async def test_mark_read_patch_and_post(client: AsyncClient, assessor_headers: dict):
    """
    Both PATCH /api/notifications/{id}/read and POST /api/notifications/{id}/read
    mark a notification as read and reflect immediately.
    """
    # Create 2 unread notifications for assessor
    async with TestSessionLocal() as session:
        n_patch = Notification(
            user_id="u-001",
            type="SYSTEM",
            title="Testing PATCH /read",
            message="Unread notification for PATCH test",
            is_read=False,
        )
        n_post = Notification(
            user_id="u-001",
            type="SYSTEM",
            title="Testing POST /read",
            message="Unread notification for POST test",
            is_read=False,
        )
        session.add_all([n_patch, n_post])
        await session.commit()
        id_patch = str(n_patch.id)
        id_post = str(n_post.id)

    # 1. Mark as read using PATCH
    res_patch = await client.patch(f"/notifications/{id_patch}/read", headers=assessor_headers)
    assert res_patch.status_code == 200
    assert res_patch.json()["data"]["success"] is True

    # Verify state via GET
    res_get1 = await client.get(f"/notifications/{id_patch}", headers=assessor_headers)
    assert res_get1.status_code == 200
    assert res_get1.json()["data"]["isRead"] is True

    # 2. Mark as read using POST
    res_post = await client.post(f"/notifications/{id_post}/read", headers=assessor_headers)
    assert res_post.status_code == 200
    assert res_post.json()["data"]["success"] is True

    # Verify state via GET
    res_get2 = await client.get(f"/notifications/{id_post}", headers=assessor_headers)
    assert res_get2.status_code == 200
    assert res_get2.json()["data"]["isRead"] is True


@pytest.mark.asyncio
async def test_mark_all_read(client: AsyncClient, assessor_headers: dict):
    """POST /api/notifications/read-all marks all notifications for current user as read."""
    # Ensure there are unread notifications
    res_unread = await client.get("/notifications?unread=true", headers=assessor_headers)
    assert res_unread.json()["total"] > 0

    # Mark all read
    res_all = await client.post("/notifications/read-all", headers=assessor_headers)
    assert res_all.status_code == 200
    assert res_all.json()["data"]["success"] is True

    # Check unread count is now 0
    res_after = await client.get("/notifications?unread=true", headers=assessor_headers)
    assert res_after.json()["total"] == 0


@pytest.mark.asyncio
async def test_real_event_assessment_completed_and_failed(assessor_token: str):
    """
    Verifies that when an assessment completes or fails, a real notification
    event is dispatched to the assessment owner.
    """
    async with TestSessionLocal() as session:
        # Create an assessment owned by assessor u-001
        ass = Assessment(
            name="Telemetry Completion Test Assessment",
            created_by="u-001",
            assessment_type="BASIC",
            status="RUNNING",
            authorization_confirmed=True,
        )
        session.add(ass)
        await session.commit()
        ass_id = str(ass.id)

        # 1. Complete assessment
        await AssessmentService.complete_assessment(
            session=session,
            assessment_id=ass_id,
            notes="Assessment successfully finalized.",
        )
        await session.commit()

        # Verify ASSESSMENT_COMPLETED notification exists
        notif_stmt = (
            select(Notification)
            .where(
                Notification.user_id == "u-001",
                Notification.type == "ASSESSMENT_COMPLETED",
            )
            .order_by(Notification.created_at.desc())
        )
        notif = (await session.execute(notif_stmt)).scalars().first()
        assert notif is not None
        assert "Completed" in notif.title
        assert notif.notification_metadata.get("resource_id") == ass_id

        # 2. Fail assessment
        ass_fail = Assessment(
            name="Failure Probe Assessment",
            created_by="u-001",
            assessment_type="BASIC",
            status="RUNNING",
            authorization_confirmed=True,
        )
        session.add(ass_fail)
        await session.commit()
        fail_id = str(ass_fail.id)

        await AssessmentService.fail_assessment(
            session=session,
            assessment_id=fail_id,
            error_message="Probe connection timeout on target port 443",
        )
        await session.commit()

        # Verify ASSESSMENT_FAILED notification exists
        fail_stmt = (
            select(Notification)
            .where(
                Notification.user_id == "u-001",
                Notification.type == "ASSESSMENT_FAILED",
            )
            .order_by(Notification.created_at.desc())
        )
        fail_notif = (await session.execute(fail_stmt)).scalars().first()
        assert fail_notif is not None
        assert "Failed" in fail_notif.title
        assert "timeout" in fail_notif.message


@pytest.mark.asyncio
async def test_real_event_high_risk_finding_created():
    """
    Verifies that when a CRITICAL or HIGH risk finding is created via ingestion,
    a HIGH_RISK_FINDING notification is dispatched to the assessment owner.
    """
    async with TestSessionLocal() as session:
        # Create an assessment owned by assessor u-001
        ass = Assessment(
            name="High Risk Ingestion Assessment",
            created_by="u-001",
            assessment_type="BASIC",
            status="RUNNING",
            authorization_confirmed=True,
        )
        session.add(ass)
        await session.commit()
        ass_id = str(ass.id)

        # Ingest a CRITICAL finding
        items = [
            DiscoveredFindingInput(
                title="Remote Code Execution via Spring4Shell",
                description="Class loader manipulation vulnerability allows RCE.",
                severity="CRITICAL",
                confidence="CONFIRMED",
                cvss_score=9.8,
            )
        ]
        await IngestionService.ingest_engine_results(session, ass_id, assets=[], findings=items)
        await session.commit()

        # Verify HIGH_RISK_FINDING notification created
        notif_stmt = (
            select(Notification)
            .where(
                Notification.user_id == "u-001",
                Notification.type == "HIGH_RISK_FINDING",
            )
            .order_by(Notification.created_at.desc())
        )
        notif = (await session.execute(notif_stmt)).scalars().first()
        assert notif is not None
        assert "Critical" in notif.title or "High" in notif.title
        assert "Remote Code Execution" in notif.message


@pytest.mark.asyncio
async def test_real_event_finding_status_updated(client: AsyncClient, assessor_headers: dict):
    """
    Verifies that transitioning a finding status emits a FINDING_STATUS_UPDATED notification.
    """
    # 1. Update finding status from OPEN to IN_PROGRESS via PATCH /findings/f-004
    patch_res = await client.patch(
        "/findings/f-004",
        headers=assessor_headers,
        json={"status": "in_progress", "notes": "Security analyst reviewing TLS cipher config."},
    )
    assert patch_res.status_code == 200

    # 2. Verify notification created in database
    async with TestSessionLocal() as session:
        notif_stmt = (
            select(Notification)
            .where(
                Notification.type == "FINDING_STATUS_UPDATED",
            )
            .order_by(Notification.created_at.desc())
        )
        notif = (await session.execute(notif_stmt)).scalars().first()
        assert notif is not None
        assert "Status Updated" in notif.title
        assert "IN_PROGRESS" in notif.message or "in_progress" in notif.message.lower()
