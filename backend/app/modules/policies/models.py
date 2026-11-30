from datetime import datetime
from typing import List, Optional
from sqlalchemy import (
    BigInteger,
    Boolean,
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


class PlacementPolicy(Base, TimestampMixin):
    __tablename__ = "placement_policies"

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
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    policy_document_path: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    policy_document_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)
    one_offer_rule: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    max_offers_allowed: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    max_active_applications: Mapped[int] = mapped_column(Integer, nullable=False, default=5)
    allow_dream_upgrade: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    dream_upgrade_multiplier: Mapped[Optional[float]] = mapped_column(Numeric(4, 2), nullable=True, default=1.50)
    enforce_debarment: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    # Relationships
    institution: Mapped["Institution"] = relationship("Institution")
    tier_bands: Mapped[List["PolicyTierBand"]] = relationship(
        "PolicyTierBand",
        back_populates="policy",
        cascade="all, delete-orphan",
        order_by="PolicyTierBand.order_rank",
    )
    overrides: Mapped[List["PolicyOverride"]] = relationship(
        "PolicyOverride",
        back_populates="policy",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        Index("ix_placement_policies_inst_active", "institution_id", "is_active"),
    )


class PolicyTierBand(Base):
    __tablename__ = "policy_tier_bands"

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    policy_id: Mapped[int] = mapped_column(
        ForeignKey("placement_policies.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    tier_name: Mapped[str] = mapped_column(String(100), nullable=False)
    min_ctc: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    max_ctc: Mapped[Optional[float]] = mapped_column(Numeric(12, 2), nullable=True)
    order_rank: Mapped[int] = mapped_column(Integer, nullable=False)
    max_offers_in_tier: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    policy: Mapped["PlacementPolicy"] = relationship("PlacementPolicy", back_populates="tier_bands")

    __table_args__ = (
        UniqueConstraint("policy_id", "order_rank", name="uq_policy_tier_order"),
    )


class StudentPlacementStatus(Base, TimestampMixin):
    __tablename__ = "student_placement_statuses"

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
    current_status: Mapped[str] = mapped_column(
        String(50), nullable=False, default="UNPLACED"
    )  # UNPLACED, PLACED, OPTED_OUT, DEBARRED
    accepted_offer_id: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    current_highest_ctc: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False, default=0.00)
    current_tier_rank: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    active_applications_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_offers_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    debarred_until: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    debarment_reason: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    # Relationships
    student: Mapped["StudentProfile"] = relationship("StudentProfile")
    institution: Mapped["Institution"] = relationship("Institution")

    __table_args__ = (
        Index("ix_student_placement_inst_status", "institution_id", "current_status"),
    )


class PolicyOverride(Base):
    __tablename__ = "policy_overrides"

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
    student_id: Mapped[int] = mapped_column(
        ForeignKey("student_profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    policy_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("placement_policies.id", ondelete="CASCADE"),
        nullable=True,
    )
    authorized_by_user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    override_type: Mapped[str] = mapped_column(
        String(50), nullable=False
    )  # DREAM_UPGRADE_EXCEPTION, MAX_APPS_EXCEPTION, DEBARMENT_PARDON, GENERAL_POLICY_EXCEPTION
    justification: Mapped[str] = mapped_column(Text, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    # Relationships
    student: Mapped["StudentProfile"] = relationship("StudentProfile")
    policy: Mapped[Optional["PlacementPolicy"]] = relationship("PlacementPolicy", back_populates="overrides")
    authorized_by: Mapped["User"] = relationship("User")