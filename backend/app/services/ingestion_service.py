"""Internal ingestion service contract for persisting engine-produced assets, services, and findings.

This module provides the formal persistence contract that the future scanning/reconnaissance
engine will call upon completion of assessment probe stages. All persistence operations
implement strict deduplication against existing database entities.
"""

from datetime import datetime, timezone
from typing import List, Optional
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.db.base import coerce_uuid, format_uuid
from backend.app.models.assessment import Assessment
from backend.app.models.asset import Asset
from backend.app.models.audit_log import AuditLog
from backend.app.models.finding import Finding
from backend.app.models.remediation import Remediation
from backend.app.models.service import Service
from backend.app.models.vulnerability_reference import VulnerabilityReference
from backend.app.services.notification_service import NotificationService
from backend.app.engine.net import redact_secrets_from_text


class DiscoveredServiceInput(BaseModel):
    name: str = Field(..., min_length=1, max_length=64)
    port: int = Field(..., ge=1, le=65535)
    protocol: str = Field(default="tcp", max_length=16)
    version: Optional[str] = Field(default=None, max_length=64)
    banner: Optional[str] = None


class DiscoveredAssetInput(BaseModel):
    hostname: str = Field(..., min_length=1, max_length=255)
    asset_type: str = Field(default="SUBDOMAIN", max_length=32)
    ip_address: Optional[str] = Field(default=None, max_length=64)
    risk_score: int = Field(default=0, ge=0, le=100)
    is_in_scope: bool = True
    services: List[DiscoveredServiceInput] = Field(default_factory=list)


class DiscoveredReferenceInput(BaseModel):
    cve_id: Optional[str] = Field(default=None, max_length=32)
    reference_url: str = Field(..., max_length=512)
    affected_versions: Optional[str] = Field(default=None, max_length=255)


