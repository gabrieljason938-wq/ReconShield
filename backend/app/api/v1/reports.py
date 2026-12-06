from typing import List
from fastapi import APIRouter, Depends, Query, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.api.deps import (
    get_client_ip,
    get_current_user,
    get_request_id,
    get_user_agent,
    require_roles,
)
from backend.app.core.rate_limit import RateLimit
from backend.app.db.session import get_db
from backend.app.models.user import User
from backend.app.schemas.common import ApiEnvelope
from backend.app.schemas.report import ReportCreateRequest, ReportResponse
from backend.app.services.audit_service import AuditService
from backend.app.services.report_service import ReportService

router = APIRouter(prefix="/reports", tags=["Reports"])


def _serialize_report(r) -> ReportResponse:
    return ReportResponse(
        id=r.id,
        assessment_id=r.assessment_id,
        report_id=r.report_number if hasattr(r, "report_number") else r.report_id,
        generated_at=r.generated_at,
        generated_by=r.generated_by,
        summary=r.summary,
        findings_count=r.findings_count,
        critical_count=r.critical_count,
        high_count=r.high_count,
        medium_count=r.medium_count,
        low_count=r.low_count,
        informational_count=r.informational_count,
        target_url=r.target_url,
        profile=r.profile,
        formats=r.formats or ["pdf", "csv", "json"],
        download_url=r.download_url,
        snapshot=getattr(r, "snapshot_data", None),
    )


