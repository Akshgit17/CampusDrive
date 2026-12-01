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
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin


class InterviewVenue(Base, TimestampMixin):
    __tablename__ = "interview_venues"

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
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    building: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    capacity: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Relationships
    institution: Mapped["Institution"] = relationship("Institution")
    sessions: Mapped[List["InterviewSession"]] = relationship("InterviewSession", back_populates="venue")


class InterviewSession(Base, TimestampMixin):
    __tablename__ = "interview_sessions"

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
    drive_id: Mapped[int] = mapped_column(
        ForeignKey("placement_drives.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    round_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("recruitment_rounds.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    venue_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("interview_venues.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    session_title: Mapped[str] = mapped_column(String(255), nullable=False)
    session_type: Mapped[str] = mapped_column(
        String(50), nullable=False, default="TECHNICAL_INTERVIEW"
    )  # PRE_PLACEMENT_TALK, ASSESSMENT, GROUP_DISCUSSION, TECHNICAL_INTERVIEW, HR_INTERVIEW, FINAL_INTERVIEW, OTHER
    session_date: Mapped[date] = mapped_column(Date, nullable=False)
    session_window: Mapped[str] = mapped_column(
        String(50), nullable=False, default="MORNING"
    )  # MORNING, AFTERNOON, EVENING, FULL_DAY, CUSTOM
    window_start: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    window_end: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    interview_mode: Mapped[str] = mapped_column(
        String(50), nullable=False, default="IN_PERSON"
    )  # IN_PERSON, VIRTUAL, HYBRID
    meeting_link: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    status: Mapped[str] = mapped_column(
        String(50), nullable=False, default="SCHEDULED"
    )  # SCHEDULED, IN_PROGRESS, COMPLETED, CANCELLED
    instructions: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Relationships
    institution: Mapped["Institution"] = relationship("Institution")
    drive: Mapped["PlacementDrive"] = relationship("PlacementDrive")
    round: Mapped[Optional["RecruitmentRound"]] = relationship("RecruitmentRound")
    venue: Mapped[Optional["InterviewVenue"]] = relationship("InterviewVenue", back_populates="sessions")
    panelists: Mapped[List["InterviewPanelist"]] = relationship(
        "InterviewPanelist",
        back_populates="session",
        cascade="all, delete-orphan",
    )
    candidates: Mapped[List["InterviewCandidate"]] = relationship(
        "InterviewCandidate",
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="InterviewCandidate.queue_order",
    )

    __table_args__ = (
        Index("ix_interview_sessions_date_window", "session_date", "session_window"),
    )


class InterviewPanelist(Base, TimestampMixin):
    __tablename__ = "interview_panelists"

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    session_id: Mapped[int] = mapped_column(
        ForeignKey("interview_sessions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    panelist_name: Mapped[str] = mapped_column(String(255), nullable=False)
    panelist_email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    role_description: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    # Relationships
    session: Mapped["InterviewSession"] = relationship("InterviewSession", back_populates="panelists")
    user: Mapped[Optional["User"]] = relationship("User")


class InterviewCandidate(Base, TimestampMixin):
    __tablename__ = "interview_candidates"

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    session_id: Mapped[int] = mapped_column(
        ForeignKey("interview_sessions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    application_id: Mapped[int] = mapped_column(
        ForeignKey("applications.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    queue_order: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    attendance_status: Mapped[str] = mapped_column(
        String(50), nullable=False, default="SCHEDULED"
    )  # SCHEDULED, CHECKED_IN, IN_INTERVIEW, COMPLETED, ABSENT
    checked_in_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    interview_started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    interview_completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    attendance_marked_by_user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Relationships
    session: Mapped["InterviewSession"] = relationship("InterviewSession", back_populates="candidates")
    application: Mapped["Application"] = relationship("Application")
    marked_by: Mapped[Optional["User"]] = relationship("User")

    __table_args__ = (
        UniqueConstraint("session_id", "application_id", name="uq_session_application"),
        Index("ix_interview_candidates_attendance", "session_id", "attendance_status"),
    )