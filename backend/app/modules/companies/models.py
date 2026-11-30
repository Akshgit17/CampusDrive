from datetime import datetime
from typing import Any, Dict, List, Optional
from sqlalchemy import (
    BigInteger,
    Boolean,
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
from sqlalchemy.types import JSON

from app.database.base import Base, TimestampMixin
from app.modules.auth.models import User
from app.modules.students.models import StudentProfile


class Company(Base, TimestampMixin):
    __tablename__ = "companies"

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    legal_name: Mapped[str] = mapped_column(String(255), nullable=False)
    trade_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    business_type: Mapped[str] = mapped_column(String(50), nullable=False, default="PRIVATE_LIMITED")
    registration_number: Mapped[Optional[str]] = mapped_column(String(100), nullable=True, index=True)
    pan: Mapped[Optional[str]] = mapped_column(String(20), nullable=True, index=True)
    gstin: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    website: Mapped[str] = mapped_column(String(255), nullable=False)
    industry: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    logo_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    global_status: Mapped[str] = mapped_column(String(50), nullable=False, default="PENDING_VERIFICATION")
    institution_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("institutions.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    hr_contact_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    hr_contact_email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    hr_contact_phone: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Relationships
    domains: Mapped[List["CompanyDomain"]] = relationship(
        "CompanyDomain",
        back_populates="company",
        cascade="all, delete-orphan",
    )
    memberships: Mapped[List["CompanyMembership"]] = relationship(
        "CompanyMembership",
        back_populates="company",
        cascade="all, delete-orphan",
    )
    relationships: Mapped[List["InstitutionCompanyRelationship"]] = relationship(
        "InstitutionCompanyRelationship",
        back_populates="company",
        cascade="all, delete-orphan",
    )
    verification_requests: Mapped[List["CompanyVerificationRequest"]] = relationship(
        "CompanyVerificationRequest",
        back_populates="company",
        cascade="all, delete-orphan",
    )


class CompanyDomain(Base, TimestampMixin):
    __tablename__ = "company_domains"

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    company_id: Mapped[int] = mapped_column(
        ForeignKey("companies.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    domain_name: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    is_primary: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Relationships
    company: Mapped["Company"] = relationship("Company", back_populates="domains")


class CompanyInvitation(Base, TimestampMixin):
    __tablename__ = "company_invitations"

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
    company_name: Mapped[str] = mapped_column(String(255), nullable=False)
    contact_email: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    contact_person: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    invitation_token_hash: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="PENDING")
    invited_by_user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    accepted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class CompanyVerificationRequest(Base, TimestampMixin):
    __tablename__ = "company_verification_requests"

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    company_id: Mapped[int] = mapped_column(
        ForeignKey("companies.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    submitted_by_user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="PENDING")
    review_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    reviewed_by_admin_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    # Relationships
    company: Mapped["Company"] = relationship("Company", back_populates="verification_requests")
    documents: Mapped[List["CompanyVerificationDocument"]] = relationship(
        "CompanyVerificationDocument",
        back_populates="verification_request",
        cascade="all, delete-orphan",
    )
    checks: Mapped[List["CompanyVerificationCheck"]] = relationship(
        "CompanyVerificationCheck",
        back_populates="verification_request",
        cascade="all, delete-orphan",
    )


class CompanyVerificationDocument(Base, TimestampMixin):
    __tablename__ = "company_verification_documents"

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    verification_request_id: Mapped[int] = mapped_column(
        ForeignKey("company_verification_requests.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    document_type: Mapped[str] = mapped_column(String(50), nullable=False)
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)

    # Relationships
    verification_request: Mapped["CompanyVerificationRequest"] = relationship(
        "CompanyVerificationRequest",
        back_populates="documents",
    )


class CompanyVerificationCheck(Base):
    __tablename__ = "company_verification_checks"

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    verification_request_id: Mapped[int] = mapped_column(
        ForeignKey("company_verification_requests.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    check_type: Mapped[str] = mapped_column(String(100), nullable=False)
    is_passed: Mapped[bool] = mapped_column(Boolean, nullable=False)
    details: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    checked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    # Relationships
    verification_request: Mapped["CompanyVerificationRequest"] = relationship(
        "CompanyVerificationRequest",
        back_populates="checks",
    )


class InstitutionCompanyRelationship(Base, TimestampMixin):
    __tablename__ = "institution_company_relationships"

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
        ForeignKey("companies.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    invitation_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("company_invitations.id", ondelete="SET NULL"),
        nullable=True,
    )
    partnership_status: Mapped[str] = mapped_column(String(50), nullable=False, default="APPROVED")
    approved_by_user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    partnership_tier: Mapped[str] = mapped_column(String(50), nullable=False, default="STANDARD")
    expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    # Relationships
    company: Mapped["Company"] = relationship("Company", back_populates="relationships")
    institution: Mapped["Institution"] = relationship("Institution")

    __table_args__ = (
        UniqueConstraint("institution_id", "company_id", name="uq_inst_company_relationship"),
    )


class CompanyMembership(Base, TimestampMixin):
    __tablename__ = "company_memberships"

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    company_id: Mapped[int] = mapped_column(
        ForeignKey("companies.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    company_role: Mapped[str] = mapped_column(String(50), nullable=False, default="RECRUITER_MEMBER")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Relationships
    company: Mapped["Company"] = relationship("Company", back_populates="memberships")
    user: Mapped["User"] = relationship("User")

    __table_args__ = (
        UniqueConstraint("company_id", "user_id", name="uq_company_membership_user"),
    )


class CandidateDataAccessLog(Base):
    __tablename__ = "candidate_data_access_logs"

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    recruiter_user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    student_profile_id: Mapped[int] = mapped_column(
        ForeignKey("student_profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    drive_id: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True, index=True)
    access_type: Mapped[str] = mapped_column(String(50), nullable=False)
    ip_address: Mapped[Optional[str]] = mapped_column(String(45), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    # Relationships
    recruiter: Mapped["User"] = relationship("User", foreign_keys=[recruiter_user_id])
    student: Mapped["StudentProfile"] = relationship("StudentProfile", foreign_keys=[student_profile_id])