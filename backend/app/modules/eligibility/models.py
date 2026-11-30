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
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON

from app.database.base import Base, TimestampMixin


class EligibilityRule(Base, TimestampMixin):
    __tablename__ = "eligibility_rules"

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    drive_id: Mapped[int] = mapped_column(
        ForeignKey("placement_drives.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        index=True,
    )
    institution_id: Mapped[int] = mapped_column(
        ForeignKey("institutions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    active_version_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    # Relationships
    drive: Mapped["PlacementDrive"] = relationship("PlacementDrive")
    versions: Mapped[List["EligibilityRuleVersion"]] = relationship(
        "EligibilityRuleVersion",
        back_populates="rule",
        cascade="all, delete-orphan",
        order_by="EligibilityRuleVersion.version_number.desc()",
    )


class EligibilityRuleVersion(Base, TimestampMixin):
    __tablename__ = "eligibility_rule_versions"

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    rule_id: Mapped[int] = mapped_column(
        ForeignKey("eligibility_rules.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    rule_ast: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False)
    created_by_user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )

    # Relationships
    rule: Mapped["EligibilityRule"] = relationship("EligibilityRule", back_populates="versions")
    evaluations: Mapped[List["EligibilityEvaluation"]] = relationship(
        "EligibilityEvaluation",
        back_populates="rule_version",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        UniqueConstraint("rule_id", "version_number", name="uq_rule_version_number"),
    )


class EligibilityEvaluation(Base):
    __tablename__ = "eligibility_evaluations"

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
    rule_version_id: Mapped[int] = mapped_column(
        ForeignKey("eligibility_rule_versions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    student_id: Mapped[int] = mapped_column(
        ForeignKey("student_profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    is_eligible: Mapped[bool] = mapped_column(Boolean, nullable=False)
    evaluated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    # Relationships
    rule_version: Mapped["EligibilityRuleVersion"] = relationship("EligibilityRuleVersion", back_populates="evaluations")
    student: Mapped["StudentProfile"] = relationship("StudentProfile")
    criteria_results: Mapped[List["EligibilityEvaluationCriteriaResult"]] = relationship(
        "EligibilityEvaluationCriteriaResult",
        back_populates="evaluation",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        UniqueConstraint("drive_id", "rule_version_id", "student_id", name="uq_eval_drive_rule_student"),
    )


class EligibilityEvaluationCriteriaResult(Base):
    __tablename__ = "eligibility_evaluation_criteria_results"

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    evaluation_id: Mapped[int] = mapped_column(
        ForeignKey("eligibility_evaluations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    field_name: Mapped[str] = mapped_column(String(100), nullable=False)
    operator: Mapped[str] = mapped_column(String(50), nullable=False)
    expected_value: Mapped[Any] = mapped_column(JSON, nullable=False)
    actual_value: Mapped[Any] = mapped_column(JSON, nullable=True)
    is_satisfied: Mapped[bool] = mapped_column(Boolean, nullable=False)

    # Relationships
    evaluation: Mapped["EligibilityEvaluation"] = relationship(
        "EligibilityEvaluation", back_populates="criteria_results"
    )


class EligibilityOverride(Base, TimestampMixin):
    __tablename__ = "eligibility_overrides"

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
    is_override_eligible: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    reason: Mapped[str] = mapped_column(String(500), nullable=False)
    granted_by_user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    granted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    # Relationships
    student: Mapped["StudentProfile"] = relationship("StudentProfile")
    granted_by: Mapped["User"] = relationship("User")

    __table_args__ = (
        UniqueConstraint("drive_id", "student_id", name="uq_drive_student_override"),
    )