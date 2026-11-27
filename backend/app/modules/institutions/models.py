from datetime import datetime
from typing import List, Optional
from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Index, Integer, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin


class Institution(Base, TimestampMixin):
    __tablename__ = "institutions"

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    code: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    subdomain: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    custom_domain: Mapped[Optional[str]] = mapped_column(String(255), unique=True, nullable=True)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="ONBOARDING")
    subscription_tier: Mapped[str] = mapped_column(String(50), nullable=False, default="STARTER")
    seat_limit: Mapped[int] = mapped_column(Integer, nullable=False, default=1000)
    logo_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    primary_color: Mapped[Optional[str]] = mapped_column(String(20), nullable=True, default="#2E5BFF")

    # Relationships
    settings: Mapped[Optional["InstitutionSettings"]] = relationship(
        "InstitutionSettings",
        back_populates="institution",
        uselist=False,
        cascade="all, delete-orphan",
    )
    departments: Mapped[List["Department"]] = relationship(
        "Department",
        back_populates="institution",
        cascade="all, delete-orphan",
    )
    degree_programs: Mapped[List["DegreeProgram"]] = relationship(
        "DegreeProgram",
        back_populates="institution",
        cascade="all, delete-orphan",
    )
    academic_batches: Mapped[List["AcademicBatch"]] = relationship(
        "AcademicBatch",
        back_populates="institution",
        cascade="all, delete-orphan",
    )


class InstitutionSettings(Base, TimestampMixin):
    __tablename__ = "institution_settings"

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    institution_id: Mapped[int] = mapped_column(
        ForeignKey("institutions.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        index=True,
    )
    academic_year_current: Mapped[str] = mapped_column(String(20), nullable=False, default="2025-26")
    allow_student_reschedule_requests: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    allow_student_opt_out: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    require_faculty_approval_for_profile_edit: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    max_active_applications_per_student: Mapped[Optional[int]] = mapped_column(Integer, default=5, nullable=True)
    default_policy_id: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)

    # Relationships
    institution: Mapped["Institution"] = relationship("Institution", back_populates="settings")


class Department(Base, TimestampMixin):
    __tablename__ = "departments"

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
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    course_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    code: Mapped[str] = mapped_column(String(20), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Relationships
    institution: Mapped["Institution"] = relationship("Institution", back_populates="departments")
    degree_programs: Mapped[List["DegreeProgram"]] = relationship(
        "DegreeProgram",
        back_populates="department",
        cascade="all, delete-orphan",
    )
    faculty_mappings: Mapped[List["FacultyDepartmentMapping"]] = relationship(
        "FacultyDepartmentMapping",
        back_populates="department",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        UniqueConstraint("institution_id", "code", name="uq_department_institution_code"),
    )


class DegreeProgram(Base, TimestampMixin):
    __tablename__ = "degree_programs"

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    department_id: Mapped[int] = mapped_column(
        ForeignKey("departments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    institution_id: Mapped[int] = mapped_column(
        ForeignKey("institutions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    graduation_level: Mapped[str] = mapped_column(String(50), nullable=False, default="UNDERGRADUATE")
    duration_years: Mapped[int] = mapped_column(Integer, nullable=False, default=4)

    # Relationships
    department: Mapped["Department"] = relationship("Department", back_populates="degree_programs")
    institution: Mapped["Institution"] = relationship("Institution", back_populates="degree_programs")
    batches: Mapped[List["AcademicBatch"]] = relationship(
        "AcademicBatch",
        back_populates="degree_program",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        UniqueConstraint("department_id", "name", name="uq_degree_program_department_name"),
    )


class AcademicBatch(Base, TimestampMixin):
    __tablename__ = "academic_batches"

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
    degree_program_id: Mapped[int] = mapped_column(
        ForeignKey("degree_programs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    graduation_year: Mapped[int] = mapped_column(Integer, nullable=False)
    batch_name: Mapped[str] = mapped_column(String(100), nullable=False)
    is_placement_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Relationships
    institution: Mapped["Institution"] = relationship("Institution", back_populates="academic_batches")
    degree_program: Mapped["DegreeProgram"] = relationship("DegreeProgram", back_populates="batches")

    __table_args__ = (
        UniqueConstraint("degree_program_id", "graduation_year", name="uq_batch_program_year"),
    )


class FacultyDepartmentMapping(Base, TimestampMixin):
    __tablename__ = "faculty_department_mappings"

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    department_id: Mapped[int] = mapped_column(
        ForeignKey("departments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    institution_id: Mapped[int] = mapped_column(
        ForeignKey("institutions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    can_verify_academics: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Relationships
    department: Mapped["Department"] = relationship("Department", back_populates="faculty_mappings")

    __table_args__ = (
        UniqueConstraint("user_id", "department_id", name="uq_faculty_department_user"),
    )