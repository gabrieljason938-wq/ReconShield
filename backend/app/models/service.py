import uuid
from typing import List, Optional, TYPE_CHECKING
from sqlalchemy import ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from backend.app.db.base import Base, CoerceUUID, TimestampMixin

if TYPE_CHECKING:
    from backend.app.models.asset import Asset
    from backend.app.models.finding import Finding


class Service(Base, TimestampMixin):
    __tablename__ = "services"

    id: Mapped[uuid.UUID] = mapped_column(
        CoerceUUID, primary_key=True, default=uuid.uuid4
    )
    asset_id: Mapped[uuid.UUID] = mapped_column(
        CoerceUUID,
        ForeignKey("assets.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    port: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    protocol: Mapped[str] = mapped_column(String(16), default="tcp", nullable=False)
    version: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    banner: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    asset: Mapped["Asset"] = relationship("Asset", back_populates="services")
    findings: Mapped[List["Finding"]] = relationship("Finding", back_populates="service")

    __table_args__ = (
        UniqueConstraint(
            "asset_id", "port", "protocol", name="uq_service_asset_port_protocol"
        ),
    )

    def __repr__(self) -> str:
        return f"<Service {self.name} on {self.port}/{self.protocol}>"