class DiscoveredFindingInput(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    severity: str = Field(..., description="CRITICAL, HIGH, MEDIUM, LOW, or INFO")
    description: Optional[str] = None
    status: str = Field(default="OPEN")
    confidence: str = Field(default="CONFIRMED")
    cvss_score: Optional[float] = Field(default=None, ge=0.0, le=10.0)
    evidence: Optional[str] = None
    target_hostname: Optional[str] = None
    service_port: Optional[int] = None
    service_protocol: str = Field(default="tcp")
    references: List[DiscoveredReferenceInput] = Field(default_factory=list)
    remediation_notes: Optional[str] = None


class IngestionResult(BaseModel):
    assets_created: int = 0
    assets_updated: int = 0
    services_created: int = 0
    services_updated: int = 0
    findings_created: int = 0
    findings_updated: int = 0
    findings_deduplicated: int = 0
    asset_ids: List[str] = Field(default_factory=list)
    finding_ids: List[str] = Field(default_factory=list)


class IngestionService:
    @staticmethod
    async def ingest_engine_results(
        session: AsyncSession,
        assessment_id: str,
        assets: List[DiscoveredAssetInput],
        findings: List[DiscoveredFindingInput],
    ) -> IngestionResult:
        """Persists assets, services, and findings discovered by the engine with strict deduplication.

        Deduplication rules:
        - Assets: Deduplicated by case-insensitive hostname.
        - Services: Deduplicated by (asset_id, port, protocol).
        - Findings: Deduplicated by (assessment_id, asset_id, title).
        """
        result = IngestionResult()
        assessment_uuid = coerce_uuid(assessment_id)
        asset_map = {}  # hostname_lower -> Asset

        # -------------------------------------------------------------
        # 1. Process and deduplicate Assets & Services
        # -------------------------------------------------------------
        for asset_in in assets:
            host_clean = asset_in.hostname.strip()
            host_lower = host_clean.lower()

            # Query existing asset
            stmt = select(Asset).where(func.lower(Asset.hostname) == host_lower)
            res = await session.execute(stmt)
            existing_asset = res.scalar_one_or_none()

            if existing_asset:
                if asset_in.ip_address:
                    existing_asset.ip_address = asset_in.ip_address
                if asset_in.risk_score > existing_asset.risk_score:
                    existing_asset.risk_score = asset_in.risk_score
                existing_asset.updated_at = datetime.now(timezone.utc)
                target_asset = existing_asset
                result.assets_updated += 1
            else:
                target_asset = Asset(
                    hostname=host_clean,
                    asset_type=asset_in.asset_type.upper(),
                    ip_address=asset_in.ip_address,
                    risk_score=asset_in.risk_score,
                    is_in_scope=asset_in.is_in_scope,
                )
                session.add(target_asset)
                await session.flush()
                result.assets_created += 1

            asset_map[host_lower] = target_asset
            if format_uuid(target_asset.id) not in result.asset_ids:
                result.asset_ids.append(format_uuid(target_asset.id))

            # Process associated services
            for svc_in in asset_in.services:
                svc_stmt = select(Service).where(
                    Service.asset_id == target_asset.id,
                    Service.port == svc_in.port,
                    Service.protocol == svc_in.protocol.lower(),
                )
                svc_res = await session.execute(svc_stmt)
                existing_svc = svc_res.scalar_one_or_none()

                if existing_svc:
                    existing_svc.name = svc_in.name
                    if svc_in.version:
                        existing_svc.version = svc_in.version
                    if svc_in.banner:
                        existing_svc.banner = svc_in.banner
                    existing_svc.updated_at = datetime.now(timezone.utc)
                    result.services_updated += 1
                else:
                    new_svc = Service(
                        asset_id=target_asset.id,
                        name=svc_in.name,
                        port=svc_in.port,
                        protocol=svc_in.protocol.lower(),
                        version=svc_in.version,
                        banner=svc_in.banner,
                    )
                    session.add(new_svc)
                    await session.flush()
                    result.services_created += 1

        # -------------------------------------------------------------
        # 2. Process and deduplicate Findings
        # -------------------------------------------------------------
        for f_in in findings:
            # Resolve asset link
            target_asset_id = None
            target_service_id = None

            if f_in.target_hostname:
                clean_host_lower = f_in.target_hostname.strip().lower()
                matched_asset = asset_map.get(clean_host_lower)
                if not matched_asset:
                    stmt = select(Asset).where(func.lower(Asset.hostname) == clean_host_lower)
                    matched_asset = (await session.execute(stmt)).scalar_one_or_none()
                if matched_asset:
                    target_asset_id = matched_asset.id

                    # Resolve service link if port specified
                    if f_in.service_port:
                        svc_stmt = select(Service).where(
                            Service.asset_id == matched_asset.id,
                            Service.port == f_in.service_port,
                            Service.protocol == f_in.service_protocol.lower(),
                        )
                        svc_obj = (await session.execute(svc_stmt)).scalar_one_or_none()
                        if svc_obj:
                            target_service_id = svc_obj.id

            # Check if finding already exists in this assessment for this asset & title
            finding_stmt = select(Finding).where(
                Finding.assessment_id == assessment_uuid,
                Finding.title == f_in.title,
            )
            if target_asset_id is not None:
                finding_stmt = finding_stmt.where(Finding.asset_id == target_asset_id)

            existing_finding = (await session.execute(finding_stmt)).scalars().first()

            clean_evidence = redact_secrets_from_text(f_in.evidence) if f_in.evidence else None

            if existing_finding:
                # Deduplication hit: update evidence, confidence, and last_seen timestamp
                if clean_evidence:
                    existing_finding.evidence = clean_evidence
                if f_in.cvss_score is not None:
                    existing_finding.cvss_score = f_in.cvss_score
                existing_finding.confidence = f_in.confidence
                existing_finding.updated_at = datetime.now(timezone.utc)

                # Reopen if previously resolved or remediated
                if existing_finding.status in ("RESOLVED", "REMEDIATED", "FALSE_POSITIVE", "ACCEPTED_RISK"):
                    old_status = existing_finding.status
                    existing_finding.status = "OPEN"
                    audit_entry = AuditLog(
                        action="FINDING_REOPENED",
                        entity_type="FINDING",
                        entity_id=str(existing_finding.id),
                        log_metadata={
                            "assessment_id": str(assessment_uuid),
                            "title": existing_finding.title,
                            "previous_status": old_status,
                            "new_status": "OPEN",
                            "reason": "Vulnerability re-detected in subsequent assessment scan",
                        },
                    )
                    session.add(audit_entry)

                    # Reopened high-risk finding notification
                    if existing_finding.severity in ("CRITICAL", "HIGH"):
                        as_stmt = select(Assessment).where(Assessment.id == assessment_uuid)
                        as_obj = (await session.execute(as_stmt)).scalar_one_or_none()
                        if as_obj and as_obj.created_by:
                            await NotificationService.notify_high_risk_finding(
                                session=session,
                                user_id=as_obj.created_by,
                                finding=existing_finding,
                                assessment=as_obj,
                            )

                result.findings_updated += 1
                result.findings_deduplicated += 1
                result.finding_ids.append(format_uuid(existing_finding.id))
            else:
                # Create new Finding
                new_finding = Finding(
                    assessment_id=assessment_uuid,
                    asset_id=target_asset_id,
                    service_id=target_service_id,
                    title=f_in.title,
                    description=f_in.description,
                    severity=f_in.severity.upper(),
                    status=f_in.status.upper(),
                    confidence=f_in.confidence.upper(),
                    cvss_score=f_in.cvss_score,
                    evidence=clean_evidence,
                )
                session.add(new_finding)
                await session.flush()

                # Check if this finding reopens a previously resolved finding on the same asset across prior assessments
                if target_asset_id is not None:
                    prev_resolved_stmt = (
                        select(Finding)
                        .where(
                            Finding.asset_id == target_asset_id,
                            Finding.title == f_in.title,
                            Finding.id != new_finding.id,
                            Finding.status.in_(["RESOLVED", "REMEDIATED"]),
                        )
                        .limit(1)
                    )
                    prev_resolved = (await session.execute(prev_resolved_stmt)).scalars().first()
                    if prev_resolved:
                        cross_audit = AuditLog(
                            action="FINDING_REOPENED",
                            entity_type="FINDING",
                            entity_id=str(new_finding.id),
                            log_metadata={
                                "assessment_id": str(assessment_uuid),
                                "previous_finding_id": str(prev_resolved.id),
                                "title": new_finding.title,
                                "previous_status": prev_resolved.status,
                                "new_status": "OPEN",
                                "reason": "Finding recurred on asset after previous resolution",
                            },
                        )
                        session.add(cross_audit)

                # Add references
                for ref_in in f_in.references:
                    ref_obj = VulnerabilityReference(
                        finding_id=new_finding.id,
                        cve_id=ref_in.cve_id,
                        reference_url=ref_in.reference_url,
                        affected_versions=ref_in.affected_versions,
                    )
                    session.add(ref_obj)

                # Add baseline remediation record
                rem_obj = Remediation(
                    finding_id=new_finding.id,
                    resolution_notes=f_in.remediation_notes,
                )
                session.add(rem_obj)

                result.findings_created += 1
                result.finding_ids.append(format_uuid(new_finding.id))

                # Real event: emit notification when high-risk finding is created
                if new_finding.severity in ("CRITICAL", "HIGH"):
                    as_stmt = select(Assessment).where(Assessment.id == assessment_uuid)
                    as_obj = (await session.execute(as_stmt)).scalar_one_or_none()
                    if as_obj:
                        target_owner = as_obj.created_by or as_obj.initiated_by
                        if target_owner:
                            await NotificationService.notify_high_risk_finding(
                                session=session,
                                user_id=target_owner,
                                finding=new_finding,
                                assessment=as_obj,
                            )

        await session.flush()
        return result
