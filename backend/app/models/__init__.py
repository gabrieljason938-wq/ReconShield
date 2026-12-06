from backend.app.db.base import Base, JSONType, TimestampMixin
from backend.app.models.role import Role, RoleName, UserRole
from backend.app.models.user import User
from backend.app.models.assessment import Assessment, AssessmentStatus, AssessmentType
from backend.app.models.assessment_step import AssessmentStep
from backend.app.models.assessment_target import AssessmentTarget
from backend.app.models.assessment_scope import AssessmentScope
from backend.app.models.assessment_job import AssessmentJob, JobStatus
from backend.app.models.asset import Asset, AssetType
from backend.app.models.service import Service
from backend.app.models.finding import Finding, FindingSeverity, FindingStatus
from backend.app.models.vulnerability_reference import VulnerabilityReference
from backend.app.models.remediation import Remediation
from backend.app.models.report import Report
from backend.app.models.notification import Notification, NotificationType
from backend.app.models.audit_log import AuditLog
from backend.app.models.cve_cache import CVECache
from backend.app.models.request_log import RequestLog
from backend.app.models.revoked_token import RevokedToken

# Also keep backward compatibility aliases for any older test shims
AuthorizedScope = AssessmentScope

__all__ = [
    "Base",
    "JSONType",
    "TimestampMixin",
    "Role",
    "RoleName",
    "UserRole",
    "User",
    "Assessment",
    "AssessmentStep",
    "AssessmentType",
    "AssessmentStatus",
    "AssessmentTarget",
    "AssessmentScope",
    "AuthorizedScope",
    "AssessmentJob",
    "JobStatus",
    "Asset",
    "AssetType",
    "Service",
    "Finding",
    "FindingSeverity",
    "FindingStatus",
    "VulnerabilityReference",
    "CVECache",
    "Remediation",
    "Report",
    "Notification",
    "NotificationType",
    "AuditLog",
    "RequestLog",
    "RevokedToken",
]
