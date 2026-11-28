from datetime import datetime
from typing import Any, Dict, Optional
from sqlalchemy import (
    BigInteger,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON

from app.database.base import Base, TimestampMixin


class ImportBatch(Base, TimestampMixin):
    __tablename__ = "import_batches"

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    institution_id: Mapped[int] = mapped_column(
        ForeignKey("institutions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    kind: Mapped[str] = mapped_column(
        String(50), nullable=False
    )  # STUDENTS, SHORTLIST, ROUND_RESULT, SELECTION_OFFERS
    drive_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("placement_drives.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    round_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("recruitment_rounds.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    original_name: Mapped[str] = mapped_column(String(255), nullable=False)
    storage_path: Mapped[str] = mapped_column(String(500), nullable=False)
    file_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    column_mapping: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    summary: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    status: Mapped[str] = mapped_column(
        String(50), nullable=False, default="PREVIEWED"
    )  # PREVIEWED, COMMITTED, DISCARDED
    uploaded_by_user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    committed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    # Relationships
    institution: Mapped["Institution"] = relationship("Institution")
    uploaded_by: Mapped["User"] = relationship("User")

    __table_args__ = (
        Index("ix_import_batches_inst_kind", "institution_id", "kind"),
    )
