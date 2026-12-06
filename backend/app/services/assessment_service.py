import logging
import uuid
from datetime import datetime, timedelta, timezone
from typing import List, Optional, Tuple
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import BackgroundTasks

from backend.app.core.config import settings
from backend.app.core.exceptions import (
    ConflictException,
    ForbiddenException,
    NotFoundException,
    RateLimitedException,
    ValidationException,
)
from backend.app.db.base import coerce_uuid
from backend.app.models.assessment import Assessment
from backend.app.models.assessment_job import AssessmentJob
from backend.app.models.assessment_step import AssessmentStep
from backend.app.models.assessment_target import AssessmentTarget
from backend.app.models.user import User
from backend.app.repositories.assessment_repository import AssessmentRepository
from backend.app.schemas.assessment import ALLOWED_SCAN_PROFILES, CreateAssessmentRequest
from backend.app.services.assessment_engine import AssessmentEngine, get_assessment_engine
from backend.app.services.audit_service import AuditService
from backend.app.services.notification_service import NotificationService
from backend.app.services.pipeline_runner import CANONICAL_STAGES
from backend.app.services.target_validation import TargetValidator, matches_lab_scope
from backend.app.services.target_verification import generate_verification_token

logger = logging.getLogger("reconshield.assessments")


class AssessmentService:
    @staticmethod
    def get_step_progress(assessment: Assessment) -> List[AssessmentStep]:
        """
        Derives the 5 pipeline stages directly from stored assessment_steps rows.
        Falls back to canonical stage definitions if steps have not yet been queried or seeded.
        """
        if getattr(assessment, "steps", None) and len(assessment.steps) > 0:
            return sorted(list(assessment.steps), key=lambda s: s.order_index)

        st = (assessment.status or "").upper()
        is_completed = st == "COMPLETED"
        is_running = st == "RUNNING"
        is_failed = st == "FAILED"

        steps: List[AssessmentStep] = []
        for stage in CANONICAL_STAGES:
            idx = stage["order_index"]
            key = stage["step_key"]
            label = stage["label"]
            msg = stage["honest_message"]

            if is_completed:
                state = "completed"
                step_msg = msg
            elif is_running:
                state = "in_progress" if idx == 0 else "pending"
                step_msg = f"{label} in progress" if idx == 0 else None
            elif is_failed:
                state = "failed" if idx == 0 else "pending"
                step_msg = (assessment.error_message or "Stage execution failed") if idx == 0 else None
            else:
                state = "pending"
                step_msg = None

            steps.append(
                AssessmentStep(
                    id=uuid.uuid5(uuid.NAMESPACE_DNS, f"{assessment.id}-s{idx + 1}"),
                    step_key=key,
                    label=label,
                    state=state,
                    message=step_msg,
                    assessment_id=coerce_uuid(assessment.id) or uuid.uuid4(),
                    order_index=idx,
                    started_at=assessment.started_at if state in ("completed", "in_progress") else None,
                    finished_at=assessment.completed_at if state == "completed" else None,
                )
            )

        return steps

    @staticmethod
    async def list_assessments(
        session: AsyncSession,
        user: User,
        page: int = 1,
        page_size: int = 20,
        status: Optional[str] = None,
        sort_by: Optional[str] = "startedAt",
        sort_dir: Optional[str] = "desc",
        search: Optional[str] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
    ) -> Tuple[List[Assessment], int]:
        """
        Lists assessments respecting the role-based permission matrix and ownership rules:
        - Admins see all assessments across all assessors.
        - Assessors see assessments they created (including drafts) plus non-draft assessments.
        - Viewers see all non-draft assessments in read-only mode.
        """
        items, total = await AssessmentRepository.list_assessments(
            session=session,
            page=page,
            page_size=page_size,
            status=status,
            sort_by=sort_by,
            sort_dir=sort_dir,
            search=search,
            start_date=start_date,
            end_date=end_date,
            user_id=str(user.id) if user else None,
            user_role=user.role if user else None,
        )
        return items, total

    @staticmethod
    async def get_assessment(
        session: AsyncSession,
        user: User,
        assessment_id: str,
    ) -> Assessment:
        """
        Retrieves a single assessment by ID with strict ownership verification:
        DRAFT assessments can only be viewed by their creator or an administrator.
        """
        assessment = await AssessmentRepository.get_by_id(session, assessment_id)
        if not assessment:
            raise NotFoundException("Assessment", assessment_id)

        # Enforce draft privacy ownership rules
        role_norm = (user.role or "").lower()
        if (assessment.status or "").upper() == "DRAFT" and role_norm != "admin":
            if not assessment.created_by or str(assessment.created_by) != str(user.id):
                raise ForbiddenException("You do not have permission to view this draft assessment.")

        return assessment

    @staticmethod
    async def create_assessment(
        session: AsyncSession,
        user: User,
        data: CreateAssessmentRequest,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> Assessment:
        """
        Create flow:
        1. Authenticate & require ASSESSOR or ADMIN role.
        2. Validate profile (BASIC or EXTENDED_LAB only; reject unrestricted scan modes).
        3. Run B5 target and scope validation with SSRF defense.
        4. Require explicit authorization_confirmed attestation.
        5. Check for active scan conflicts.
        6. Create target and assessment records in DRAFT state in one transaction.
        7. Write immutable audit log event.
        """
        # 1. Server-side RBAC check
        role_norm = (user.role or "").lower()
        if role_norm not in ["admin", "security_assessor"]:
            raise ForbiddenException("Initiating security assessments requires ASSESSOR or ADMIN role")

        # 1b. Anti-abuse & Engine Hardening: Emergency Kill Switch & Global/User Quotas
        if getattr(settings, "ENGINE_KILL_SWITCH", False):
            raise ForbiddenException(
                message="Engine emergency kill-switch is active. Assessment dispatch and probe creation are blocked.",
                code="KILL_SWITCH_ACTIVE",
            )

        # Quota: Global Concurrent Assessments
        max_global = getattr(settings, "QUOTA_MAX_CONCURRENT_GLOBAL", 10)
        global_active = (await session.execute(
            select(func.count(Assessment.id)).where(Assessment.status.in_(["RUNNING", "QUEUED"]))
        )).scalar() or 0
        if global_active >= max_global:
            raise RateLimitedException(
                message=f"Global concurrent assessment quota reached ({max_global}). System is at capacity, please retry later.",
                retry_after=60,
            )

        # Quota: User Concurrent Assessments
        max_user = getattr(settings, "QUOTA_MAX_CONCURRENT_PER_USER", 2)
        user_active = (await session.execute(
            select(func.count(Assessment.id)).where(
                Assessment.created_by == user.id,
                Assessment.status.in_(["RUNNING", "QUEUED"]),
            )
        )).scalar() or 0
        if user_active >= max_user:
            raise RateLimitedException(
                message=f"Maximum concurrent assessments per user reached ({max_user}). Please wait for active assessments to finish.",
                retry_after=30,
            )

        # Quota: User Daily Assessment Cap
        max_daily = getattr(settings, "QUOTA_MAX_PER_DAY_PER_USER", 50)
        since_24h = datetime.now(timezone.utc) - timedelta(days=1)
        daily_count = (await session.execute(
            select(func.count(Assessment.id)).where(
                Assessment.created_by == user.id,
                Assessment.created_at >= since_24h,
            )
        )).scalar() or 0
        if daily_count >= max_daily:
            raise RateLimitedException(
                message=f"Daily assessment quota exceeded ({max_daily} per day). Limit resets in 24 hours.",
                retry_after=3600,
            )

        # 2. Strict profile validation (no unrestricted scan modes)
        if not data.profile or data.profile not in ALLOWED_SCAN_PROFILES:
            raise ValidationException(
                message=f"Invalid scan profile '{data.profile}'. Only BASIC and EXTENDED_LAB profiles are permitted (no unrestricted scan modes).",
                code="INVALID_SCAN_PROFILE",
            )
        mapped_assessment_type = ALLOWED_SCAN_PROFILES[data.profile]

        # 3. Explicit authorization attestation check
        if not data.authorized:
            raise ForbiddenException(
                message="Legal authorization must be explicitly confirmed before creating an assessment.",
                code="FORBIDDEN",
            )

        # 4. Zero-Trust Target & Scope Validation (SSRF defense, DNS resolution, perimeter boundary check)
        pinned_target = await TargetValidator.validate(
            session=session,
            user=user,
            raw_url=data.target_url,
            authorized_attestation=data.authorized,
            ip_address=ip_address,
            user_agent=user_agent,
        )

        canonical_url = pinned_target.normalized_url

        # 5. Check for active scan conflicts on the validated target
        existing_active = await AssessmentRepository.get_active_by_target(session, canonical_url)
        if not existing_active and canonical_url != data.target_url:
            existing_active = await AssessmentRepository.get_active_by_target(session, data.target_url)

        if existing_active:
            raise ConflictException(
                message=f"An assessment is already currently running for {data.target_url}. Please wait for it to finish.",
                code="ASSESSMENT_ALREADY_RUNNING",
            )

        # Quota: Minimum interval between scans of same target
        min_interval_sec = getattr(settings, "QUOTA_MIN_INTERVAL_SAME_TARGET_SECONDS", 60)
        recent_stmt = (
            select(Assessment)
            .where(
                or_(
                    Assessment.targets.any(AssessmentTarget.url == canonical_url),
                    Assessment.targets.any(AssessmentTarget.url == data.target_url),
                )
            )
            .order_by(Assessment.created_at.desc())
            .limit(1)
        )
        recent_assessment = (await session.execute(recent_stmt)).scalars().first()
        if recent_assessment and recent_assessment.created_at:
            now_utc = datetime.now(timezone.utc)
            recent_created = recent_assessment.created_at
            if recent_created.tzinfo is None:
                recent_created = recent_created.replace(tzinfo=timezone.utc)
            elapsed = (now_utc - recent_created).total_seconds()
            if elapsed < min_interval_sec:
                wait_sec = max(1, int(min_interval_sec - elapsed))
                raise ConflictException(
                    message=f"Target assessment cooldown active: an assessment for {canonical_url} was initiated {int(elapsed)}s ago. Minimum interval is {min_interval_sec}s. Retry after {wait_sec}s.",
                    code="TARGET_RATE_LIMIT_COOLDOWN",
                )

        now = datetime.now(timezone.utc)
        assessment_id = f"a-{uuid.uuid4().hex[:8]}"
        report_id = f"RS-{now.year}-{uuid.uuid4().hex[:4].upper()}"

        # 6. Create assessment in DRAFT state (no job row yet)
        assessment = Assessment(
            id=assessment_id,
            name=f"Security Assessment: {pinned_target.hostname}",
            report_id=report_id,
            target_url=canonical_url,
            profile=data.profile,
            assessment_type=mapped_assessment_type,
            status="DRAFT",
            authorization_confirmed=True,
            started_at=None,
            completed_at=None,
            progress=0,
            highest_severity=None,
            findings_count=0,
            critical_count=0,
            high_count=0,
            medium_count=0,
            low_count=0,
            informational_count=0,
            assets_discovered=1,
            created_by=user.id,
            initiated_by=user.name or user.email,
            notes=data.notes,
        )

        # Generate target ownership verification challenge
        # Use existing verified scope token if available (e.g. rs-verify-...), otherwise generate new token
        if pinned_target.scope_token and pinned_target.scope_token.startswith("rs-verify-"):
            v_token = pinned_target.scope_token
        else:
            v_token = generate_verification_token()
        ttl_days = getattr(settings, "TARGET_VERIFICATION_TOKEN_TTL_DAYS", 30)
        v_expires = now + timedelta(days=ttl_days)
        is_admin_user = (user.role or "").lower() == "admin"
        is_lab = matches_lab_scope(pinned_target.hostname, None, settings.ALLOWED_LAB_SCOPES)
        auto_verify = is_admin_user and is_lab

        # Create target record in same transaction
        target = AssessmentTarget(
            assessment=assessment,
            url=canonical_url,
            hostname=pinned_target.hostname,
            protocol=pinned_target.scheme,
            port=pinned_target.port,
            scope_definition=pinned_target.scope_token or f"{pinned_target.hostname} verified authorized scope",
            authorization_confirmed=True,
            verification_token=v_token,
            verification_status="VERIFIED" if auto_verify else "UNVERIFIED",
            verification_method="LAB_SCOPE" if auto_verify else None,
            verified_at=now if auto_verify else None,
            verification_expires_at=v_expires,
        )
        assessment.targets.append(target)

        # Seed the 5 canonical assessment steps in pending state
        for stage in CANONICAL_STAGES:
            step = AssessmentStep(
                step_key=stage["step_key"],
                label=stage["label"],
                state="pending",
                message=None,
                order_index=stage["order_index"],
            )
            assessment.steps.append(step)

        await AssessmentRepository.create(session, assessment)

        # 7. Write immutable audit log event
        await AuditService.log_event(
            session=session,
            action="CREATE_ASSESSMENT",
            resource_type="Assessment",
            resource_id=assessment.id,
            user_id=user.id,
            user_email=user.email,
            details={
                "targetUrl": canonical_url,
                "hostname": pinned_target.hostname,
                "profile": data.profile,
                "assessmentType": mapped_assessment_type,
                "reportId": report_id,
                "assessmentStatus": "DRAFT",
            },
            ip_address=ip_address,
            user_agent=user_agent,
            status="success",
        )

        return assessment

    @staticmethod
    async def start_assessment(
        session: AsyncSession,
        user: User,
        assessment_id: str,
        background_tasks: Optional[BackgroundTasks] = None,
        engine: Optional[AssessmentEngine] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> Assessment:
        """
        Start flow:
        1. Authenticate & require ASSESSOR or ADMIN.
        2. Ownership check: Assessors can only start assessments they created.
        3. Validate state transition: ONLY DRAFT assessments can start.
        4. Create assessment_jobs row with status QUEUED.
        5. Set assessment status to QUEUED and started_at timestamp.
        6. Write audit log event.
        7. Hand job to AssessmentEngine (NotConfiguredEngine leaves it QUEUED).
        """
        # 1. RBAC check
        role_norm = (user.role or "").lower()
        if role_norm not in ["admin", "security_assessor"]:
            raise ForbiddenException("Starting security assessments requires ASSESSOR or ADMIN role")

        if getattr(settings, "ENGINE_KILL_SWITCH", False):
            raise ForbiddenException(
                message="Engine emergency kill-switch is active. Assessment start blocked.",
                code="KILL_SWITCH_ACTIVE",
            )

        assessment = await AssessmentRepository.get_by_id(session, assessment_id)
        if not assessment:
            raise NotFoundException("Assessment", assessment_id)

        # 2. Server-side Ownership check
        if role_norm != "admin" and assessment.created_by and str(assessment.created_by) != str(user.id):
            raise ForbiddenException("You do not have permission to start this assessment.")

        # 3. State transition validation: only DRAFT can start
        current_status = (assessment.status or "").upper()
        if current_status != "DRAFT":
            raise ConflictException(
                f"Invalid state transition: only DRAFT assessments can be started. "
                f"Current status of '{assessment_id}' is '{assessment.status}'."
            )

        now = datetime.now(timezone.utc)

        # 4. Create assessment_jobs row
        job = AssessmentJob(
            assessment=assessment,
            status="QUEUED",
            attempts=0,
            queued_at=now,
        )
        assessment.jobs.append(job)

        # 5. Transition status to QUEUED
        assessment.status = "QUEUED"
        assessment.started_at = now
        await session.flush()

        # 6. Write audit trail event
        await AuditService.log_event(
            session=session,
            action="START_ASSESSMENT",
            resource_type="Assessment",
            resource_id=assessment.id,
            user_id=user.id,
            user_email=user.email,
            details={
                "targetUrl": assessment.target_url,
                "profile": assessment.profile,
                "jobId": str(job.id),
                "assessmentStatus": "QUEUED",
            },
            ip_address=ip_address,
            user_agent=user_agent,
            status="success",
        )

        # 7. Hand job to AssessmentEngine interface
        active_engine = engine or get_assessment_engine()
        if background_tasks:
            background_tasks.add_task(active_engine.run, job)
        else:
            await active_engine.run(job)

        return assessment

    @staticmethod
    async def cancel_assessment(
        session: AsyncSession,
        user: User,
        assessment_id: str,
        engine: Optional[AssessmentEngine] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> Assessment:
        """
        Cancel flow:
        1. Authenticate & require ASSESSOR or ADMIN.
        2. Ownership check: Assessors can only cancel their own assessments.
        3. Validate allowed state transitions (DRAFT, QUEUED, RUNNING -> CANCELLED).
        4. Update job and assessment statuses to CANCELLED.
        5. Invoke engine cancel hook.
        6. Write audit log event.
        """
        # 1. RBAC check
        role_norm = (user.role or "").lower()
        if role_norm not in ["admin", "security_assessor"]:
            raise ForbiddenException("Cancelling security assessments requires ASSESSOR or ADMIN role")

        assessment = await AssessmentRepository.get_by_id(session, assessment_id)
        if not assessment:
            raise NotFoundException("Assessment", assessment_id)

        # 2. Server-side Ownership check
        if role_norm != "admin" and assessment.created_by and str(assessment.created_by) != str(user.id):
            raise ForbiddenException("You do not have permission to cancel this assessment.")

        # 3. Transition validation
        current_status = (assessment.status or "").upper()
        if current_status in ["COMPLETED", "FAILED", "CANCELLED"]:
            raise ConflictException(
                f"Assessment '{assessment_id}' is already {assessment.status} and cannot be cancelled."
            )

        now = datetime.now(timezone.utc)
        previous_status = assessment.status

        # 4. Update assessment
        assessment.status = "CANCELLED"
        assessment.completed_at = now

        # Update any in-flight or queued jobs
        active_engine = engine or get_assessment_engine()
        for job in assessment.jobs:
            job.cancel_requested = True
            if (job.status or "").upper() in ["QUEUED", "RUNNING"]:
                if (job.status or "").upper() == "QUEUED":
                    job.status = "CANCELLED"
                    job.finished_at = now
                await active_engine.cancel(job)

        # Transition pending and in-progress steps to skipped
        for step in assessment.steps:
            if step.state in ("pending", "in_progress"):
                step.state = "skipped"
                step.finished_at = now
                step.message = "Stage skipped due to assessment cancellation"

        await session.flush()

        # 5. Write audit trail event
        await AuditService.log_event(
            session=session,
            action="CANCEL_ASSESSMENT",
            resource_type="Assessment",
            resource_id=assessment.id,
            user_id=user.id,
            user_email=user.email,
            details={
                "previousStatus": previous_status,
                "assessmentStatus": "CANCELLED",
            },
            ip_address=ip_address,
            user_agent=user_agent,
            status="success",
        )

        return assessment

    @staticmethod
    async def complete_assessment(
        session: AsyncSession,
        assessment_id: str,
        notes: Optional[str] = None,
    ) -> Assessment:
        """Marks assessment as COMPLETED and dispatches notification to the owner."""
        assessment = await AssessmentRepository.get_by_id(session, assessment_id)
        if not assessment:
            raise NotFoundException("Assessment", assessment_id)

        assessment.status = "COMPLETED"
        assessment.completed_at = datetime.now(timezone.utc)
        if notes:
            assessment.notes = notes
        await session.flush()

        owner_id = assessment.created_by or assessment.initiated_by
        if owner_id:
            await NotificationService.notify_assessment_completed(
                session=session,
                user_id=owner_id,
                assessment=assessment,
            )

        await AuditService.log_event(
            session=session,
            action="ASSESSMENT_COMPLETED",
            resource_type="Assessment",
            resource_id=assessment_id,
            user_id=assessment.created_by,
            user_email=getattr(assessment, "initiated_by", None),
            details={
                "targetUrl": assessment.target_url,
                "findingsCount": assessment.findings_count,
                "highestSeverity": assessment.highest_severity,
                "status": "COMPLETED",
            },
            status="success",
        )

        return assessment

    @staticmethod
    async def fail_assessment(
        session: AsyncSession,
        assessment_id: str,
        error_message: str,
    ) -> Assessment:
        """Marks assessment as FAILED and dispatches notification to the owner."""
        assessment = await AssessmentRepository.get_by_id(session, assessment_id)
        if not assessment:
            raise NotFoundException("Assessment", assessment_id)

        assessment.status = "FAILED"
        assessment.completed_at = datetime.now(timezone.utc)
        assessment.error_message = error_message
        await session.flush()

        owner_id = assessment.created_by or assessment.initiated_by
        if owner_id:
            await NotificationService.notify_assessment_failed(
                session=session,
                user_id=owner_id,
                assessment=assessment,
                error_message=error_message,
            )

        await AuditService.log_event(
            session=session,
            action="ASSESSMENT_FAILED",
            resource_type="Assessment",
            resource_id=assessment_id,
            user_id=assessment.created_by,
            user_email=getattr(assessment, "initiated_by", None),
            details={
                "targetUrl": assessment.target_url,
                "errorMessage": error_message,
                "status": "FAILED",
            },
            status="failure",
        )

        return assessment
