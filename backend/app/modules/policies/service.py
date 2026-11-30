import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import (
    BadRequestException,
    ForbiddenException,
    NotFoundException,
)
from app.core.storage import get_storage_provider
from app.modules.drives.models import PlacementDrive
from app.modules.policies.models import (
    PlacementPolicy,
    PolicyOverride,
    PolicyTierBand,
    StudentPlacementStatus,
)
from app.modules.policies.schemas import (
    PlacementPolicyCreate,
    PlacementPolicyUpdate,
    PolicyComplianceResult,
    PolicyImpactSimulationResponse,
    PolicyOverrideCreate,
    StudentPlacementStatusUpdate,
)
from app.modules.students.models import StudentProfile


class PolicyService:
    @staticmethod
    def resolve_tier_for_ctc(tier_bands: List[PolicyTierBand], ctc: float) -> Optional[PolicyTierBand]:
        if not tier_bands:
            return None
        sorted_bands = sorted(tier_bands, key=lambda b: b.order_rank)
        matching_band = None
        for b in sorted_bands:
            min_c = float(b.min_ctc)
            max_c = float(b.max_ctc) if b.max_ctc is not None else None
            if ctc >= min_c:
                if max_c is None or ctc < max_c:
                    matching_band = b
                    break
        if matching_band is None and sorted_bands:
            # If CTC exceeds all bounds, assign to highest order band
            matching_band = sorted_bands[-1]
        return matching_band

    @classmethod
    async def get_or_create_default_policy(
        cls,
        db: AsyncSession,
        institution_id: int,
    ) -> PlacementPolicy:
        stmt = (
            select(PlacementPolicy)
            .where(
                PlacementPolicy.institution_id == institution_id,
                PlacementPolicy.is_active == True,
            )
            .options(selectinload(PlacementPolicy.tier_bands))
        )
        res = await db.execute(stmt)
        policy = res.scalars().first()
        if policy:
            return policy

        # Seed standard institutional placement policy
        new_policy = PlacementPolicy(
            institution_id=institution_id,
            name="Standard Institutional Placement Policy",
            description="Default institutional placement policy governing tier upgrades and application caps",
            is_active=True,
            one_offer_rule=True,
            max_offers_allowed=1,
            max_active_applications=5,
            allow_dream_upgrade=True,
            dream_upgrade_multiplier=1.50,
            enforce_debarment=True,
        )
        db.add(new_policy)
        await db.flush()

        default_bands = [
            PolicyTierBand(
                policy_id=new_policy.id,
                tier_name="Tier 3 - Regular",
                min_ctc=0.00,
                max_ctc=600000.00,
                order_rank=1,
                max_offers_in_tier=1,
            ),
            PolicyTierBand(
                policy_id=new_policy.id,
                tier_name="Tier 2 - Dream",
                min_ctc=600000.00,
                max_ctc=1200000.00,
                order_rank=2,
                max_offers_in_tier=1,
            ),
            PolicyTierBand(
                policy_id=new_policy.id,
                tier_name="Tier 1 - Super Dream",
                min_ctc=1200000.00,
                max_ctc=None,
                order_rank=3,
                max_offers_in_tier=1,
            ),
        ]
        db.add_all(default_bands)
        await db.commit()

        # Re-fetch with loaded tier_bands
        return await cls.get_active_policy(db, institution_id)

    @classmethod
    async def get_active_policy(
        cls,
        db: AsyncSession,
        institution_id: int,
    ) -> PlacementPolicy:
        stmt = (
            select(PlacementPolicy)
            .where(
                PlacementPolicy.institution_id == institution_id,
                PlacementPolicy.is_active == True,
            )
            .options(selectinload(PlacementPolicy.tier_bands))
        )
        res = await db.execute(stmt)
        policy = res.scalars().first()
        if not policy:
            policy = await cls.get_or_create_default_policy(db, institution_id)
        return policy

    @classmethod
    async def create_or_update_policy(
        cls,
        db: AsyncSession,
        institution_id: int,
        data: PlacementPolicyCreate,
    ) -> PlacementPolicy:
        # Check if an active policy exists
        stmt = (
            select(PlacementPolicy)
            .where(
                PlacementPolicy.institution_id == institution_id,
                PlacementPolicy.is_active == True,
            )
            .options(selectinload(PlacementPolicy.tier_bands))
        )
        res = await db.execute(stmt)
        policy = res.scalars().first()

        if not policy:
            policy = PlacementPolicy(
                institution_id=institution_id,
                name=data.name,
                description=data.description,
                one_offer_rule=data.one_offer_rule,
                max_offers_allowed=data.max_offers_allowed,
                max_active_applications=data.max_active_applications,
                allow_dream_upgrade=data.allow_dream_upgrade,
                dream_upgrade_multiplier=data.dream_upgrade_multiplier,
                enforce_debarment=data.enforce_debarment,
                is_active=True,
            )
            db.add(policy)
            await db.flush()
        else:
            policy.name = data.name
            if data.description is not None:
                policy.description = data.description
            policy.one_offer_rule = data.one_offer_rule
            policy.max_offers_allowed = data.max_offers_allowed
            policy.max_active_applications = data.max_active_applications
            policy.allow_dream_upgrade = data.allow_dream_upgrade
            policy.dream_upgrade_multiplier = data.dream_upgrade_multiplier
            policy.enforce_debarment = data.enforce_debarment

        # If tier bands are provided, update them
        if data.tier_bands:
            # Delete existing tier bands
            await db.execute(delete(PolicyTierBand).where(PolicyTierBand.policy_id == policy.id))
            await db.flush()

            # Insert new bands
            for band_data in data.tier_bands:
                new_band = PolicyTierBand(
                    policy_id=policy.id,
                    tier_name=band_data.tier_name,
                    min_ctc=band_data.min_ctc,
                    max_ctc=band_data.max_ctc,
                    order_rank=band_data.order_rank,
                    max_offers_in_tier=band_data.max_offers_in_tier,
                )
                db.add(new_band)

        await db.commit()
        return await cls.get_active_policy(db, institution_id)

    @classmethod
    async def save_policy_document(
        cls,
        db: AsyncSession,
        institution_id: int,
        policy_id: int,
        file_bytes: bytes,
        filename: str,
    ) -> PlacementPolicy:
        stmt = (
            select(PlacementPolicy)
            .where(
                PlacementPolicy.id == policy_id,
                PlacementPolicy.institution_id == institution_id,
            )
            .options(selectinload(PlacementPolicy.tier_bands))
        )
        res = await db.execute(stmt)
        policy = res.scalars().first()
        if not policy:
            raise NotFoundException("Placement policy not found for this institution")

        # Validate file extension
        ext = os.path.splitext(filename)[1].lower()
        if ext not in [".pdf", ".docx", ".doc"]:
            raise BadRequestException("Only PDF, DOCX, or DOC documents are supported for placement policies")

        safe_filename = f"policy_{policy_id}_{int(datetime.now(timezone.utc).timestamp())}{ext}"
        storage = get_storage_provider()
        stored_rel_path = await storage.save_file(
            content=file_bytes,
            filename=safe_filename,
            subfolder=f"policies/{institution_id}",
        )

        policy.policy_document_path = stored_rel_path
        policy.policy_document_name = filename
        await db.commit()
        return await cls.get_active_policy(db, institution_id)

    @classmethod
    async def get_or_create_student_status(
        cls,
        db: AsyncSession,
        student_id: int,
        institution_id: int,
    ) -> StudentPlacementStatus:
        stmt = select(StudentPlacementStatus).where(
            StudentPlacementStatus.student_id == student_id,
            StudentPlacementStatus.institution_id == institution_id,
        )
        res = await db.execute(stmt)
        status = res.scalars().first()
        if not status:
            status = StudentPlacementStatus(
                student_id=student_id,
                institution_id=institution_id,
                current_status="UNPLACED",
                current_highest_ctc=0.00,
                current_tier_rank=0,
                active_applications_count=0,
                total_offers_count=0,
            )
            db.add(status)
            await db.commit()
            await db.refresh(status)
        return status

    @classmethod
    async def update_student_status(
        cls,
        db: AsyncSession,
        student_id: int,
        institution_id: int,
        data: StudentPlacementStatusUpdate,
    ) -> StudentPlacementStatus:
        status = await cls.get_or_create_student_status(db, student_id, institution_id)
        if data.current_status is not None:
            status.current_status = data.current_status
        if data.accepted_offer_id is not None:
            status.accepted_offer_id = data.accepted_offer_id
        if data.current_highest_ctc is not None:
            status.current_highest_ctc = data.current_highest_ctc
        if data.current_tier_rank is not None:
            status.current_tier_rank = data.current_tier_rank
        if data.active_applications_count is not None:
            status.active_applications_count = data.active_applications_count
        if data.total_offers_count is not None:
            status.total_offers_count = data.total_offers_count
        if data.debarred_until is not None:
            status.debarred_until = data.debarred_until
        if data.debarment_reason is not None:
            status.debarment_reason = data.debarment_reason

        await db.commit()
        await db.refresh(status)
        return status

    @classmethod
    async def check_policy_compliance(
        cls,
        db: AsyncSession,
        student_id: int,
        drive_id: int,
        institution_id: int,
    ) -> PolicyComplianceResult:
        # Load drive details
        drive_stmt = (
            select(PlacementDrive)
            .where(
                PlacementDrive.id == drive_id,
                PlacementDrive.institution_id == institution_id,
            )
            .options(selectinload(PlacementDrive.job_positions))
        )
        res_drive = await db.execute(drive_stmt)
        drive = res_drive.scalars().first()
        if not drive:
            raise NotFoundException("Placement drive not found for this institution")

        policy = await cls.get_active_policy(db, institution_id)
        status = await cls.get_or_create_student_status(db, student_id, institution_id)

        # Check active overrides
        override_stmt = select(PolicyOverride).where(
            PolicyOverride.student_id == student_id,
            PolicyOverride.institution_id == institution_id,
            PolicyOverride.is_active == True,
        )
        res_overrides = await db.execute(override_stmt)
        active_overrides = res_overrides.scalars().all()
        override_types = {o.override_type for o in active_overrides}

        failing_reasons: List[str] = []
        override_applied = False
        target_ctc = float(drive.job_positions[0].total_ctc) if drive.job_positions else 0.0
        target_tier = cls.resolve_tier_for_ctc(policy.tier_bands, target_ctc)

        # 1. Debarment Check
        now = datetime.now(timezone.utc)
        is_debarred = False
        if status.current_status == "DEBARRED":
            is_debarred = True
        elif status.debarred_until:
            d_until = status.debarred_until
            if d_until.tzinfo is None:
                d_until = d_until.replace(tzinfo=timezone.utc)
            if d_until > now:
                is_debarred = True

        if policy.enforce_debarment and is_debarred:
            if "DEBARMENT_PARDON" in override_types or "GENERAL_POLICY_EXCEPTION" in override_types:
                override_applied = True
            else:
                failing_reasons.append(
                    f"Candidate is debarred from campus placements until {status.debarred_until.strftime('%Y-%m-%d') if status.debarred_until else 'further notice'} ({status.debarment_reason or 'Institutional disciplinary action'})"
                )

        # 2. Opt-Out Check
        if status.current_status == "OPTED_OUT":
            if "GENERAL_POLICY_EXCEPTION" in override_types:
                override_applied = True
            else:
                failing_reasons.append("Candidate has formally opted out of institutional campus placements")

        # 3. Application Quota Check
        if policy.max_active_applications > 0 and status.active_applications_count >= policy.max_active_applications:
            if "MAX_APPS_EXCEPTION" in override_types or "GENERAL_POLICY_EXCEPTION" in override_types:
                override_applied = True
            else:
                failing_reasons.append(
                    f"Maximum concurrent active application cap reached ({status.active_applications_count}/{policy.max_active_applications})"
                )

        # 4. Placement Status & Dream Upgrade Check
        if status.current_status == "PLACED":
            if policy.one_offer_rule:
                if not policy.allow_dream_upgrade:
                    if "DREAM_UPGRADE_EXCEPTION" in override_types or "GENERAL_POLICY_EXCEPTION" in override_types:
                        override_applied = True
                    else:
                        failing_reasons.append(
                            "Strict 'One Student, One Job' policy is in effect. Placed candidates are not eligible for further drives."
                        )
                else:
                    # Dream upgrade evaluation
                    if "DREAM_UPGRADE_EXCEPTION" in override_types or "GENERAL_POLICY_EXCEPTION" in override_types:
                        override_applied = True
                    else:
                        curr_ctc = float(status.current_highest_ctc)
                        mult = float(policy.dream_upgrade_multiplier or 1.0)
                        min_req_ctc = curr_ctc * mult

                        # Check multiplier
                        if target_ctc < min_req_ctc:
                            failing_reasons.append(
                                f"Drive CTC (₹{target_ctc:,.2f}) does not meet the institutional {mult}x upgrade threshold (min ₹{min_req_ctc:,.2f})"
                            )

                        # Check tier rank
                        curr_rank = status.current_tier_rank
                        target_rank = target_tier.order_rank if target_tier else 0
                        if target_rank <= curr_rank:
                            failing_reasons.append(
                                f"Drive tier '{target_tier.tier_name if target_tier else 'Unknown'}' (Rank {target_rank}) is not higher than your current placement tier (Rank {curr_rank})"
                            )
            else:
                # Multiple offers allowed under policy: check offer cap
                if status.total_offers_count >= policy.max_offers_allowed:
                    if "GENERAL_POLICY_EXCEPTION" in override_types:
                        override_applied = True
                    else:
                        failing_reasons.append(
                            f"Maximum institutional offer limit reached ({status.total_offers_count}/{policy.max_offers_allowed} offers)"
                        )

        is_compliant = len(failing_reasons) == 0 or override_applied

        return PolicyComplianceResult(
            is_policy_compliant=is_compliant,
            failing_reasons=failing_reasons,
            current_student_status=status.current_status,
            active_applications_count=status.active_applications_count,
            max_active_applications=policy.max_active_applications,
            active_override_applied=override_applied,
            details={
                "target_ctc": target_ctc,
                "target_tier_name": target_tier.tier_name if target_tier else "Standard",
                "target_tier_rank": target_tier.order_rank if target_tier else 1,
                "current_highest_ctc": float(status.current_highest_ctc),
                "current_tier_rank": status.current_tier_rank,
            },
        )

    @classmethod
    async def simulate_student_policy_impact(
        cls,
        db: AsyncSession,
        student_id: int,
        drive_id: int,
        institution_id: int,
    ) -> PolicyImpactSimulationResponse:
        # Check compliance
        compliance = await cls.check_policy_compliance(db, student_id, drive_id, institution_id)
        policy = await cls.get_active_policy(db, institution_id)
        status = await cls.get_or_create_student_status(db, student_id, institution_id)

        # Drive details
        drive_stmt = (
            select(PlacementDrive)
            .where(PlacementDrive.id == drive_id)
            .options(selectinload(PlacementDrive.job_positions))
        )
        res_drive = await db.execute(drive_stmt)
        drive = res_drive.scalars().first()

        target_ctc = float(drive.job_positions[0].total_ctc) if drive.job_positions else 0.0
        target_tier = cls.resolve_tier_for_ctc(policy.tier_bands, target_ctc)
        target_tier_rank = target_tier.order_rank if target_tier else 1
        target_tier_name = target_tier.tier_name if target_tier else "Standard"

        # Determine current tier name
        current_tier_name = None
        for b in policy.tier_bands:
            if b.order_rank == status.current_tier_rank:
                current_tier_name = b.tier_name
                break

        # Simulate consequence of receiving an offer from this drive
        locked_tiers = [b.tier_name for b in policy.tier_bands if b.order_rank <= target_tier_rank]
        upgradeable_tiers = [b.tier_name for b in policy.tier_bands if b.order_rank > target_tier_rank]

        # Calculate next required CTC
        next_min_ctc = None
        if policy.dream_upgrade_multiplier:
            next_min_ctc = round(target_ctc * float(policy.dream_upgrade_multiplier), 2)
        elif upgradeable_tiers:
            next_tier = next((b for b in policy.tier_bands if b.order_rank == target_tier_rank + 1), None)
            if next_tier:
                next_min_ctc = float(next_tier.min_ctc)

        projected_impact = {
            "resulting_placement_status": "PLACED",
            "resulting_ctc": target_ctc,
            "resulting_tier_name": target_tier_name,
            "resulting_tier_rank": target_tier_rank,
            "locked_tiers": locked_tiers,
            "remaining_upgradeable_tiers": upgradeable_tiers,
            "next_min_ctc_required_for_upgrade": next_min_ctc,
            "post_offer_applications_frozen": not policy.allow_dream_upgrade or len(upgradeable_tiers) == 0,
        }

        return PolicyImpactSimulationResponse(
            can_apply=compliance.is_policy_compliant,
            policy_name=policy.name,
            compliance_reasons=compliance.failing_reasons if not compliance.is_policy_compliant else ["Fully compliant with institutional placement policy"],
            current_status=status.current_status,
            current_highest_ctc=float(status.current_highest_ctc),
            current_tier_name=current_tier_name,
            target_drive_id=drive_id,
            target_drive_title=drive.title,
            target_ctc=target_ctc,
            target_tier_name=target_tier_name,
            target_tier_rank=target_tier_rank,
            current_active_applications=status.active_applications_count,
            max_active_applications=policy.max_active_applications,
            projected_applications_if_applied=status.active_applications_count + 1,
            projected_impact_on_offer=projected_impact,
        )

    @classmethod
    async def grant_policy_override(
        cls,
        db: AsyncSession,
        institution_id: int,
        authorized_by_user_id: int,
        data: PolicyOverrideCreate,
    ) -> PolicyOverride:
        # Validate student belongs to institution
        stmt = select(StudentProfile).where(
            StudentProfile.id == data.student_id,
            StudentProfile.institution_id == institution_id,
        )
        res = await db.execute(stmt)
        student = res.scalars().first()
        if not student:
            raise NotFoundException("Student profile not found within your institution")

        override = PolicyOverride(
            institution_id=institution_id,
            student_id=data.student_id,
            policy_id=data.policy_id,
            authorized_by_user_id=authorized_by_user_id,
            override_type=data.override_type,
            justification=data.justification,
            is_active=True,
        )
        db.add(override)
        await db.commit()
        await db.refresh(override)
        return override