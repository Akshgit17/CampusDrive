from datetime import date, datetime
from typing import Any, Dict, List, Optional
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
from sqlalchemy.dialects.sqlite import JSON as SQLiteJSON
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON

from app.database.base import Base, TimestampMixin


class StudentProfile(Base, TimestampMixin):
    __tablename__ = "student_profiles"

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        index=True,
    )
    institution_id: Mapped[int] = mapped_column(
        ForeignKey("institutions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    department_id: Mapped[int] = mapped_column(
        ForeignKey("departments.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    batch_id: Mapped[int] = mapped_column(
        ForeignKey("academic_batches.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    roll_number: Mapped[str] = mapped_column(String(100), nullable=False)
    gender: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    date_of_birth: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    category: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    skills: Mapped[Optional[List[str]]] = mapped_column(JSON, default=list, nullable=True)
    linkedin_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    github_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    portfolio_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    is_opted_out: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    opt_out_reason: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    tenth_percentage: Mapped[Optional[float]] = mapped_column(Numeric(5, 2), nullable=True)
    tenth_board: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    tenth_school_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    tenth_roll_number: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    tenth_passing_year: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    twelfth_percentage: Mapped[Optional[float]] = mapped_column(Numeric(5, 2), nullable=True)
    twelfth_board: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    twelfth_school_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    twelfth_stream: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    twelfth_roll_number: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    twelfth_passing_year: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    degree_name: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    current_semester: Mapped[Optional[int]] = mapped_column(Integer, default=6, nullable=True)
    cgpa: Mapped[Optional[float]] = mapped_column(Numeric(4, 2), nullable=True)
    college_percentage: Mapped[Optional[float]] = mapped_column(Numeric(5, 2), nullable=True)
    active_backlogs: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    dead_backlogs: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    verification_status: Mapped[str] = mapped_column(String(50), default="DRAFT", nullable=False)
    verification_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    placement_status: Mapped[str] = mapped_column(String(50), default="UNPLACED", nullable=False)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    verified_by_user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    # Relationships
    user: Mapped["User"] = relationship("User", foreign_keys=[user_id])
    department: Mapped["Department"] = relationship("Department")
    batch: Mapped["AcademicBatch"] = relationship("AcademicBatch")
    academic_record: Mapped[Optional["AcademicRecord"]] = relationship(
        "AcademicRecord",
        back_populates="student",
        uselist=False,
        cascade="all, delete-orphan",
    )
    documents: Mapped[List["StudentDocument"]] = relationship(
        "StudentDocument",
        back_populates="student",
        cascade="all, delete-orphan",
    )
    change_requests: Mapped[List["ProfileChangeRequest"]] = relationship(
        "ProfileChangeRequest",
        back_populates="student",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        UniqueConstraint("institution_id", "roll_number", name="uq_student_institution_roll"),
        Index("ix_student_profiles_institution_dept", "institution_id", "department_id"),
    )


class AcademicRecord(Base, TimestampMixin):
    __tablename__ = "academic_records"

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    student_id: Mapped[int] = mapped_column(
        ForeignKey("student_profiles.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        index=True,
    )
    institution_id: Mapped[int] = mapped_column(
        ForeignKey("institutions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    current_cgpa: Mapped[float] = mapped_column(Numeric(4, 2), nullable=False)
    tenth_percentage: Mapped[float] = mapped_column(Numeric(5, 2), nullable=False)
    twelfth_percentage: Mapped[Optional[float]] = mapped_column(Numeric(5, 2), nullable=True)
    diploma_percentage: Mapped[Optional[float]] = mapped_column(Numeric(5, 2), nullable=True)
    active_backlogs: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    historical_backlogs: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_locked_for_editing: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Relationships
    student: Mapped["StudentProfile"] = relationship("StudentProfile", back_populates="academic_record")
    semester_results: Mapped[List["SemesterResult"]] = relationship(
        "SemesterResult",
        back_populates="academic_record",
        cascade="all, delete-orphan",
    )


class SemesterResult(Base, TimestampMixin):
    __tablename__ = "semester_results"

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    academic_record_id: Mapped[int] = mapped_column(
        ForeignKey("academic_records.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    semester_number: Mapped[int] = mapped_column(Integer, nullable=False)
    sgpa: Mapped[float] = mapped_column(Numeric(4, 2), nullable=False)
    cgpa_until_semester: Mapped[Optional[float]] = mapped_column(Numeric(4, 2), nullable=True)
    credits_registered: Mapped[int] = mapped_column(Integer, default=20, nullable=False)
    credits_earned: Mapped[int] = mapped_column(Integer, default=20, nullable=False)
    backlogs_in_semester: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    cleared_backlogs: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    marksheet_document_id: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)

    # Relationships
    academic_record: Mapped["AcademicRecord"] = relationship("AcademicRecord", back_populates="semester_results")

    __table_args__ = (
        UniqueConstraint("academic_record_id", "semester_number", name="uq_semester_record_number"),
    )


class StudentDocument(Base, TimestampMixin):
    __tablename__ = "student_documents"

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    student_id: Mapped[int] = mapped_column(
        ForeignKey("student_profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    institution_id: Mapped[int] = mapped_column(
        ForeignKey("institutions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    document_type: Mapped[str] = mapped_column(String(50), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        nullable=False,
    )
    mime_type: Mapped[str] = mapped_column(String(100), nullable=False)
    is_default_resume: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    verified_by_user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    # Relationships
    student: Mapped["StudentProfile"] = relationship("StudentProfile", back_populates="documents")


class ProfileChangeRequest(Base, TimestampMixin):
    __tablename__ = "profile_change_requests"

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    student_id: Mapped[int] = mapped_column(
        ForeignKey("student_profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    institution_id: Mapped[int] = mapped_column(
        ForeignKey("institutions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    field_name: Mapped[str] = mapped_column(String(100), nullable=False)
    old_value: Mapped[str] = mapped_column(String(255), nullable=False)
    new_value: Mapped[str] = mapped_column(String(255), nullable=False)
    reason: Mapped[str] = mapped_column(String(500), nullable=False)
    status: Mapped[str] = mapped_column(String(50), default="PENDING", nullable=False)
    reviewed_by_user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    # Relationships
    student: Mapped["StudentProfile"] = relationship("StudentProfile", back_populates="change_requests")