@router.get("", response_model=ApiEnvelope[List[ReportResponse]])
async def list_reports(
    request: Request,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> ApiEnvelope[List[ReportResponse]]:
    """Lists security assessment reports. Accessible to VIEWER, ASSESSOR, and ADMIN."""
    reports = await ReportService.list_reports(session)
    return ApiEnvelope(
        data=[_serialize_report(r) for r in reports],
        is_mock=False,
        request_id=get_request_id(request),
    )


@router.post("", response_model=ApiEnvelope[ReportResponse], status_code=status.HTTP_201_CREATED)
async def create_report(
    body: ReportCreateRequest,
    request: Request,
    current_user: User = Depends(require_roles("ASSESSOR", "ADMIN")),
    session: AsyncSession = Depends(get_db),
) -> ApiEnvelope[ReportResponse]:
    """Generates an immutable security assessment report snapshot. Requires ASSESSOR or ADMIN."""
    report = await ReportService.create_report(
        session=session,
        assessment_id=body.assessment_id,
        user_id=str(current_user.id),
        summary=body.summary,
    )

    # Audit report generation
    await AuditService.log_audit(
        session=session,
        user_id=current_user.id,
        action="GENERATE_REPORT",
        entity_type="Report",
        entity_id=str(report.id),
        metadata={
            "assessment_id": str(report.assessment_id),
            "report_number": report.report_number,
            "findings_count": report.findings_count,
        },
        ip_address=get_client_ip(request),
        user_agent=get_user_agent(request),
        user_email=current_user.email,
        status="success",
    )

    return ApiEnvelope(
        data=_serialize_report(report),
        is_mock=False,
        request_id=get_request_id(request),
    )


@router.get("/{id}/export.csv", dependencies=[Depends(RateLimit("report_export", default_limit=20))])
async def export_report_csv_direct(
    id: str,
    request: Request,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> Response:
    """Exports assessment findings report in formula-injection-safe CSV format."""
    csv_data = await ReportService.export_csv(session, id)
    await AuditService.log_audit(
        session=session,
        user_id=current_user.id,
        action="GENERATE_REPORT_CSV",
        entity_type="Report",
        entity_id=id,
        metadata={"format": "csv"},
        ip_address=get_client_ip(request),
        user_agent=get_user_agent(request),
        user_email=current_user.email,
        status="success",
    )
    return Response(
        content=csv_data,
        media_type="text/csv",
        headers={
            "Content-Disposition": f'attachment; filename="reconshield-report-{id}.csv"'
        },
    )


@router.get("/{id}/export.pdf", dependencies=[Depends(RateLimit("report_export", default_limit=20))])
async def export_report_pdf_direct(
    id: str,
    request: Request,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> Response:
    """Exports executive security assessment report in PDF format."""
    pdf_bytes = await ReportService.export_pdf(session, id)
    await AuditService.log_audit(
        session=session,
        user_id=current_user.id,
        action="GENERATE_REPORT_PDF",
        entity_type="Report",
        entity_id=id,
        metadata={"format": "pdf"},
        ip_address=get_client_ip(request),
        user_agent=get_user_agent(request),
        user_email=current_user.email,
        status="success",
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="reconshield-report-{id}.pdf"'
        },
    )


@router.get("/{id}/export.json", dependencies=[Depends(RateLimit("report_export", default_limit=20))])
async def export_report_json_direct(
    id: str,
    request: Request,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> Response:
    """Exports assessment findings report in JSON format."""
    json_data = await ReportService.export_json(session, id)
    await AuditService.log_audit(
        session=session,
        user_id=current_user.id,
        action="GENERATE_REPORT_JSON",
        entity_type="Report",
        entity_id=id,
        metadata={"format": "json"},
        ip_address=get_client_ip(request),
        user_agent=get_user_agent(request),
        user_email=current_user.email,
        status="success",
    )
    return Response(
        content=json_data,
        media_type="application/json",
        headers={
            "Content-Disposition": f'attachment; filename="reconshield-report-{id}.json"'
        },
    )


@router.get(
    "/{assessment_id}/export",
    dependencies=[Depends(RateLimit("report_export", default_limit=20))],
)
async def export_report(
    assessment_id: str,
    request: Request,
    format: str = Query("csv", pattern="^(csv|pdf|json)$"),
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> Response:
    """Exports assessment findings in sanitized CSV, JSON, or executive PDF format."""
    ip_address = get_client_ip(request)
    user_agent = get_user_agent(request)

    if format == "csv":
        csv_data = await ReportService.export_csv(session, assessment_id)
        await AuditService.log_audit(
            session=session,
            user_id=current_user.id,
            action="GENERATE_REPORT_CSV",
            entity_type="Report",
            entity_id=assessment_id,
            metadata={"format": "csv"},
            ip_address=ip_address,
            user_agent=user_agent,
            user_email=current_user.email,
            status="success",
        )
        return Response(
            content=csv_data,
            media_type="text/csv",
            headers={
                "Content-Disposition": f'attachment; filename="reconshield-report-{assessment_id}.csv"'
            },
        )
    elif format == "json":
        json_data = await ReportService.export_json(session, assessment_id)
        await AuditService.log_audit(
            session=session,
            user_id=current_user.id,
            action="GENERATE_REPORT_JSON",
            entity_type="Report",
            entity_id=assessment_id,
            metadata={"format": "json"},
            ip_address=ip_address,
            user_agent=user_agent,
            user_email=current_user.email,
            status="success",
        )
        return Response(
            content=json_data,
            media_type="application/json",
            headers={
                "Content-Disposition": f'attachment; filename="reconshield-report-{assessment_id}.json"'
            },
        )
    else:
        pdf_bytes = await ReportService.export_pdf(session, assessment_id)
        await AuditService.log_audit(
            session=session,
            user_id=current_user.id,
            action="GENERATE_REPORT_PDF",
            entity_type="Report",
            entity_id=assessment_id,
            metadata={"format": "pdf"},
            ip_address=ip_address,
            user_agent=user_agent,
            user_email=current_user.email,
            status="success",
        )
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={
                "Content-Disposition": f'attachment; filename="reconshield-report-{assessment_id}.pdf"'
            },
        )


@router.get("/{id}", response_model=ApiEnvelope[ReportResponse])
async def get_report(
    id: str,
    request: Request,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> ApiEnvelope[ReportResponse]:
    """Retrieves security report metadata and snapshot for an assessment or report ID."""
    report = await ReportService.get_report(session, id)
    return ApiEnvelope(
        data=_serialize_report(report),
        is_mock=False,
        request_id=get_request_id(request),
    )
