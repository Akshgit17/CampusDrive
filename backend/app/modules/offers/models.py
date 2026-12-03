from datetime import date, datetime
from typing import TYPE_CHECKING, List, Optional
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

if TYPE_CHECKING:
    from app.modules.auth.models import User
    from app.modules.drives.models import JobPosition, PlacementDrive
    from app.modules.institutions.models import Institution
    from app.modules.students.models import StudentProfile


class Offer(Base, TimestampMixin):
    __tablename__ = "offers"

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
    job_position_id: Mapped[int] = mapped_column(
        ForeignKey("job_positions.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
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
    total_ctc: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    offer_status: Mapped[str] = mapped_column(
        String(50), nullable=False, default="ISSUED"
    )  # DRAFT, ISSUED, ACCEPTED, DECLINED, EXPIRED, REVOKED
    issued_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    decision_deadline: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )
    student_decision_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    student_decision_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    expected_joining_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    revocation_reason: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    created_by_user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    # Relationships
    drive: Mapped["PlacementDrive"] = relationship("PlacementDrive")
    job_position: Mapped["JobPosition"] = relationship("JobPosition")
    student: Mapped["StudentProfile"] = relationship("StudentProfile")
    institution: Mapped["Institution"] = relationship("Institution")
    created_by: Mapped[Optional["User"]] = relationship("User", foreign_keys=[created_by_user_id])
    package_components: Mapped[List["OfferPackageComponent"]] = relationship(
        "OfferPackageComponent",
        back_populates="offer",
        cascade="all, delete-orphan",
        order_by="OfferPackageComponent.id",
    )
    documents: Mapped[List["OfferDocument"]] = relationship(
        "OfferDocument",
        back_populates="offer",
        cascade="all, delete-orphan",
        order_by="OfferDocument.id",
    )
    joining_record: Mapped[Optional["JoiningRecord"]] = relationship(
        "JoiningRecord",
        back_populates="offer",
        uselist=False,
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        UniqueConstraint("drive_id", "student_id", name="uq_drive_student_offer"),
        Index("ix_offers_inst_status", "institution_id", "offer_status"),
    )


class OfferPackageComponent(Base, TimestampMixin):
    __tablename__ = "offer_package_components"

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    offer_id: Mapped[int] = mapped_column(
        ForeignKey("offers.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    component_name: Mapped[str] = mapped_column(String(100), nullable=False)
    amount: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    is_fixed: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Relationships
    offer: Mapped["Offer"] = relationship("Offer", back_populates="package_components")


class OfferDocument(Base, TimestampMixin):
    __tablename__ = "offer_documents"

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    offer_id: Mapped[int] = mapped_column(
        ForeignKey("offers.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    document_type: Mapped[str] = mapped_column(
        String(50), nullable=False
    )  # OFFICIAL_OFFER_LETTER, SIGNED_ACCEPTANCE
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    mime_type: Mapped[str] = mapped_column(String(100), nullable=False)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    verified_by_user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    # Relationships
    offer: Mapped["Offer"] = relationship("Offer", back_populates="documents")
    verified_by: Mapped[Optional["User"]] = relationship("User", foreign_keys=[verified_by_user_id])


class JoiningRecord(Base, TimestampMixin):
    __tablename__ = "joining_records"

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    offer_id: Mapped[int] = mapped_column(
        ForeignKey("offers.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        index=True,
    )
    status: Mapped[str] = mapped_column(
        String(50), nullable=False, default="AWAITING_ONBOARDING"
    )  # AWAITING_ONBOARDING, JOINED, DECLINED_POST_ACCEPTANCE, OFFER_REVOKED_BY_COMPANY
    actual_joining_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    confirmation_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    updated_by_user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    # Relationships
    offer: Mapped["Offer"] = relationship("Offer", back_populates="joining_record")
    updated_by: Mapped[Optional["User"]] = relationship("User", foreign_keys=[updated_by_user_id])