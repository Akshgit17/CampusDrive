from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import BadRequestException, ConflictException, NotFoundException
from app.modules.drives.models import DriveEligibleBatch, PlacementDrive
from app.modules.eligibility.evaluator import ASTEligibilityEvaluator, CriteriaEvaluationTrace, EvaluationResult
from app.modules.eligibility.models import (
    EligibilityEvaluation,
    EligibilityEvaluationCriteriaResult,
    EligibilityOverride,
    EligibilityRule,
    EligibilityRuleVersion,
)
from app.modules.eligibility.schemas import (
    CriteriaBreakdownItem,
    DepartmentSimulationStats,
    EligibilityOverrideCreate,
    EligibilityRuleCreate,
    EligibilitySimulationResponse,
    StudentEligibilityResponse,
)
from app.modules.students.models import AcademicRecord, StudentProfile


class EligibilityService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def save_rule(
        self, drive_id: int, institution_id: int, user_id: int, payload: EligibilityRuleCreate
    ) -> EligibilityRuleVersion:
        # 1. Verify drive exists in tenant
        drive_res = await self.db.execute(
            select(PlacementDrive).where(
                PlacementDrive.id == drive_id,
                PlacementDrive.institution_id == institution_id,
            )
        )
        drive = drive_res.scalar_one_or_none()
        if not drive:
            raise NotFoundException("Placement drive not found.")

        # 2. Check if an eligibility rule already exists for this drive
        rule_res = await self.db.execute(
            select(EligibilityRule).options(selectinload(EligibilityRule.versions)).where(EligibilityRule.drive_id == drive_id)
        )
        rule = rule_res.scalar_one_or_none()

        if not rule:
            # First version
            rule = EligibilityRule(
                drive_id=drive_id,
                institution_id=institution_id,
                name=payload.name.strip(),
                active_version_number=1,
            )
            self.db.add(rule)
            await self.db.flush()

            version = EligibilityRuleVersion(
                rule_id=rule.id,
                version_number=1,
                rule_ast=payload.rule_ast,
                created_by_user_id=user_id,
            )
            self.db.add(version)
        else:
            # Create next immutable version
            next_ver = rule.active_version_number + 1
            rule.name = payload.name.strip()
            rule.active_version_number = next_ver

            version = EligibilityRuleVersion(
                rule_id=rule.id,
                version_number=next_ver,
                rule_ast=payload.rule_ast,
                created_by_user_id=user_id,
            )
            self.db.add(version)

        await self.db.flush()
        return version

    async def get_active_rule(
        self, drive_id: int, institution_id: int
    ) -> Tuple[Optional[EligibilityRule], Optional[EligibilityRuleVersion]]:
        rule_res = await self.db.execute(
            select(EligibilityRule)
            .options(selectinload(EligibilityRule.versions))
            .where(
                EligibilityRule.drive_id == drive_id,
                EligibilityRule.institution_id == institution_id,
            )
        )
        rule = rule_res.scalar_one_or_none()
        if not rule:
            return None, None

        for ver in rule.versions:
            if ver.version_number == rule.active_version_number:
                return rule, ver

        # Fallback to first available version
        return rule, rule.versions[0] if rule.versions else None

    def _build_student_context(self, student: StudentProfile) -> Dict[str, Any]:
        academics = student.academic_record
        return {
            "current_cgpa": float(academics.current_cgpa) if academics else 0.0,
            "tenth_percentage": float(academics.tenth_percentage) if academics else 0.0,
            "twelfth_percentage": float(academics.twelfth_percentage) if academics and academics.twelfth_percentage is not None else None,
            "diploma_percentage": float(academics.diploma_percentage) if academics and academics.diploma_percentage is not None else None,
            "active_backlogs": academics.active_backlogs if academics else 0,
            "historical_backlogs": academics.historical_backlogs if academics else 0,
            "department_code": student.department.code if student.department else "",
            "department_name": student.department.name if student.department else "",
            "gender": student.gender or "",
            "category": student.category or "",
            "skills": student.skills or [],
            "batch_id": student.batch_id,
            "is_verified": student.is_verified,
        }

    async def evaluate_student(
        self, drive_id: int, student_id: int, institution_id: int
    ) -> StudentEligibilityResponse:
        # 1. Fetch drive and eligible batch IDs
        drive_res = await self.db.execute(
            select(PlacementDrive)
            .options(selectinload(PlacementDrive.eligible_batches))
            .where(
                PlacementDrive.id == drive_id,
                PlacementDrive.institution_id == institution_id,
            )
        )
        drive = drive_res.scalar_one_or_none()
        if not drive:
            raise NotFoundException("Placement drive not found.")

        # 2. Fetch student with full records
        student_res = await self.db.execute(
            select(StudentProfile)
            .options(
                selectinload(StudentProfile.academic_record),
                selectinload(StudentProfile.department),
                selectinload(StudentProfile.batch),
            )
            .where(
                StudentProfile.id == student_id,
                StudentProfile.institution_id == institution_id,
            )
        )
        student = student_res.scalar_one_or_none()
        if not student:
            raise NotFoundException("Student profile not found.")

        # 3. Check for manual TPO override
        override_res = await self.db.execute(
            select(EligibilityOverride).where(
                EligibilityOverride.drive_id == drive_id,
                EligibilityOverride.student_id == student_id,
            )
        )
        override = override_res.scalar_one_or_none()

        # 4. Preliminary hard exclusions: Opt-Out & Batch Exclusion
        if student.is_opted_out:
            return StudentEligibilityResponse(
                drive_id=drive_id,
                student_id=student_id,
                is_eligible=False,
                failing_reasons=["Student has voluntarily opted out of campus placements."],
            )

        eligible_batch_ids = {b.batch_id for b in (drive.eligible_batches or [])}
        if eligible_batch_ids and student.batch_id not in eligible_batch_ids:
            return StudentEligibilityResponse(
                drive_id=drive_id,
                student_id=student_id,
                is_eligible=False,
                failing_reasons=[f"Student academic batch '{student.batch.batch_name if student.batch else ''}' is not eligible for this drive."],
            )

        # 5. Fetch active rule version
        rule, version = await self.get_active_rule(drive_id, institution_id)

        if not version or not version.rule_ast:
            # No custom AST defined: eligible by default (since batch matched)
            is_eligible = True
            eval_result = EvaluationResult(is_eligible=True, traces=[])
        else:
            context = self._build_student_context(student)
            eval_result = ASTEligibilityEvaluator.evaluate(version.rule_ast, context)
            is_eligible = eval_result.is_eligible

        # 5b. Direct check of drive hard cutoff criteria
        hard_cutoff_failures = []
        academics = student.academic_record
        tenth = float(academics.tenth_percentage) if academics and academics.tenth_percentage is not None else 0.0
        twelfth = float(academics.twelfth_percentage) if academics and academics.twelfth_percentage is not None else (float(academics.diploma_percentage) if academics and academics.diploma_percentage is not None else 0.0)
        cgpa = float(academics.current_cgpa) if academics and academics.current_cgpa is not None else 0.0
        backlogs = academics.active_backlogs if academics and academics.active_backlogs is not None else 0

        if getattr(drive, "min_tenth_percentage", None) is not None and tenth < float(drive.min_tenth_percentage):
            hard_cutoff_failures.append(f"10th standard score {tenth}% is below minimum cutoff of {float(drive.min_tenth_percentage)}%")
        if getattr(drive, "min_twelfth_percentage", None) is not None and twelfth < float(drive.min_twelfth_percentage):
            hard_cutoff_failures.append(f"12th / Diploma score {twelfth}% is below minimum cutoff of {float(drive.min_twelfth_percentage)}%")
        if getattr(drive, "min_cgpa", None) is not None and cgpa < float(drive.min_cgpa):
            hard_cutoff_failures.append(f"College CGPA {cgpa} is below minimum cutoff of {float(drive.min_cgpa)}")
        if getattr(drive, "max_active_backlogs", None) is not None and backlogs > int(drive.max_active_backlogs):
            hard_cutoff_failures.append(f"Active backlogs ({backlogs}) exceed maximum allowed of {int(drive.max_active_backlogs)}")

        if hard_cutoff_failures:
            is_eligible = False
            for h in hard_cutoff_failures:
                if h not in eval_result.failing_reasons:
                    eval_result.failing_reasons.append(h)

        # 6. Apply override if present
        is_overridden = False
        override_reason = None
        if override:
            is_overridden = True
            is_eligible = override.is_override_eligible
            override_reason = override.reason

        # 7. Persist or update EligibilityEvaluation snapshot
        if version:
            eval_record_res = await self.db.execute(
                select(EligibilityEvaluation)
                .options(selectinload(EligibilityEvaluation.criteria_results))
                .where(
                    EligibilityEvaluation.drive_id == drive_id,
                    EligibilityEvaluation.rule_version_id == version.id,
                    EligibilityEvaluation.student_id == student_id,
                )
            )
            eval_record = eval_record_res.scalar_one_or_none()

            if not eval_record:
                eval_record = EligibilityEvaluation(
                    drive_id=drive_id,
                    rule_version_id=version.id,
                    student_id=student_id,
                    is_eligible=is_eligible,
                )
                self.db.add(eval_record)
                await self.db.flush()
            else:
                eval_record.is_eligible = is_eligible
                # Clear previous criteria results
                for cr in eval_record.criteria_results:
                    await self.db.delete(cr)
                await self.db.flush()

            # Record criteria results
            for t in eval_result.traces:
                crit_rec = EligibilityEvaluationCriteriaResult(
                    evaluation_id=eval_record.id,
                    field_name=t.field,
                    operator=t.operator,
                    expected_value=t.expected_value,
                    actual_value=t.actual_value,
                    is_satisfied=t.is_satisfied,
                )
                self.db.add(crit_rec)

            await self.db.flush()

        breakdown_items = [
            CriteriaBreakdownItem(
                field=t.field,
                operator=t.operator,
                expected_value=t.expected_value,
                actual_value=t.actual_value,
                is_satisfied=t.is_satisfied,
                explanation=t.explanation,
            )
            for t in eval_result.traces
        ]

        return StudentEligibilityResponse(
            drive_id=drive_id,
            student_id=student_id,
            is_eligible=is_eligible,
            is_overridden=is_overridden,
            override_reason=override_reason,
            failing_reasons=eval_result.failing_reasons,
            criteria_breakdown=breakdown_items,
            rule_version_number=version.version_number if version else None,
        )

    async def simulate_drive_eligibility(
        self, drive_id: int, institution_id: int, custom_ast: Optional[Dict[str, Any]] = None
    ) -> EligibilitySimulationResponse:
        # Fetch drive
        drive_res = await self.db.execute(
            select(PlacementDrive)
            .options(selectinload(PlacementDrive.eligible_batches))
            .where(
                PlacementDrive.id == drive_id,
                PlacementDrive.institution_id == institution_id,
            )
        )
        drive = drive_res.scalar_one_or_none()
        if not drive:
            raise NotFoundException("Placement drive not found.")

        batch_ids = [b.batch_id for b in (drive.eligible_batches or [])]
        if not batch_ids:
            return EligibilitySimulationResponse(
                drive_id=drive_id,
                total_candidates_evaluated=0,
                total_eligible=0,
                total_ineligible=0,
                overall_eligibility_rate_percent=0.0,
                department_breakdown=[],
            )

        # Resolve AST to simulate
        if custom_ast:
            rule_ast = custom_ast
        else:
            _, version = await self.get_active_rule(drive_id, institution_id)
            rule_ast = version.rule_ast if version else {}

        # Fetch all candidate student records in eligible batches
        students_res = await self.db.execute(
            select(StudentProfile)
            .options(
                selectinload(StudentProfile.academic_record),
                selectinload(StudentProfile.department),
            )
            .where(
                StudentProfile.institution_id == institution_id,
                StudentProfile.batch_id.in_(batch_ids),
                StudentProfile.is_opted_out.is_(False),
            )
        )
        students = students_res.scalars().all()

        total_evaluated = len(students)
        total_eligible = 0
        dept_stats: Dict[int, Dict[str, Any]] = {}

        for student in students:
            dept_id = student.department_id
            dept_code = student.department.code if student.department else "GEN"

            if dept_id not in dept_stats:
                dept_stats[dept_id] = {
                    "department_id": dept_id,
                    "department_code": dept_code,
                    "total_students": 0,
                    "eligible_count": 0,
                    "ineligible_count": 0,
                }

            dept_stats[dept_id]["total_students"] += 1

            # Evaluate
            context = self._build_student_context(student)
            result = ASTEligibilityEvaluator.evaluate(rule_ast, context)
            if result.is_eligible:
                total_eligible += 1
                dept_stats[dept_id]["eligible_count"] += 1
            else:
                dept_stats[dept_id]["ineligible_count"] += 1

        total_ineligible = total_evaluated - total_eligible
        rate = round((total_eligible / total_evaluated * 100.0), 2) if total_evaluated > 0 else 0.0

        breakdowns = []
        for d_id, data in dept_stats.items():
            t_dept = data["total_students"]
            e_dept = data["eligible_count"]
            dept_rate = round((e_dept / t_dept * 100.0), 2) if t_dept > 0 else 0.0
            breakdowns.append(
                DepartmentSimulationStats(
                    department_id=d_id,
                    department_code=data["department_code"],
                    total_students=t_dept,
                    eligible_count=e_dept,
                    ineligible_count=data["ineligible_count"],
                    eligibility_rate_percent=dept_rate,
                )
            )

        return EligibilitySimulationResponse(
            drive_id=drive_id,
            total_candidates_evaluated=total_evaluated,
            total_eligible=total_eligible,
            total_ineligible=total_ineligible,
            overall_eligibility_rate_percent=rate,
            department_breakdown=breakdowns,
        )

    async def grant_override(
        self,
        drive_id: int,
        institution_id: int,
        granted_by_user_id: int,
        payload: EligibilityOverrideCreate,
    ) -> EligibilityOverride:
        # Verify drive
        drive_res = await self.db.execute(
            select(PlacementDrive).where(
                PlacementDrive.id == drive_id,
                PlacementDrive.institution_id == institution_id,
            )
        )
        if not drive_res.scalar_one_or_none():
            raise NotFoundException("Placement drive not found.")

        # Verify student belongs to this institution
        student_res = await self.db.execute(
            select(StudentProfile).where(
                StudentProfile.id == payload.student_id,
                StudentProfile.institution_id == institution_id,
            )
        )
        if not student_res.scalar_one_or_none():
            raise NotFoundException("Student profile not found in this institution.")

        # Check existing override
        existing_res = await self.db.execute(
            select(EligibilityOverride).where(
                EligibilityOverride.drive_id == drive_id,
                EligibilityOverride.student_id == payload.student_id,
            )
        )
        override = existing_res.scalar_one_or_none()
        if override:
            override.is_override_eligible = payload.is_override_eligible
            override.reason = payload.reason.strip()
            override.granted_by_user_id = granted_by_user_id
            override.granted_at = datetime.now(timezone.utc)
        else:
            override = EligibilityOverride(
                drive_id=drive_id,
                student_id=payload.student_id,
                is_override_eligible=payload.is_override_eligible,
                reason=payload.reason.strip(),
                granted_by_user_id=granted_by_user_id,
            )
            self.db.add(override)

        await self.db.flush()
        return override