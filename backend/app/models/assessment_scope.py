import uuid
from typing import Optional, TYPE_CHECKING
from sqlalchemy import CheckConstraint, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.ext.hybrid import hybrid_property
from backend.app.db.base import Base, CoerceUUID, TimestampMixin

if TYPE_CHECKING:
    from backend.app.models.user import User


class AssessmentScope(Base, TimestampMixin):
    __tablename__ = "assessment_scopes"

    id: Mapped[uuid.UUID] = mapped_column(
        CoerceUUID, primary_key=True, default=uuid.uuid4
    )
    pattern: Mapped[str] = mapped_column(
        String(255), unique=True, index=True, nullable=False
    )
    owner: Mapped[str] = mapped_column(String(255), nullable=False)
    created_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        CoerceUUID, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    verification_status: Mapped[str] = mapped_column(
        String(32), default="VERIFIED", nullable=False
    )
    scope_token: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)

    creator: Mapped[Optional["User"]] = relationship("User", foreign_keys=[created_by])

    __table_args__ = (
        CheckConstraint(
            "verification_status IN ('VERIFIED', 'PENDING', 'EXPIRED', 'REVOKED')",
            name="chk_scope_verification_status",
        ),
    )

    # Backward compatibility alias as hybrid_property for SQL queries
    @hybrid_property
    def domain(self) -> str:
        return self.pattern

    @domain.setter  # type: ignore[no-redef]
    def domain(self, val: str) -> None:
        self.pattern = val

    @hybrid_property
    def approved_patterns(self) -> str:
        return self.pattern

    @approved_patterns.setter  # type: ignore[no-redef]
    def approved_patterns(self, val: str) -> None:
        self.pattern = val

    def matches(self, hostname: str) -> bool:
        """Checks if a given hostname matches this scope pattern."""
        h = hostname.lower().strip().rstrip(".")
        p = self.pattern.lower().strip().rstrip(".")
        if p.startswith("*."):
            suffix = p[1:]  # .example.com
            return h.endswith(suffix)
        return h == p or h.endswith("." + p)

    def __repr__(self) -> str:
        return f"<AssessmentScope {self.pattern} ({self.owner})>"
