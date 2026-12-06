"""
Database model for the local CVE / vulnerability intelligence cache (Phase P2).
Populated strictly via offline / scheduled sync CLI (`python -m app.cli sync-cves`).
The assessment engine reads ONLY from this local cache table during assessment runs.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional
import uuid

from sqlalchemy import Boolean, DateTime, Float, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.db.base import Base, CoerceUUID, TimestampMixin


class CVECache(Base, TimestampMixin):
    __tablename__ = "cve_cache"

    id: Mapped[uuid.UUID] = mapped_column(
        CoerceUUID, primary_key=True, default=uuid.uuid4
    )
    cve_id: Mapped[str] = mapped_column(
        String(32), unique=True, index=True, nullable=False
    )
    vendor: Mapped[str] = mapped_column(
        String(64), index=True, nullable=False
    )
    product: Mapped[str] = mapped_column(
        String(64), index=True, nullable=False
    )
    cpe_prefix: Mapped[str] = mapped_column(
        String(255), index=True, nullable=False
    )
    version_start_including: Mapped[Optional[str]] = mapped_column(
        String(64), nullable=True
    )
    version_start_excluding: Mapped[Optional[str]] = mapped_column(
        String(64), nullable=True
    )
    version_end_including: Mapped[Optional[str]] = mapped_column(
        String(64), nullable=True
    )
    version_end_excluding: Mapped[Optional[str]] = mapped_column(
        String(64), nullable=True
    )
    description: Mapped[str] = mapped_column(
        Text, nullable=False
    )
    cvss_score: Mapped[Optional[float]] = mapped_column(
        Float, nullable=True
    )
    severity: Mapped[str] = mapped_column(
        String(16), default="MEDIUM", nullable=False
    )
    is_cisa_kev: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )
    epss_score: Mapped[Optional[float]] = mapped_column(
        Float, nullable=True
    )
    last_modified_date: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    data_snapshot_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    __table_args__ = (
        Index("ix_cve_cache_vendor_product", "vendor", "product"),
    )

    def __repr__(self) -> str:
        return f"<CVECache {self.cve_id} ({self.vendor}:{self.product})>"
