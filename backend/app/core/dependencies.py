"""
Core application dependencies.
Re-exports database session, authentication, RBAC, and client metadata dependencies.
"""

from backend.app.api.deps import (
    get_client_ip,
    get_current_user,
    get_db,
    get_request_id,
    get_user_agent,
    require_role,
    require_roles,
    security,
)

__all__ = [
    "get_db",
    "get_current_user",
    "require_role",
    "require_roles",
    "get_client_ip",
    "get_user_agent",
    "get_request_id",
    "security",
]

