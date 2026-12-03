from typing import Optional
from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BadRequestException
from app.core.permissions import UserRole
from app.database.session import get_db
from app.modules.auth.dependencies import get_current_user, require_roles
from app.modules.auth.models import User
from app.modules.institutions.models import FacultyDepartmentMapping
from app.modules.analytics.schemas import (
    NAACReportResponse,
    NIRFReportResponse,
    OverviewAnalyticsResponse,
)
from app.modules.analytics.service import (
    export_naac_csv,
    export_nirf_csv,
    get_naac_report,
    get_nirf_report,
    get_overview_analytics,
)
from app.shared.serializers import StandardResponse

router = APIRouter(prefix="/analytics", tags=["Analytics & Compliance"])


def _resolve_institution_id(current_user: User, institution_id_param: Optional[int]) -> int:
    if current_user.role == UserRole.SUPER_ADMIN.value:
        target_id = institution_id_param or current_user.institution_id
        if not target_id:
            raise BadRequestException("institution_id must be provided for Super Admin query.")
        return target_id
    if not current_user.institution_id:
        raise BadRequestException("User has no affiliated institution.")
    return current_user.institution_id


@router.get("/overview", response_model=StandardResponse[OverviewAnalyticsResponse])
async def get_overview(
    academic_year: Optional[str] = Query(None, description="e.g. 2025-26"),
    batch_id: Optional[int] = Query(None, description="Filter by batch ID"),
    department_id: Optional[int] = Query(None, description="Filter by department ID"),
    institution_id: Optional[int] = Query(None, description="Super Admin target institution"),
    current_user: User = Depends(
        require_roles(
            UserRole.SUPER_ADMIN,
            UserRole.INSTITUTION_ADMIN,
            UserRole.PLACEMENT_OFFICER,
            UserRole.FACULTY_COORDINATOR,
        )
    ),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[OverviewAnalyticsResponse]:
    target_inst_id = _resolve_institution_id(current_user, institution_id)

    # Scoping for Faculty Coordinators to their assigned department
    if current_user.role == UserRole.FACULTY_COORDINATOR.value:
        mapping_res = await db.execute(
            select(FacultyDepartmentMapping).where(
                FacultyDepartmentMapping.user_id == current_user.id
            )
        )
        mapping = mapping_res.scalar_one_or_none()
        if mapping:
            department_id = mapping.department_id

    data = await get_overview_analytics(
        db,
        target_inst_id,
        academic_year=academic_year,
        batch_id=batch_id,
        department_id=department_id,
    )
    return StandardResponse(
        data=data,
        message="Overview analytics retrieved successfully.",
    )


@router.get("/naac")
async def get_naac(
    academic_year: Optional[str] = Query(None, description="e.g. 2025-26"),
    graduation_year: Optional[int] = Query(None, description="Filter by graduation year"),
    department_id: Optional[int] = Query(None, description="Filter by department ID"),
    format: str = Query("json", pattern="^(json|csv)$", description="Response format"),
    institution_id: Optional[int] = Query(None, description="Super Admin target institution"),
    current_user: User = Depends(
        require_roles(
            UserRole.SUPER_ADMIN,
            UserRole.INSTITUTION_ADMIN,
            UserRole.PLACEMENT_OFFICER,
        )
    ),
    db: AsyncSession = Depends(get_db),
):
    target_inst_id = _resolve_institution_id(current_user, institution_id)
    report = await get_naac_report(
        db,
        target_inst_id,
        academic_year=academic_year,
        graduation_year=graduation_year,
        department_id=department_id,
    )

    if format == "csv":
        csv_data = export_naac_csv(report)
        return Response(
            content=csv_data,
            media_type="text/csv",
            headers={"Content-Disposition": 'attachment; filename="naac_criterion_5_2_1.csv"'},
        )

    return StandardResponse(
        data=report,
        message="NAAC Criterion 5.2.1 report generated successfully.",
    )


@router.get("/naac/export")
async def export_naac(
    academic_year: Optional[str] = Query(None),
    graduation_year: Optional[int] = Query(None),
    department_id: Optional[int] = Query(None),
    institution_id: Optional[int] = Query(None),
    current_user: User = Depends(
        require_roles(
            UserRole.SUPER_ADMIN,
            UserRole.INSTITUTION_ADMIN,
            UserRole.PLACEMENT_OFFICER,
        )
    ),
    db: AsyncSession = Depends(get_db),
):
    target_inst_id = _resolve_institution_id(current_user, institution_id)
    report = await get_naac_report(
        db,
        target_inst_id,
        academic_year=academic_year,
        graduation_year=graduation_year,
        department_id=department_id,
    )
    csv_data = export_naac_csv(report)
    return Response(
        content=csv_data,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="naac_criterion_5_2_1.csv"'},
    )


@router.get("/nirf")
async def get_nirf(
    academic_year: Optional[str] = Query(None, description="e.g. 2025-26"),
    program_level: Optional[str] = Query(None, description="e.g. UNDERGRADUATE"),
    format: str = Query("json", pattern="^(json|csv)$", description="Response format"),
    institution_id: Optional[int] = Query(None, description="Super Admin target institution"),
    current_user: User = Depends(
        require_roles(
            UserRole.SUPER_ADMIN,
            UserRole.INSTITUTION_ADMIN,
            UserRole.PLACEMENT_OFFICER,
        )
    ),
    db: AsyncSession = Depends(get_db),
):
    target_inst_id = _resolve_institution_id(current_user, institution_id)
    report = await get_nirf_report(
        db,
        target_inst_id,
        academic_year=academic_year,
        program_level=program_level,
    )

    if format == "csv":
        csv_data = export_nirf_csv(report)
        return Response(
            content=csv_data,
            media_type="text/csv",
            headers={"Content-Disposition": 'attachment; filename="nirf_placement_report.csv"'},
        )

    return StandardResponse(
        data=report,
        message="NIRF placement metrics generated successfully.",
    )


@router.get("/nirf/export")
async def export_nirf(
    academic_year: Optional[str] = Query(None),
    program_level: Optional[str] = Query(None),
    institution_id: Optional[int] = Query(None),
    current_user: User = Depends(
        require_roles(
            UserRole.SUPER_ADMIN,
            UserRole.INSTITUTION_ADMIN,
            UserRole.PLACEMENT_OFFICER,
        )
    ),
    db: AsyncSession = Depends(get_db),
):
    target_inst_id = _resolve_institution_id(current_user, institution_id)
    report = await get_nirf_report(
        db,
        target_inst_id,
        academic_year=academic_year,
        program_level=program_level,
    )
    csv_data = export_nirf_csv(report)
    return Response(
        content=csv_data,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="nirf_placement_report.csv"'},
    )