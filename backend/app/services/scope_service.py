import uuid
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.core.exceptions import NotFoundException
from backend.app.models.assessment_scope import AssessmentScope
from backend.app.models.user import User
from backend.app.repositories.scope_repository import ScopeRepository
from backend.app.services.audit_service import AuditService


class ScopeService:
    @staticmethod
    async def create_scope(
        session: AsyncSession,
        user: User,
        pattern: str,
        owner: str = "Authorized Organization",
        scope_type: str = "DOMAIN",
        verification_status: str = "VERIFIED",
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> AssessmentScope:
        scope = AssessmentScope(
            pattern=pattern.lower().strip(),
            owner=owner,
            verification_status=verification_status,
            created_by=user.id,
            scope_token=f"SCP-{uuid.uuid4().hex[:8].upper()}",
        )
        created = await ScopeRepository.create(session, scope)

        await AuditService.log_audit(
            session=session,
            user_id=user.id,
            action="SCOPE_CREATED",
            entity_type="AssessmentScope",
            entity_id=str(created.id),
            metadata={
                "pattern": created.pattern,
                "owner": created.owner,
                "scopeType": scope_type,
                "verificationStatus": created.verification_status,
            },
            ip_address=ip_address,
            user_email=user.email,
            user_agent=user_agent,
            status="success",
        )
        return created

    @staticmethod
    async def update_scope_verification(
        session: AsyncSession,
        user: User,
        scope_id: uuid.UUID,
        verification_status: str,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> AssessmentScope:
        from sqlalchemy import select

        stmt = select(AssessmentScope).where(AssessmentScope.id == scope_id)
        result = await session.execute(stmt)
        scope = result.scalar_one_or_none()
        if not scope:
            raise NotFoundException("AssessmentScope", str(scope_id))

        old_status = scope.verification_status
        scope.verification_status = verification_status
        await session.flush()

        await AuditService.log_audit(
            session=session,
            user_id=user.id,
            action="SCOPE_UPDATED",
            entity_type="AssessmentScope",
            entity_id=str(scope.id),
            metadata={
                "pattern": scope.pattern,
                "previousStatus": old_status,
                "newStatus": verification_status,
            },
            ip_address=ip_address,
            user_email=user.email,
            user_agent=user_agent,
            status="success",
        )
        return scope
