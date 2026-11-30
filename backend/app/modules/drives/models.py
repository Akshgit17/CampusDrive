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
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON

from app.database.base import Base, TimestampMixin


class PlacementDrive(Base, TimestampMixin):
    __tablename__ = "placement_drives"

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
    company_id: Mapped[int] = mapped_column(
        ForeignKey("companies.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    subtitle: Mapped[str] = mapped_column(String(255), nullable=False, default="CAMPUS DRIVE")
    drive_code: Mapped[str] = mapped_column(String(50), nullable=False)
    drive_mode: Mapped[str] = mapped_column(String(50), nullable=False, default="ON_CAMPUS")
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="DRAFT")
    employment_type: Mapped[str] = mapped_column(String(50), nullable=False, default="FULL_TIME")
    job_locations: Mapped[List[str]] = mapped_column(JSON, nullable=False, default=list)
    total_vacancies: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    application_deadline: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    registration_deadline: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    withdrawal_deadline: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    drive_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    company_overview: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    selection_process: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    bond_required: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    bond_status_text: Mapped[str] = mapped_column(String(100), nullable=False, default="NO")
    bond_duration_months: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    bond_duration_text: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    bond_amount: Mapped[Optional[float]] = mapped_column(Numeric(12, 2), nullable=True)
    bond_amount_text: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    bond_details: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    other_terms: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    min_tenth_percentage: Mapped[Optional[float]] = mapped_column(Numeric(5, 2), nullable=True)
    min_twelfth_percentage: Mapped[Optional[float]] = mapped_column(Numeric(5, 2), nullable=True)
    min_cgpa: Mapped[Optional[float]] = mapped_column(Numeric(4, 2), nullable=True)
    max_active_backlogs: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    details_updated_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by_user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )

    # Relationships
    institution: Mapped["Institution"] = relationship("Institution")
    company: Mapped["Company"] = relationship("Company")
    job_positions: Mapped[List["JobPosition"]] = relationship(
        "JobPosition",
        back_populates="drive",
        cascade="all, delete-orphan",
    )
    documents: Mapped[List["DriveDocument"]] = relationship(
        "DriveDocument",
        back_populates="drive",
        cascade="all, delete-orphan",
    )
    eligible_batches: Mapped[List["DriveEligibleBatch"]] = relationship(
        "DriveEligibleBatch",
        back_populates="drive",
        cascade="all, delete-orphan",
    )
    recruiters: Mapped[List["DriveRecruiter"]] = relationship(
        "DriveRecruiter",
        back_populates="drive",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        UniqueConstraint("institution_id", "drive_code", name="uq_placement_drive_code"),
        Index("ix_placement_drives_inst_status", "institution_id", "status"),
    )


class JobPosition(Base, TimestampMixin):
    __tablename__ = "job_positions"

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
    role_title: Mapped[str] = mapped_column(String(255), nullable=False)
    job_type: Mapped[str] = mapped_column(String(50), nullable=False, default="FULL_TIME")
    employment_type_label: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    location: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    base_salary: Mapped[Optional[float]] = mapped_column(Numeric(12, 2), nullable=True)
    variable_salary: Mapped[Optional[float]] = mapped_column(Numeric(12, 2), nullable=True)
    stocks_value: Mapped[Optional[float]] = mapped_column(Numeric(12, 2), nullable=True)
    total_ctc: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    ctc_min: Mapped[Optional[float]] = mapped_column(Numeric(12, 2), nullable=True)
    ctc_max: Mapped[Optional[float]] = mapped_column(Numeric(12, 2), nullable=True)
    ctc_display: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    stipend_per_month: Mapped[Optional[float]] = mapped_column(Numeric(10, 2), nullable=True)
    joining_date_text: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    openings: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    required_skills: Mapped[Optional[List[str]]] = mapped_column(JSON, nullable=True)
    salary_annexure: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    tier_classification: Mapped[Optional[str]] = mapped_column(String(50), nullable=True, default="REGULAR")
    bond_details: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    # Relationships
    drive: Mapped["PlacementDrive"] = relationship("PlacementDrive", back_populates="job_positions")


class DriveEligibleBatch(Base):
    __tablename__ = "drive_eligible_batches"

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
    batch_id: Mapped[int] = mapped_column(
        ForeignKey("academic_batches.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # Relationships
    drive: Mapped["PlacementDrive"] = relationship("PlacementDrive", back_populates="eligible_batches")
    batch: Mapped["AcademicBatch"] = relationship("AcademicBatch")

    __table_args__ = (
        UniqueConstraint("drive_id", "batch_id", name="uq_drive_eligible_batch"),
    )


class DriveRecruiter(Base, TimestampMixin):
    __tablename__ = "drive_recruiters"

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
    recruiter_user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    can_score_rounds: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    can_issue_offers: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Relationships
    drive: Mapped["PlacementDrive"] = relationship("PlacementDrive", back_populates="recruiters")
    recruiter: Mapped["User"] = relationship("User")

    __table_args__ = (
        UniqueConstraint("drive_id", "recruiter_user_id", name="uq_drive_recruiter"),
    )


class DriveDocument(Base, TimestampMixin):
    __tablename__ = "drive_documents"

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
    document_kind: Mapped[str] = mapped_column(
        String(50), nullable=False
    )  # JD_BROCHURE, BOND, OTHER
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    uploaded_by_user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )

    # Relationships
    drive: Mapped["PlacementDrive"] = relationship("PlacementDrive", back_populates="documents")
    uploaded_by: Mapped["User"] = relationship("User")

    __table_args__ = (
        Index("ix_drive_documents_drive_kind", "drive_id", "document_kind"),
    )
