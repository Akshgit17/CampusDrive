from datetime import date, datetime
from typing import List, Optional
from sqlalchemy import (
    BigInteger,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin


class RecruitmentRound(Base, TimestampMixin):
    __tablename__ = "recruitment_rounds"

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
    round_number: Mapped[int] = mapped_column(Integer, nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    round_type: Mapped[str] = mapped_column(
        String(50), nullable=False
    )  # RESUME_SCREENING, ONLINE_TEST, TECHNICAL_INTERVIEW, HR_INTERVIEW, GROUP_DISCUSSION, FINAL_INTERVIEW
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    cutoff_score: Mapped[Optional[float]] = mapped_column(Numeric(6, 2), nullable=True)
    is_completed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Round scheduling & logistics
    scheduled_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    start_time: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    end_time: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    venue_mode: Mapped[str] = mapped_column(String(20), default="OFFLINE", nullable=False)  # OFFLINE, VIRTUAL, HYBRID
    venue_location: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    meeting_link: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    instructions: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="SCHEDULED", nullable=False)  # DRAFT, SCHEDULED, IN_PROGRESS, COMPLETED, CANCELLED

    # Relationships
    drive: Mapped["PlacementDrive"] = relationship("PlacementDrive")
    candidate_results: Mapped[List["CandidateRoundResult"]] = relationship(
        "CandidateRoundResult",
        back_populates="round",
        cascade="all, delete-orphan",
        order_by="CandidateRoundResult.id",
    )

    __table_args__ = (
        UniqueConstraint("drive_id", "round_number", name="uq_drive_round_number"),
    )


class CandidateRoundResult(Base, TimestampMixin):
    __tablename__ = "candidate_round_results"

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    round_id: Mapped[int] = mapped_column(
        ForeignKey("recruitment_rounds.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    application_id: Mapped[int] = mapped_column(
        ForeignKey("applications.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    score: Mapped[Optional[float]] = mapped_column(Numeric(6, 2), nullable=True)
    result_status: Mapped[str] = mapped_column(
        String(50), nullable=False, default="PENDING"
    )  # PENDING, PASSED, FAILED, ABSENT
    evaluator_feedback: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    reviewed_by_user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    # Attendance & Check-In
    attendance_status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="UNMARKED"
    )  # UNMARKED, PRESENT, ABSENT, EXCUSED
    checked_in_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    marked_by_user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    attendance_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Relationships
    round: Mapped["RecruitmentRound"] = relationship("RecruitmentRound", back_populates="candidate_results")
    application: Mapped["Application"] = relationship("Application")
    reviewed_by: Mapped[Optional["User"]] = relationship("User", foreign_keys=[reviewed_by_user_id])
    marked_by: Mapped[Optional["User"]] = relationship("User", foreign_keys=[marked_by_user_id])

    __table_args__ = (
        UniqueConstraint("round_id", "application_id", name="uq_round_application_result"),
    )