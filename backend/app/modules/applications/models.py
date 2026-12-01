from datetime import datetime
from typing import List, Optional
from sqlalchemy import (
    BigInteger,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin


class Application(Base, TimestampMixin):
    __tablename__ = "applications"

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    drive_id: Mapped[int] = mapped_column(
        ForeignKey("placement_drives.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    student_id: Mapped[int] = mapped_column(
        ForeignKey("student_profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    job_position_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("job_positions.id", ondelete="SET NULL"),
        nullable=True,
    )
    resume_document_id: Mapped[int] = mapped_column(
        ForeignKey("student_documents.id", ondelete="RESTRICT"),
        nullable=False,
    )
    status: Mapped[str] = mapped_column(
        String(50), nullable=False, default="APPLIED"
    )  # APPLIED, SHORTLISTED, IN_ASSESSMENT, IN_INTERVIEW, SELECTED, OFFER_ISSUED, OFFER_ACCEPTED, OFFER_DECLINED, REJECTED, WITHDRAWN, ON_HOLD
    applied_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    details_acknowledged_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    bond_acknowledged_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    source: Mapped[str] = mapped_column(String(50), default="MANUAL", nullable=False)
    withdrawn_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    withdrawal_reason: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    # Relationships
    drive: Mapped["PlacementDrive"] = relationship("PlacementDrive")
    student: Mapped["StudentProfile"] = relationship("StudentProfile")
    job_position: Mapped[Optional["JobPosition"]] = relationship("JobPosition")
    resume: Mapped["StudentDocument"] = relationship("StudentDocument")
    stage_history: Mapped[List["ApplicationStageHistory"]] = relationship(
        "ApplicationStageHistory",
        back_populates="application",
        cascade="all, delete-orphan",
        order_by="ApplicationStageHistory.created_at.desc()",
    )

    __table_args__ = (
        UniqueConstraint("drive_id", "student_id", name="uq_drive_student_application"),
        Index("ix_applications_drive_status", "drive_id", "status"),
    )


class ApplicationStageHistory(Base):
    __tablename__ = "application_stage_histories"

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    application_id: Mapped[int] = mapped_column(
        ForeignKey("applications.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    from_stage: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    to_stage: Mapped[str] = mapped_column(String(50), nullable=False)
    source: Mapped[str] = mapped_column(String(50), default="MANUAL", nullable=False)  # MANUAL, SHEET_IMPORT, POLICY, SYSTEM
    import_batch_id: Mapped[Optional[int]] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        nullable=True,
    )
    changed_by_user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    # Relationships
    application: Mapped["Application"] = relationship("Application", back_populates="stage_history")
    changed_by: Mapped["User"] = relationship("User")