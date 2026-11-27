from typing import List, Optional
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictException, NotFoundException
from app.modules.institutions.models import (
    AcademicBatch,
    DegreeProgram,
    Department,
    FacultyDepartmentMapping,
    Institution,
    InstitutionSettings,
)
from app.modules.institutions.schemas import (
    AcademicBatchCreate,
    CoordinatorAssignmentRequest,
    DegreeProgramCreate,
    DepartmentCreate,
    InstitutionAdminCreate,
    InstitutionCreate,
    InstitutionSettingsUpdate,
    InstitutionUpdate,
)


class InstitutionService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_institution(self, payload: InstitutionCreate) -> Institution:
        # Check code and subdomain uniqueness
        existing_code = await self.db.execute(
            select(Institution).where(Institution.code == payload.code.upper())
        )
        if existing_code.scalar_one_or_none():
            raise ConflictException(f"Institution code '{payload.code.upper()}' is already in use.")

        existing_sub = await self.db.execute(
            select(Institution).where(Institution.subdomain == payload.subdomain.lower())
        )
        if existing_sub.scalar_one_or_none():
            raise ConflictException(f"Subdomain '{payload.subdomain.lower()}' is already taken.")

        institution = Institution(
            name=payload.name,
            code=payload.code.upper(),
            subdomain=payload.subdomain.lower(),
            status="ACTIVE",
            subscription_tier=payload.subscription_tier,
            seat_limit=payload.seat_limit,
            primary_color=payload.primary_color,
        )
        self.db.add(institution)
        await self.db.flush()

        # Initialize default settings
        settings = InstitutionSettings(
            institution_id=institution.id,
            academic_year_current="2025-26",
            allow_student_reschedule_requests=True,
            allow_student_opt_out=True,
            require_faculty_approval_for_profile_edit=True,
            max_active_applications_per_student=5,
        )
        self.db.add(settings)
        await self.db.flush()

        # Provision initial Primary Placement Officer / TPO Admin if credentials provided
        if payload.tpo_email and payload.tpo_password:
            from app.core.security import hash_password
            from app.modules.auth.models import User
            from app.core.permissions import UserRole

            tpo_user = User(
                email=str(payload.tpo_email).lower(),
                password_hash=hash_password(payload.tpo_password),
                full_name=payload.tpo_name or f"{payload.name} Placement Officer",
                role=UserRole.INSTITUTION_ADMIN.value,
                institution_id=institution.id,
                is_active=True,
                is_verified=True,
            )
            self.db.add(tpo_user)
            await self.db.flush()

        await self.db.refresh(institution)
        return institution

    async def get_institution_by_id(self, institution_id: int) -> Optional[Institution]:
        result = await self.db.execute(
            select(Institution).where(Institution.id == institution_id)
        )
        return result.scalar_one_or_none()

    async def list_all_institutions(self) -> List[Institution]:
        result = await self.db.execute(select(Institution).order_by(Institution.id.desc()))
        return list(result.scalars().all())

    async def delete_institution(self, institution_id: int) -> bool:
        institution = await self.get_institution_by_id(institution_id)
        if not institution:
            raise NotFoundException("Institution not found.")
        await self.db.delete(institution)
        await self.db.flush()
        return True

    async def get_institution_by_subdomain(self, subdomain: str) -> Optional[Institution]:
        result = await self.db.execute(
            select(Institution).where(Institution.subdomain == subdomain.lower())
        )
        return result.scalar_one_or_none()

    async def update_institution(self, institution_id: int, payload: InstitutionUpdate) -> Institution:
        institution = await self.get_institution_by_id(institution_id)
        if not institution:
            raise NotFoundException("Institution not found.")

        update_data = payload.model_dump(exclude_unset=True)
        for key, value in update_data.items():
            setattr(institution, key, value)

        await self.db.flush()
        await self.db.refresh(institution)
        return institution

    async def get_institution_primary_tpo(self, institution_id: int):
        from app.modules.auth.models import User
        from app.core.permissions import UserRole

        result = await self.db.execute(
            select(User).where(
                User.institution_id == institution_id,
                User.role.in_([UserRole.INSTITUTION_ADMIN.value, UserRole.PLACEMENT_OFFICER.value]),
                User.is_active == True,
            ).order_by(User.id.asc())
        )
        return result.scalars().first()

    async def list_institution_admins(self, institution_id: int) -> List:
        from app.modules.auth.models import User
        from app.core.permissions import UserRole

        result = await self.db.execute(
            select(User).where(
                User.institution_id == institution_id,
                User.role.in_([UserRole.INSTITUTION_ADMIN.value, UserRole.PLACEMENT_OFFICER.value]),
            ).order_by(User.id.asc())
        )
        return list(result.scalars().all())

    async def add_institution_admin(
        self, institution_id: int, payload: InstitutionAdminCreate
    ):
        from app.core.security import hash_password
        from app.modules.auth.models import User
        from app.core.permissions import UserRole

        inst = await self.get_institution_by_id(institution_id)
        if not inst:
            raise NotFoundException("Institution not found.")

        existing = await self.db.execute(
            select(User).where(User.email == str(payload.email).lower())
        )
        if existing.scalar_one_or_none():
            raise ConflictException(f"User with email '{payload.email}' already exists.")

        assigned_role = (
            UserRole.PLACEMENT_OFFICER.value
            if payload.role.upper() == UserRole.PLACEMENT_OFFICER.value
            else UserRole.INSTITUTION_ADMIN.value
        )

        admin = User(
            email=str(payload.email).lower(),
            password_hash=hash_password(payload.password),
            full_name=payload.full_name,
            role=assigned_role,
            institution_id=institution_id,
            is_active=True,
            is_verified=True,
        )
        self.db.add(admin)
        await self.db.flush()
        await self.db.refresh(admin)
        return admin

    async def get_settings(self, institution_id: int) -> InstitutionSettings:
        result = await self.db.execute(
            select(InstitutionSettings).where(InstitutionSettings.institution_id == institution_id)
        )
        settings = result.scalar_one_or_none()
        if not settings:
            settings = InstitutionSettings(institution_id=institution_id)
            self.db.add(settings)
            await self.db.flush()
        return settings

    async def update_settings(self, institution_id: int, payload: InstitutionSettingsUpdate) -> InstitutionSettings:
        settings = await self.get_settings(institution_id)
        update_data = payload.model_dump(exclude_unset=True)
        for key, value in update_data.items():
            setattr(settings, key, value)
        await self.db.flush()
        return settings

    async def create_department(self, institution_id: int, payload: DepartmentCreate) -> Department:
        # Enforce uniqueness within the institution
        existing = await self.db.execute(
            select(Department).where(
                Department.institution_id == institution_id,
                Department.code == payload.code.upper(),
            )
        )
        if existing.scalar_one_or_none():
            raise ConflictException(f"Department code '{payload.code.upper()}' already exists in this institution.")

        dept = Department(
            institution_id=institution_id,
            name=payload.name,
            code=payload.code.upper(),
            is_active=True,
        )
        self.db.add(dept)
        await self.db.flush()
        return dept

    async def list_departments(self, institution_id: int, is_active: Optional[bool] = None) -> List[Department]:
        query = select(Department).where(Department.institution_id == institution_id)
        if is_active is not None:
            query = query.where(Department.is_active == is_active)
        query = query.order_by(Department.name.asc())
        result = await self.db.execute(query)
        return list(result.scalars().all())

    async def create_degree_program(self, institution_id: int, payload: DegreeProgramCreate) -> DegreeProgram:
        # Verify department belongs to this institution
        dept_result = await self.db.execute(
            select(Department).where(
                Department.id == payload.department_id,
                Department.institution_id == institution_id,
            )
        )
        if not dept_result.scalar_one_or_none():
            raise NotFoundException("Department not found in this institution.")

        program = DegreeProgram(
            department_id=payload.department_id,
            institution_id=institution_id,
            name=payload.name,
            graduation_level=payload.graduation_level,
            duration_years=payload.duration_years,
        )
        self.db.add(program)
        await self.db.flush()
        return program

    async def create_academic_batch(self, institution_id: int, payload: AcademicBatchCreate) -> AcademicBatch:
        # Verify degree program belongs to this institution
        prog_result = await self.db.execute(
            select(DegreeProgram).where(
                DegreeProgram.id == payload.degree_program_id,
                DegreeProgram.institution_id == institution_id,
            )
        )
        if not prog_result.scalar_one_or_none():
            raise NotFoundException("Degree program not found in this institution.")

        batch = AcademicBatch(
            institution_id=institution_id,
            degree_program_id=payload.degree_program_id,
            graduation_year=payload.graduation_year,
            batch_name=payload.batch_name,
            is_placement_active=True,
        )
        self.db.add(batch)
        await self.db.flush()
        return batch

    async def list_batches(self, institution_id: int) -> List[AcademicBatch]:
        query = select(AcademicBatch).where(AcademicBatch.institution_id == institution_id).order_by(AcademicBatch.graduation_year.desc())
        result = await self.db.execute(query)
        return list(result.scalars().all())

    async def assign_coordinator(self, institution_id: int, payload: CoordinatorAssignmentRequest) -> FacultyDepartmentMapping:
        dept_result = await self.db.execute(
            select(Department).where(
                Department.id == payload.department_id,
                Department.institution_id == institution_id,
            )
        )
        if not dept_result.scalar_one_or_none():
            raise NotFoundException("Department not found in this institution.")

        mapping = FacultyDepartmentMapping(
            user_id=payload.user_id,
            department_id=payload.department_id,
            institution_id=institution_id,
            can_verify_academics=payload.can_verify_academics,
        )
        self.db.add(mapping)
        await self.db.flush()
        return mapping