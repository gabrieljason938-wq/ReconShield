import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple, Union
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.core.config import settings
from backend.app.models.audit_log import AuditLog
from backend.app.repositories.audit_repository import AuditRepository


class AuditService:
    @staticmethod
    def sanitize_metadata(metadata: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Recursively redacts passwords, tokens, API keys, and cryptographic secrets.
        Ensures that sensitive credentials are never written to audit storage.
        """
        if not metadata or not isinstance(metadata, dict):
            return {}

        sensitive_substrings = (
            "password",
            "token",
            "secret",
            "authorization",
            "api_key",
            "apikey",
            "credential",
            "private_key",
            "hash",
            "cookie",
            "csrf",
        )

        sanitized: Dict[str, Any] = {}
        for key, value in metadata.items():
            key_lower = str(key).lower()

            # Check key name for sensitive terms
            if any(term in key_lower for term in sensitive_substrings):
                sanitized[key] = "[REDACTED]"
            elif isinstance(value, dict):
                sanitized[key] = AuditService.sanitize_metadata(value)
            elif isinstance(value, (list, tuple)):
                sanitized[key] = [
                    AuditService.sanitize_metadata(item) if isinstance(item, dict) else item
                    for item in value
                ]
            elif isinstance(value, str) and (value.startswith("eyJ") and len(value) > 30):
                # Detect inline JWT tokens
                sanitized[key] = "[REDACTED_JWT]"
            else:
                sanitized[key] = value

        return sanitized

    @classmethod
    async def log_audit(
        cls,
        user_id: Optional[Union[str, uuid.UUID]],
        action: str,
        entity_type: str,
        entity_id: Optional[Union[str, uuid.UUID]] = None,
        metadata: Optional[Dict[str, Any]] = None,
        ip_address: Optional[str] = None,
        session: Optional[AsyncSession] = None,
        user_email: Optional[str] = None,
        user_agent: Optional[str] = None,
        status: str = "success",
    ) -> Optional[AuditLog]:
        """
        Canonical audit logging interface:
        log_audit(user_id, action, entity_type, entity_id, metadata, ip_address)
        Enforces automated secret redaction and persists the entry into the audit trail.
        """
        if not settings.AUDIT_LOG_ENABLED:
            return None

        # Sanitize metadata to remove any secret or sensitive values
        clean_metadata = cls.sanitize_metadata(metadata)

        # Ensure operational contextual fields are stored inside metadata
        if user_email and "user_email" not in clean_metadata:
            clean_metadata["user_email"] = user_email
        if user_agent and "user_agent" not in clean_metadata:
            clean_metadata["user_agent"] = user_agent
        if status and "status" not in clean_metadata:
            clean_metadata["status"] = status

        # Normalize user_id
        parsed_user_id: Optional[uuid.UUID] = None
        if user_id:
            try:
                parsed_user_id = uuid.UUID(str(user_id)) if not isinstance(user_id, uuid.UUID) else user_id
            except ValueError:
                parsed_user_id = None
                clean_metadata["raw_user_id"] = str(user_id)

        audit_entry = AuditLog(
            id=uuid.uuid4(),
            user_id=parsed_user_id,
            action=action,
            entity_type=entity_type,
            entity_id=str(entity_id) if entity_id is not None else None,
            log_metadata=clean_metadata,
            ip_address=ip_address,
        )

        if session is not None:
            await AuditRepository.create(session, audit_entry)
            return audit_entry
        else:
            from backend.app.db.session import AsyncSessionLocal

            async with AsyncSessionLocal() as local_session:
                await AuditRepository.create(local_session, audit_entry)
                await local_session.commit()
            return audit_entry

    @classmethod
    async def log_event(
        cls,
        session: Optional[AsyncSession] = None,
        action: str = "",
        resource_type: str = "",
        resource_id: Optional[Union[str, uuid.UUID]] = None,
        user_id: Optional[Union[str, uuid.UUID]] = None,
        user_email: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
        status: str = "success",
    ) -> Optional[AuditLog]:
        """
        Backward-compatibility layer for existing codebase invocations.
        Routes transparently into canonical `log_audit`.
        """
        return await cls.log_audit(
            user_id=user_id,
            action=action,
            entity_type=resource_type,
            entity_id=resource_id,
            metadata=details,
            ip_address=ip_address,
            session=session,
            user_email=user_email,
            user_agent=user_agent,
            status=status,
        )

    @staticmethod
    async def list_audit_logs(
        session: AsyncSession,
        page: int = 1,
        per_page: int = 20,
        action: Optional[str] = None,
        entity_type: Optional[str] = None,
        user_id: Optional[Union[str, uuid.UUID]] = None,
        status: Optional[str] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
    ) -> Tuple[List[AuditLog], int]:
        """Retrieves paginated and filtered audit logs for administrator review."""
        return await AuditRepository.list_paginated(
            session=session,
            page=page,
            per_page=per_page,
            action=action,
            entity_type=entity_type,
            user_id=user_id,
            status=status,
            start_date=start_date,
            end_date=end_date,
        )
