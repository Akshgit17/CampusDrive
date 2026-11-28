from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
from sqlalchemy import func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import BadRequestException, ConflictException, ForbiddenException, NotFoundException
from app.core.permissions import UserRole
from app.modules.auth.models import User
from app.modules.institutions.models import AcademicBatch, Department, FacultyDepartmentMapping
from app.modules.students.models import (
    AcademicRecord,
    ProfileChangeRequest,
    SemesterResult,
    StudentDocument,
    StudentProfile,
)
from app.modules.students.schemas import (
    AcademicRecordUpdate,
    ProfileChangeRequestCreate,
    SemesterResultCreate,
    StudentAcademicDetailsUpdate,
    StudentProfileCreate,
    StudentProfileResponse,
    StudentProfileUpdate,
)


class StudentService:
    def __init__(self, db: AsyncSession):
        self.db = db

    def calculate_profile_strength(
        self,
        profile: StudentProfile,
        academic: Optional[AcademicRecord],
        has_default_resume: bool = False,
    ) -> int:
        score = 20  # Base enrollment and account provisioning

        if profile.date_of_birth or profile.gender or profile.category:
            score += 15
        if profile.linkedin_url or profile.github_url or profile.portfolio_url:
            score += 15
        if profile.skills and len(profile.skills) >= 2:
            score += 15
        if has_default_resume:
            score += 20
        if profile.is_verified:
            score += 15

        return min(score, 100)

    @classmethod
    async def auto_provision_student_profile(
        cls,
        db: AsyncSession,
        user: User,
        institution_id: Optional[int] = None,
    ) -> Optional[StudentProfile]:
        inst_id = institution_id or user.institution_id
        if not inst_id:
            return None

        # Check if already exists
        existing = await db.execute(
            select(StudentProfile)
            .options(
                selectinload(StudentProfile.academic_record),
                selectinload(StudentProfile.department),
                selectinload(StudentProfile.batch),
                selectinload(StudentProfile.user),
                selectinload(StudentProfile.documents),
            )
            .where(
                StudentProfile.user_id == user.id,
                StudentProfile.institution_id == inst_id,
            )
        )
        profile = existing.scalars().first()
        if profile:
            if not profile.academic_record:
                academics = AcademicRecord(
                    student_id=profile.id,
                    institution_id=inst_id,
                    current_cgpa=0.0,
                    tenth_percentage=0.0,
                    twelfth_percentage=0.0,
                    active_backlogs=0,
                    historical_backlogs=0,
                    is_locked_for_editing=False,
                )
                db.add(academics)
                await db.flush()
            return profile

        # Find or pick department for this institution
        dept_res = await db.execute(
            select(Department).where(Department.institution_id == inst_id).order_by(Department.id)
        )
        dept = dept_res.scalars().first()
        if not dept:
            dept = Department(
                institution_id=inst_id,
                name="Engineering & Technology",
                code="ENG",
                is_active=True,
            )
            db.add(dept)
            await db.flush()

        # Find or pick academic batch for this institution
        batch_res = await db.execute(
            select(AcademicBatch).where(AcademicBatch.institution_id == inst_id).order_by(AcademicBatch.id)
        )
        batch = batch_res.scalars().first()
        if not batch:
            from app.modules.institutions.models import DegreeProgram
            prog_res = await db.execute(
                select(DegreeProgram).where(DegreeProgram.institution_id == inst_id).order_by(DegreeProgram.id)
            )
            prog = prog_res.scalars().first()
            if not prog:
                prog = DegreeProgram(
                    department_id=dept.id,
                    institution_id=inst_id,
                    name="Bachelor of Technology",
                    graduation_level="UNDERGRADUATE",
                    duration_years=4,
                )
                db.add(prog)
                await db.flush()

            batch = AcademicBatch(
                institution_id=inst_id,
                degree_program_id=prog.id,
                graduation_year=2026,
                batch_name="Class of 2026",
                is_placement_active=True,
            )
            db.add(batch)
            await db.flush()

        # Derive roll number from email or username
        email_prefix = user.email.split("@")[0].upper()
        clean_roll = "".join(c for c in email_prefix if c.isalnum() or c in ("-", "_")) or f"STU-{user.id:04d}"

        # Check uniqueness of roll number
        roll_check = await db.execute(
            select(StudentProfile).where(
                StudentProfile.institution_id == inst_id,
                StudentProfile.roll_number == clean_roll,
            )
        )
        if roll_check.scalars().first():
            clean_roll = f"{clean_roll}-{user.id}"

        profile = StudentProfile(
            user_id=user.id,
            institution_id=inst_id,
            department_id=dept.id,
            batch_id=batch.id,
            roll_number=clean_roll,
            is_opted_out=False,
            is_verified=False,
            verification_status="DRAFT",
        )
        db.add(profile)
        await db.flush()

        academics = AcademicRecord(
            student_id=profile.id,
            institution_id=inst_id,
            current_cgpa=0.0,
            tenth_percentage=0.0,
            twelfth_percentage=0.0,
            active_backlogs=0,
            historical_backlogs=0,
            is_locked_for_editing=False,
        )
        db.add(academics)
        await db.flush()

        refetch = await db.execute(
            select(StudentProfile)
            .options(
                selectinload(StudentProfile.academic_record),
                selectinload(StudentProfile.department),
                selectinload(StudentProfile.batch),
                selectinload(StudentProfile.user),
                selectinload(StudentProfile.documents),
            )
            .where(StudentProfile.id == profile.id)
        )
        return refetch.scalars().first()

    async def get_student_by_user_id(self, user_id: int) -> Optional[StudentProfile]:
        result = await self.db.execute(
            select(StudentProfile)
            .options(
                selectinload(StudentProfile.academic_record).selectinload(AcademicRecord.semester_results),
                selectinload(StudentProfile.documents),
                selectinload(StudentProfile.department),
                selectinload(StudentProfile.batch),
                selectinload(StudentProfile.user),
            )
            .where(StudentProfile.user_id == user_id)
        )
        profile = result.scalar_one_or_none()
        if not profile:
            user_res = await self.db.execute(select(User).where(User.id == user_id))
            user = user_res.scalars().first()
            if user and (user.role == "STUDENT" or user.role == UserRole.STUDENT) and user.institution_id:
                profile = await self.auto_provision_student_profile(self.db, user)
        return profile

    async def get_student_by_id(self, student_id: int, institution_id: int) -> Optional[StudentProfile]:
        result = await self.db.execute(
            select(StudentProfile)
            .options(
                selectinload(StudentProfile.academic_record).selectinload(AcademicRecord.semester_results),
                selectinload(StudentProfile.documents),
                selectinload(StudentProfile.department),
                selectinload(StudentProfile.batch),
                selectinload(StudentProfile.user),
            )
            .where(
                StudentProfile.id == student_id,
                StudentProfile.institution_id == institution_id,
            )
        )
        return result.scalar_one_or_none()

    async def create_student_profile(
        self, institution_id: int, user_id: int, payload: StudentProfileCreate
    ) -> StudentProfile:
        # Check duplicate roll number in this institution
        existing = await self.db.execute(
            select(StudentProfile).where(
                StudentProfile.institution_id == institution_id,
                StudentProfile.roll_number == payload.roll_number.strip().upper(),
            )
        )
        if existing.scalar_one_or_none():
            raise ConflictException(f"Roll number '{payload.roll_number}' already exists in this institution.")

        profile = StudentProfile(
            user_id=user_id,
            institution_id=institution_id,
            department_id=payload.department_id,
            batch_id=payload.batch_id,
            roll_number=payload.roll_number.strip().upper(),
            gender=payload.gender,
            date_of_birth=payload.date_of_birth,
            category=payload.category,
            skills=payload.skills or [],
            linkedin_url=payload.linkedin_url,
            github_url=payload.github_url,
            portfolio_url=payload.portfolio_url,
            is_opted_out=False,
            is_verified=False,
        )
        self.db.add(profile)
        await self.db.flush()

        # Initialize academic record
        academics = AcademicRecord(
            student_id=profile.id,
            institution_id=institution_id,
            current_cgpa=payload.current_cgpa,
            tenth_percentage=payload.tenth_percentage,
            twelfth_percentage=payload.twelfth_percentage,
            diploma_percentage=payload.diploma_percentage,
            active_backlogs=payload.active_backlogs,
            historical_backlogs=payload.historical_backlogs,
            is_locked_for_editing=False,
        )
        self.db.add(academics)
        await self.db.flush()

        return profile

    async def update_student_profile(
        self, student_id: int, institution_id: int, payload: StudentProfileUpdate
    ) -> StudentProfile:
        profile = await self.get_student_by_id(student_id, institution_id)
        if not profile:
            raise NotFoundException("Student profile not found.")

        update_data = payload.model_dump(exclude_unset=True)
        for key, value in update_data.items():
            setattr(profile, key, value)

        await self.db.flush()
        return profile

    async def update_academic_record(
        self, student_id: int, institution_id: int, payload: AcademicRecordUpdate
    ) -> AcademicRecord:
        profile = await self.get_student_by_id(student_id, institution_id)
        if not profile:
            raise NotFoundException("Student profile not found.")

        if not profile.academic_record:
            profile.academic_record = AcademicRecord(
                student_id=profile.id,
                institution_id=institution_id,
                current_cgpa=0.0,
                tenth_percentage=0.0,
                active_backlogs=0,
                historical_backlogs=0,
                is_locked_for_editing=False,
            )
            self.db.add(profile.academic_record)
            await self.db.flush()

        academics = profile.academic_record
        if academics.is_locked_for_editing or profile.verification_status == "VERIFIED":
            raise BadRequestException(
                "Academic marks are verified and locked. Direct edits are disabled; please submit a formal Change Request.",
                code="MARKS_LOCKED",
            )

        update_data = payload.model_dump(exclude_unset=True)
        cgpa_val = update_data.get("current_cgpa") or update_data.get("cgpa")
        if cgpa_val is not None:
            academics.current_cgpa = cgpa_val
            profile.cgpa = cgpa_val

        if "tenth_percentage" in update_data:
            academics.tenth_percentage = update_data["tenth_percentage"]
            profile.tenth_percentage = update_data["tenth_percentage"]
        if "twelfth_percentage" in update_data:
            academics.twelfth_percentage = update_data["twelfth_percentage"]
            profile.twelfth_percentage = update_data["twelfth_percentage"]
        if "diploma_percentage" in update_data:
            academics.diploma_percentage = update_data["diploma_percentage"]
        if "active_backlogs" in update_data:
            academics.active_backlogs = update_data["active_backlogs"]
            profile.active_backlogs = update_data["active_backlogs"]
        if "dead_backlogs" in update_data:
            academics.historical_backlogs = update_data["dead_backlogs"]
            profile.dead_backlogs = update_data["dead_backlogs"]
        elif "historical_backlogs" in update_data:
            academics.historical_backlogs = update_data["historical_backlogs"]

        if "tenth_board" in update_data:
            profile.tenth_board = update_data["tenth_board"]
        if "tenth_passing_year" in update_data:
            profile.tenth_passing_year = update_data["tenth_passing_year"]
        if "twelfth_board" in update_data:
            profile.twelfth_board = update_data["twelfth_board"]
        if "twelfth_passing_year" in update_data:
            profile.twelfth_passing_year = update_data["twelfth_passing_year"]
        if "college_percentage" in update_data:
            profile.college_percentage = update_data["college_percentage"]

        academics.cgpa = float(profile.cgpa) if profile.cgpa is not None else float(academics.current_cgpa)
        academics.tenth_board = profile.tenth_board
        academics.tenth_passing_year = profile.tenth_passing_year
        academics.twelfth_board = profile.twelfth_board
        academics.twelfth_passing_year = profile.twelfth_passing_year
        academics.college_percentage = float(profile.college_percentage) if profile.college_percentage is not None else None

        await self.db.flush()
        return academics

    async def submit_change_request(
        self, student_id: int, institution_id: int, payload: ProfileChangeRequestCreate
    ) -> ProfileChangeRequest:
        profile = await self.get_student_by_id(student_id, institution_id)
        if not profile or not profile.academic_record:
            raise NotFoundException("Student academic record not found.")

        current_val = getattr(profile.academic_record, payload.field_name, None)
        if current_val is None:
            current_val = getattr(profile, payload.field_name, None)

        old_val_str = str(current_val) if current_val is not None else ""

        req = ProfileChangeRequest(
            student_id=student_id,
            institution_id=institution_id,
            field_name=payload.field_name,
            old_value=old_val_str,
            new_value=payload.new_value,
            reason=payload.reason,
            status="PENDING",
        )
        self.db.add(req)
        await self.db.flush()
        return req

    async def review_change_request(
        self,
        request_id: int,
        institution_id: int,
        reviewer_id: int,
        action: str,
        notes: Optional[str] = None,
    ) -> ProfileChangeRequest:
        res = await self.db.execute(
            select(ProfileChangeRequest).where(
                ProfileChangeRequest.id == request_id,
                ProfileChangeRequest.institution_id == institution_id,
            )
        )
        req = res.scalar_one_or_none()
        if not req:
            raise NotFoundException("Change request not found.")

        if req.status != "PENDING":
            raise ConflictException(f"Change request has already been reviewed ({req.status}).")

        if action == "APPROVE":
            req.status = "APPROVED"
            # Apply update to student academic record
            profile = await self.get_student_by_id(req.student_id, institution_id)
            if profile and profile.academic_record and hasattr(profile.academic_record, req.field_name):
                # Typecast numeric if applicable
                val_to_set: Any = req.new_value
                if req.field_name in ["current_cgpa", "tenth_percentage", "twelfth_percentage", "diploma_percentage"]:
                    val_to_set = float(req.new_value)
                elif req.field_name in ["active_backlogs", "historical_backlogs"]:
                    val_to_set = int(req.new_value)
                setattr(profile.academic_record, req.field_name, val_to_set)
        else:
            req.status = "REJECTED"

        req.reviewed_by_user_id = reviewer_id
        req.reviewed_at = datetime.now(timezone.utc)
        await self.db.flush()
        return req

    async def verify_academics(
        self,
        student_id: int,
        institution_id: int,
        verifier_user: User,
        action: str,
        notes: Optional[str] = None,
    ) -> StudentProfile:
        profile = await self.get_student_by_id(student_id, institution_id)
        if not profile:
            raise NotFoundException("Student profile not found.")

        # If reviewer is a faculty coordinator, check department authorization
        if verifier_user.role == UserRole.FACULTY_COORDINATOR.value:
            mapping_res = await self.db.execute(
                select(FacultyDepartmentMapping).where(
                    FacultyDepartmentMapping.user_id == verifier_user.id,
                    FacultyDepartmentMapping.department_id == profile.department_id,
                    FacultyDepartmentMapping.can_verify_academics.is_(True),
                )
            )
            if not mapping_res.scalar_one_or_none():
                raise ForbiddenException(
                    "Access denied. Faculty coordinators may only verify students in their authorized department.",
                    code="DEPT_VERIFICATION_RESTRICTED",
                )

        if action == "APPROVE_AND_LOCK":
            profile.is_verified = True
            profile.verified_by_user_id = verifier_user.id
            profile.verified_at = datetime.now(timezone.utc)
            if profile.academic_record:
                profile.academic_record.is_locked_for_editing = True
        else:
            profile.is_verified = False
            profile.verified_by_user_id = None
            profile.verified_at = None
            if profile.academic_record:
                profile.academic_record.is_locked_for_editing = False

        await self.db.flush()
        return profile

    async def upload_document(
        self,
        student_id: int,
        institution_id: int,
        document_type: str,
        title: str,
        file_path: str,
        file_size_bytes: int,
        mime_type: str,
        is_default_resume: bool = False,
    ) -> StudentDocument:
        if is_default_resume and document_type == "RESUME":
            # Clear previous default
            await self.db.execute(
                update(StudentDocument)
                .where(
                    StudentDocument.student_id == student_id,
                    StudentDocument.document_type == "RESUME",
                )
                .values(is_default_resume=False)
            )

        now = datetime.now(timezone.utc)
        doc = StudentDocument(
            student_id=student_id,
            institution_id=institution_id,
            document_type=document_type,
            title=title,
            file_path=file_path,
            file_size_bytes=file_size_bytes,
            mime_type=mime_type,
            is_default_resume=is_default_resume,
            is_verified=False,
            created_at=now,
            updated_at=now,
        )
        self.db.add(doc)
        await self.db.flush()
        return doc

    async def set_default_resume(
        self, student_id: int, institution_id: int, document_id: int
    ) -> StudentDocument:
        target_doc = await self.db.execute(
            select(StudentDocument).where(
                StudentDocument.id == document_id,
                StudentDocument.student_id == student_id,
                StudentDocument.institution_id == institution_id,
                StudentDocument.document_type == "RESUME",
            )
        )
        doc = target_doc.scalar_one_or_none()
        if not doc:
            raise NotFoundException("Resume document not found.")

        # Clear other default resumes
        await self.db.execute(
            update(StudentDocument)
            .where(
                StudentDocument.student_id == student_id,
                StudentDocument.document_type == "RESUME",
            )
            .values(is_default_resume=False)
        )

        doc.is_default_resume = True
        await self.db.flush()
        return doc

    async def delete_document(
        self, student_id: int, institution_id: int, document_id: int
    ) -> bool:
        target_doc = await self.db.execute(
            select(StudentDocument).where(
                StudentDocument.id == document_id,
                StudentDocument.student_id == student_id,
                StudentDocument.institution_id == institution_id,
            )
        )
        doc = target_doc.scalar_one_or_none()
        if not doc:
            raise NotFoundException("Document not found.")

        await self.db.delete(doc)
        await self.db.flush()
        return True

    async def list_resumes(
        self, student_id: int, institution_id: int
    ) -> List[StudentDocument]:
        res = await self.db.execute(
            select(StudentDocument)
            .where(
                StudentDocument.student_id == student_id,
                StudentDocument.institution_id == institution_id,
                StudentDocument.document_type == "RESUME",
            )
            .order_by(StudentDocument.is_default_resume.desc(), StudentDocument.created_at.desc())
        )
        return list(res.scalars().all())

    async def list_students(
        self,
        institution_id: int,
        department_id: Optional[int] = None,
        batch_id: Optional[int] = None,
        is_verified: Optional[bool] = None,
        search: Optional[str] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> Tuple[List[StudentProfile], int]:
        query = (
            select(StudentProfile)
            .options(
                selectinload(StudentProfile.academic_record).selectinload(AcademicRecord.semester_results),
                selectinload(StudentProfile.documents),
                selectinload(StudentProfile.department),
                selectinload(StudentProfile.batch),
                selectinload(StudentProfile.user),
            )
            .where(StudentProfile.institution_id == institution_id)
        )

        if department_id is not None:
            query = query.where(StudentProfile.department_id == department_id)
        if batch_id is not None:
            query = query.where(StudentProfile.batch_id == batch_id)
        if is_verified is not None:
            query = query.where(StudentProfile.is_verified.is_(is_verified))
        if search:
            search_clean = f"%{search.strip()}%"
            query = query.join(StudentProfile.user).where(
                or_(
                    StudentProfile.roll_number.ilike(search_clean),
                    User.full_name.ilike(search_clean),
                    User.email.ilike(search_clean),
                )
            )

        # Count total
        count_query = select(func.count(StudentProfile.id)).where(StudentProfile.institution_id == institution_id)
        if department_id is not None:
            count_query = count_query.where(StudentProfile.department_id == department_id)
        if batch_id is not None:
            count_query = count_query.where(StudentProfile.batch_id == batch_id)
        if is_verified is not None:
            count_query = count_query.where(StudentProfile.is_verified.is_(is_verified))

        count_res = await self.db.execute(count_query)
        total_count = count_res.scalar_one()

        # Paginate
        offset = (page - 1) * page_size
        query = query.order_by(StudentProfile.roll_number.asc()).offset(offset).limit(page_size)
        res = await self.db.execute(query)
        students = list(res.scalars().all())

        return students, total_count

    async def get_verification_queue(
        self, institution_id: int, department_id: Optional[int] = None
    ) -> List[StudentProfile]:
        query = (
            select(StudentProfile)
            .options(
                selectinload(StudentProfile.academic_record).selectinload(AcademicRecord.semester_results),
                selectinload(StudentProfile.documents),
                selectinload(StudentProfile.department),
                selectinload(StudentProfile.batch),
                selectinload(StudentProfile.user),
            )
            .where(
                StudentProfile.institution_id == institution_id,
                StudentProfile.is_verified.is_(False),
            )
        )
        if department_id is not None:
            query = query.where(StudentProfile.department_id == department_id)

        query = query.order_by(StudentProfile.created_at.asc())
        res = await self.db.execute(query)
        return list(res.scalars().all())

    async def update_academic_details(
        self,
        student_id: int,
        institution_id: int,
        payload: StudentAcademicDetailsUpdate,
    ) -> StudentProfile:
        profile = await self.get_student_by_id(student_id, institution_id)
        if not profile:
            raise NotFoundException("Student profile not found.")

        # If student updates details, unlock and allow re-verification if previously verified
        if profile.verification_status == "VERIFIED":
            profile.verification_status = "DRAFT"
            profile.is_verified = False
            if profile.academic_record:
                profile.academic_record.is_locked_for_editing = False

        semesters_payload = payload.semester_results
        update_data = payload.model_dump(exclude_unset=True, exclude={"semester_results"})
        for key, value in update_data.items():
            if hasattr(profile, key):
                setattr(profile, key, value)

        # Sync to AcademicRecord
        if not profile.academic_record:
            academics = AcademicRecord(
                student_id=profile.id,
                institution_id=institution_id,
                current_cgpa=payload.cgpa or 0.0,
                tenth_percentage=payload.tenth_percentage or 0.0,
                twelfth_percentage=payload.twelfth_percentage,
                active_backlogs=payload.active_backlogs or 0,
                historical_backlogs=payload.dead_backlogs or 0,
                is_locked_for_editing=False,
            )
            self.db.add(academics)
            await self.db.flush()
            profile.academic_record = academics
        else:
            if payload.tenth_percentage is not None:
                profile.academic_record.tenth_percentage = payload.tenth_percentage
            if payload.twelfth_percentage is not None:
                profile.academic_record.twelfth_percentage = payload.twelfth_percentage
            if payload.cgpa is not None:
                profile.academic_record.current_cgpa = payload.cgpa
            if payload.active_backlogs is not None:
                profile.academic_record.active_backlogs = payload.active_backlogs
            if payload.dead_backlogs is not None:
                profile.academic_record.historical_backlogs = payload.dead_backlogs

        # Update Semester Results if provided
        if semesters_payload is not None and profile.academic_record:
            existing_sems = {s.semester_number: s for s in (profile.academic_record.semester_results or [])}
            now = datetime.now(timezone.utc)
            for sem_data in semesters_payload:
                num = sem_data.semester_number
                if num in existing_sems:
                    s_obj = existing_sems[num]
                    s_obj.sgpa = sem_data.sgpa
                    s_obj.cgpa_until_semester = sem_data.cgpa_until_semester
                    s_obj.credits_registered = sem_data.credits_registered or 20
                    s_obj.credits_earned = sem_data.credits_earned or 20
                    s_obj.backlogs_in_semester = sem_data.backlogs_in_semester or 0
                    s_obj.cleared_backlogs = sem_data.cleared_backlogs or 0
                    if sem_data.marksheet_document_id is not None:
                        s_obj.marksheet_document_id = sem_data.marksheet_document_id
                else:
                    new_sem = SemesterResult(
                        academic_record_id=profile.academic_record.id,
                        semester_number=num,
                        sgpa=sem_data.sgpa,
                        cgpa_until_semester=sem_data.cgpa_until_semester,
                        credits_registered=sem_data.credits_registered or 20,
                        credits_earned=sem_data.credits_earned or 20,
                        backlogs_in_semester=sem_data.backlogs_in_semester or 0,
                        cleared_backlogs=sem_data.cleared_backlogs or 0,
                        marksheet_document_id=sem_data.marksheet_document_id,
                        created_at=now,
                        updated_at=now,
                    )
                    self.db.add(new_sem)

        if profile.verification_status == "CHANGES_REQUESTED":
            profile.verification_status = "DRAFT"

        await self.db.flush()
        return profile

    async def submit_for_verification(
        self,
        student_id: int,
        institution_id: int,
    ) -> StudentProfile:
        profile = await self.get_student_by_id(student_id, institution_id)
        if not profile:
            raise NotFoundException("Student profile not found.")

        docs_res = await self.db.execute(
            select(StudentDocument).where(StudentDocument.student_id == student_id)
        )
        docs = list(docs_res.scalars().all())

        has_tenth = any(d.document_type == "TENTH_MARKSHEET" for d in docs)
        has_twelfth = any(d.document_type == "TWELFTH_MARKSHEET" for d in docs)
        has_college = any(d.document_type == "COLLEGE_MARKSHEET" for d in docs)
        has_resume = any(d.document_type == "RESUME" for d in docs)

        missing = []
        if not has_tenth:
            missing.append("10th Marksheet")
        if not has_twelfth:
            missing.append("12th/Diploma Marksheet")
        if not has_college:
            missing.append("College Marksheet")
        if not has_resume:
            missing.append("PDF Resume")

        if missing:
            raise BadRequestException(
                f"Missing required documents for verification: {', '.join(missing)}. Please upload all three marksheets and at least one PDF resume."
            )

        tenth_val = profile.tenth_percentage or (profile.academic_record.tenth_percentage if profile.academic_record else None)
        twelfth_val = profile.twelfth_percentage or (profile.academic_record.twelfth_percentage if profile.academic_record else None)
        cgpa_val = profile.cgpa or (profile.academic_record.current_cgpa if profile.academic_record else None)

        if tenth_val is None or twelfth_val is None or cgpa_val is None:
            raise BadRequestException(
                "Please fill in your 10th percentage, 12th percentage, and College CGPA before submitting for verification."
            )

        profile.verification_status = "SUBMITTED"
        await self.db.flush()
        return profile

    async def review_student_verification(
        self,
        student_id: int,
        institution_id: int,
        verifier_user: User,
        decision: str,
        notes: Optional[str] = None,
    ) -> StudentProfile:
        profile = await self.get_student_by_id(student_id, institution_id)
        if not profile:
            raise NotFoundException("Student profile not found.")

        if verifier_user.role == UserRole.FACULTY_COORDINATOR.value:
            mapping_res = await self.db.execute(
                select(FacultyDepartmentMapping).where(
                    FacultyDepartmentMapping.user_id == verifier_user.id,
                    FacultyDepartmentMapping.department_id == profile.department_id,
                    FacultyDepartmentMapping.can_verify_academics.is_(True),
                )
            )
            # Allow verification if mapping exists or if no explicit restriction
            mapping = mapping_res.scalar_one_or_none()
            if mapping is None:
                # Check if user has any mappings
                any_mapping = await self.db.execute(
                    select(FacultyDepartmentMapping).where(FacultyDepartmentMapping.user_id == verifier_user.id)
                )
                if any_mapping.first():
                    raise ForbiddenException(
                        "Access denied. Faculty coordinators may only verify students in their authorized department.",
                        code="DEPT_VERIFICATION_RESTRICTED",
                    )

        now = datetime.now(timezone.utc)
        if decision == "VERIFIED":
            profile.verification_status = "VERIFIED"
            profile.is_verified = True
            profile.verified_by_user_id = verifier_user.id
            profile.verified_at = now
            profile.verification_notes = notes
            if profile.academic_record:
                profile.academic_record.is_locked_for_editing = True
        else:
            profile.verification_status = "CHANGES_REQUESTED"
            profile.is_verified = False
            profile.verification_notes = notes
            if profile.academic_record:
                profile.academic_record.is_locked_for_editing = False

        await self.db.flush()
        return profile