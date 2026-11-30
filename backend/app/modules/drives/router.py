from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, File, Form, Query, Response, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ForbiddenException, NotFoundException
from app.core.permissions import UserRole
from app.core.storage import get_storage_provider
from app.services.spreadsheet import SpreadsheetService
from app.database.session import get_db
from app.modules.auth.dependencies import get_current_user, require_roles
from app.modules.auth.models import User
from app.modules.applications.schemas import ApplicationResponse, ApplicationSubmitRequest
from app.modules.drives.models import PlacementDrive
from app.modules.rounds.models import RecruitmentRound
from app.modules.drives.schemas import (
    DriveDocumentResponse,
    DriveRecruiterAssignmentRequest,
    DriveRecruiterResponse,
    DriveStatusTransitionRequest,
    JobPositionResponse,
    PlacementDriveCreate,
    PlacementDriveResponse,
    PlacementDriveUpdate,
)
from app.modules.drives.service import PlacementDriveService
from app.modules.institutions.dependencies import require_active_tenant
from app.modules.institutions.models import Institution
from app.shared.serializers import StandardResponse

router = APIRouter(prefix="/drives", tags=["Placement Drives & Job Postings"])


def _format_drive_response(drive: PlacementDrive) -> PlacementDriveResponse:
    positions = [
        JobPositionResponse(
            id=p.id,
            role_title=p.role_title,
            description=p.description,
            job_type=p.job_type or "FULL_TIME",
            employment_type_label=p.employment_type_label or ("Full Time" if (p.job_type == "FULL_TIME") else p.job_type),
            location=p.location or (drive.job_locations[0] if drive.job_locations else "On-Campus"),
            base_salary=float(p.base_salary) if p.base_salary is not None else None,
            variable_salary=float(p.variable_salary) if p.variable_salary is not None else None,
            stocks_value=float(p.stocks_value) if p.stocks_value is not None else None,
            total_ctc=float(p.total_ctc),
            ctc_min=float(p.ctc_min) if p.ctc_min is not None else None,
            ctc_max=float(p.ctc_max) if p.ctc_max is not None else None,
            ctc_display=p.ctc_display or (f"INR {float(p.total_ctc):,.0f}" if p.total_ctc else None),
            stipend_per_month=float(p.stipend_per_month) if p.stipend_per_month is not None else None,
            joining_date_text=p.joining_date_text,
            openings=p.openings,
            required_skills=p.required_skills or [],
            salary_annexure=p.salary_annexure,
            tier_classification=p.tier_classification,
            bond_details=p.bond_details,
        )
        for p in (drive.job_positions or [])
    ]
    batch_ids = [eb.batch_id for eb in (drive.eligible_batches or [])]
    batch_names = [eb.batch.batch_name for eb in (drive.eligible_batches or []) if eb.batch]
    course_names = []
    if "eligible_batches" in drive.__dict__ and drive.eligible_batches:
        for eb in drive.eligible_batches:
            if eb.batch and "degree_program" in eb.batch.__dict__ and eb.batch.degree_program:
                prog = eb.batch.degree_program
                c_name = getattr(prog, "name", None)
                if "department" in prog.__dict__ and prog.department and getattr(prog.department, "course_name", None):
                    c_name = prog.department.course_name
                if c_name and c_name not in course_names:
                    course_names.append(c_name)

    docs = []
    if "documents" in drive.__dict__:
        docs = [
            DriveDocumentResponse(
                id=d.id,
                institution_id=d.institution_id,
                drive_id=d.drive_id,
                document_kind=d.document_kind,
                title=d.title,
                file_path=d.file_path,
                file_name=d.file_name,
                file_size_bytes=d.file_size_bytes,
                uploaded_by_user_id=d.uploaded_by_user_id,
                created_at=d.created_at,
            )
            for d in (drive.documents or [])
        ]

    company_logo = None
    if "company" in drive.__dict__ and drive.company:
        company_logo = drive.company.logo_url

    return PlacementDriveResponse(
        id=drive.id,
        institution_id=drive.institution_id,
        company_id=drive.company_id,
        company_name=drive.company.legal_name if drive.company else "",
        company_logo_url=company_logo,
        title=drive.title,
        subtitle=drive.subtitle or "CAMPUS DRIVE",
        drive_code=drive.drive_code,
        drive_mode=drive.drive_mode or "ON_CAMPUS",
        status=drive.status,
        employment_type=drive.employment_type,
        job_locations=drive.job_locations or [],
        total_vacancies=drive.total_vacancies,
        application_deadline=drive.application_deadline,
        registration_deadline=drive.registration_deadline or drive.application_deadline,
        withdrawal_deadline=drive.withdrawal_deadline,
        drive_date=drive.drive_date,
        company_overview=drive.company_overview,
        selection_process=drive.selection_process,
        bond_required=bool(drive.bond_required),
        bond_status_text=drive.bond_status_text or ("YES" if drive.bond_required else "NO"),
        bond_duration_months=drive.bond_duration_months,
        bond_duration_text=drive.bond_duration_text,
        bond_amount=float(drive.bond_amount) if drive.bond_amount is not None else None,
        bond_amount_text=drive.bond_amount_text,
        bond_details=drive.bond_details,
        other_terms=drive.other_terms,
        min_tenth_percentage=float(drive.min_tenth_percentage) if getattr(drive, "min_tenth_percentage", None) is not None else None,
        min_twelfth_percentage=float(drive.min_twelfth_percentage) if getattr(drive, "min_twelfth_percentage", None) is not None else None,
        min_cgpa=float(drive.min_cgpa) if getattr(drive, "min_cgpa", None) is not None else None,
        max_active_backlogs=drive.max_active_backlogs if getattr(drive, "max_active_backlogs", None) is not None else None,
        details_updated_at=drive.details_updated_at,
        positions=positions,
        eligible_batch_ids=batch_ids,
        eligible_batch_names=batch_names,
        eligible_course_names=course_names,
        documents=docs,
        created_at=drive.created_at,
    )


@router.post(
    "",
    response_model=StandardResponse[PlacementDriveResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Create a new placement drive in DRAFT state",
)
async def create_placement_drive(
    payload: PlacementDriveCreate,
    tenant: Institution = Depends(require_active_tenant),
    current_user: User = Depends(
        require_roles(UserRole.SUPER_ADMIN, UserRole.INSTITUTION_ADMIN, UserRole.PLACEMENT_OFFICER)
    ),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[PlacementDriveResponse]:
    service = PlacementDriveService(db)
    drive = await service.create_drive(
        institution_id=tenant.id,
        created_by_user_id=current_user.id,
        payload=payload,
    )
    return StandardResponse(
        success=True,
        data=_format_drive_response(drive),
        message=f"Placement drive '{drive.title}' created in DRAFT state.",
    )


@router.get(
    "",
    response_model=StandardResponse[List[PlacementDriveResponse]],
    summary="List drives with role-based scoping",
)
async def list_placement_drives(
    status_filter: Optional[str] = Query(None, alias="status"),
    company_id: Optional[int] = Query(None),
    batch_id: Optional[int] = Query(None),
    tenant: Institution = Depends(require_active_tenant),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[List[PlacementDriveResponse]]:
    service = PlacementDriveService(db)
    student_view = (current_user.role == UserRole.STUDENT.value)
    drives = await service.list_drives(
        institution_id=tenant.id,
        status_filter=status_filter,
        company_id=company_id,
        batch_id=batch_id,
        student_view=student_view,
    )
    return StandardResponse(
        success=True,
        data=[_format_drive_response(d) for d in drives],
        message=f"Retrieved {len(drives)} drives.",
    )


@router.get(
    "/{drive_id}",
    response_model=StandardResponse[PlacementDriveResponse],
    summary="Get full placement drive details",
)
async def get_placement_drive_by_id(
    drive_id: int,
    tenant: Institution = Depends(require_active_tenant),
    _current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[PlacementDriveResponse]:
    service = PlacementDriveService(db)
    drive = await service.get_drive_by_id(drive_id, tenant.id)
    if not drive:
        raise NotFoundException("Placement drive not found.")
    return StandardResponse(
        success=True,
        data=_format_drive_response(drive),
    )


@router.put(
    "/{drive_id}",
    response_model=StandardResponse[PlacementDriveResponse],
    summary="Update placement drive specifications (TPO full authority)",
)
async def update_placement_drive(
    drive_id: int,
    payload: PlacementDriveUpdate,
    tenant: Institution = Depends(require_active_tenant),
    _current_user: User = Depends(
        require_roles(UserRole.SUPER_ADMIN, UserRole.INSTITUTION_ADMIN, UserRole.PLACEMENT_OFFICER)
    ),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[PlacementDriveResponse]:
    service = PlacementDriveService(db)
    updated = await service.update_drive(drive_id, tenant.id, payload)
    return StandardResponse(
        success=True,
        data=_format_drive_response(updated),
        message="Placement drive specifications updated successfully.",
    )


@router.post(
    "/{drive_id}/publish",
    response_model=StandardResponse[PlacementDriveResponse],
    summary="Publish drive to make opportunities visible to students",
)
async def publish_placement_drive(
    drive_id: int,
    tenant: Institution = Depends(require_active_tenant),
    _current_user: User = Depends(
        require_roles(UserRole.SUPER_ADMIN, UserRole.INSTITUTION_ADMIN, UserRole.PLACEMENT_OFFICER)
    ),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[PlacementDriveResponse]:
    service = PlacementDriveService(db)
    published = await service.transition_drive_status(drive_id, tenant.id, action="PUBLISH")
    return StandardResponse(
        success=True,
        data=_format_drive_response(published),
        message="Placement drive published successfully. Students can now view criteria and apply.",
    )


@router.post(
    "/{drive_id}/apply",
    response_model=StandardResponse[ApplicationResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Apply for a placement drive (convenience alias)",
)
async def apply_to_drive(
    drive_id: int,
    payload: ApplicationSubmitRequest,
    tenant: Institution = Depends(require_active_tenant),
    current_user: User = Depends(require_roles(UserRole.STUDENT)),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[ApplicationResponse]:
    from app.modules.applications.service import ApplicationService

    payload.drive_id = drive_id
    application = await ApplicationService.submit_application(
        db=db,
        student_user_id=current_user.id,
        institution_id=tenant.id,
        payload=payload,
    )
    return StandardResponse(
        success=True,
        data=application,
        message="Application submitted successfully",
    )


@router.post(
    "/{drive_id}/close-registration",
    response_model=StandardResponse[PlacementDriveResponse],
    summary="Close candidate registrations for this drive",
)
async def close_drive_registration(
    drive_id: int,
    tenant: Institution = Depends(require_active_tenant),
    _current_user: User = Depends(
        require_roles(UserRole.SUPER_ADMIN, UserRole.INSTITUTION_ADMIN, UserRole.PLACEMENT_OFFICER)
    ),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[PlacementDriveResponse]:
    service = PlacementDriveService(db)
    closed = await service.transition_drive_status(drive_id, tenant.id, action="CLOSE_REGISTRATION")
    return StandardResponse(
        success=True,
        data=_format_drive_response(closed),
        message="Registrations closed. Drive is ready for shortlisting and assessments.",
    )


@router.post(
    "/{drive_id}/reopen-registration",
    response_model=StandardResponse[PlacementDriveResponse],
    summary="Reopen candidate registrations for this drive",
)
async def reopen_drive_registration(
    drive_id: int,
    tenant: Institution = Depends(require_active_tenant),
    _current_user: User = Depends(
        require_roles(UserRole.SUPER_ADMIN, UserRole.INSTITUTION_ADMIN, UserRole.PLACEMENT_OFFICER)
    ),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[PlacementDriveResponse]:
    service = PlacementDriveService(db)
    reopened = await service.transition_drive_status(drive_id, tenant.id, action="REOPEN_REGISTRATION")
    return StandardResponse(
        success=True,
        data=_format_drive_response(reopened),
        message="Registrations reopened successfully.",
    )


@router.post(
    "/{drive_id}/cancel",
    response_model=StandardResponse[PlacementDriveResponse],
    summary="Cancel placement drive / process for a company",
)
async def cancel_placement_drive(
    drive_id: int,
    tenant: Institution = Depends(require_active_tenant),
    _current_user: User = Depends(
        require_roles(UserRole.SUPER_ADMIN, UserRole.INSTITUTION_ADMIN, UserRole.PLACEMENT_OFFICER)
    ),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[PlacementDriveResponse]:
    service = PlacementDriveService(db)
    cancelled = await service.transition_drive_status(drive_id, tenant.id, action="CANCEL")
    return StandardResponse(
        success=True,
        data=_format_drive_response(cancelled),
        message="Placement process for this company has been cancelled.",
    )


@router.post(
    "/{drive_id}/start-progress",
    response_model=StandardResponse[PlacementDriveResponse],
    summary="Move placement drive to In Progress (Rounds underway)",
)
async def start_drive_progress(
    drive_id: int,
    tenant: Institution = Depends(require_active_tenant),
    _current_user: User = Depends(
        require_roles(UserRole.SUPER_ADMIN, UserRole.INSTITUTION_ADMIN, UserRole.PLACEMENT_OFFICER)
    ),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[PlacementDriveResponse]:
    service = PlacementDriveService(db)
    started = await service.transition_drive_status(drive_id, tenant.id, action="START_PROGRESS")
    return StandardResponse(
        success=True,
        data=_format_drive_response(started),
        message="Placement drive is now In Progress. Rounds are underway.",
    )


@router.post(
    "/{drive_id}/transition",
    response_model=StandardResponse[PlacementDriveResponse],
    summary="Advance or modify placement drive lifecycle status",
)
async def transition_drive_lifecycle(
    drive_id: int,
    payload: DriveStatusTransitionRequest,
    tenant: Institution = Depends(require_active_tenant),
    _current_user: User = Depends(
        require_roles(UserRole.SUPER_ADMIN, UserRole.INSTITUTION_ADMIN, UserRole.PLACEMENT_OFFICER)
    ),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[PlacementDriveResponse]:
    service = PlacementDriveService(db)
    advanced = await service.transition_drive_status(
        drive_id=drive_id,
        institution_id=tenant.id,
        action=payload.action,
        reason=payload.reason,
    )
    return StandardResponse(
        success=True,
        data=_format_drive_response(advanced),
        message=f"Drive status transitioned to {advanced.status}.",
    )


@router.post(
    "/{drive_id}/recruiters",
    response_model=StandardResponse[DriveRecruiterResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Assign authorized recruiter to manage this placement drive",
)
async def assign_recruiter_to_drive(
    drive_id: int,
    payload: DriveRecruiterAssignmentRequest,
    tenant: Institution = Depends(require_active_tenant),
    _current_user: User = Depends(
        require_roles(UserRole.SUPER_ADMIN, UserRole.INSTITUTION_ADMIN, UserRole.PLACEMENT_OFFICER)
    ),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[DriveRecruiterResponse]:
    service = PlacementDriveService(db)
    assignment = await service.assign_recruiter(
        drive_id=drive_id,
        institution_id=tenant.id,
        payload=payload,
    )
    return StandardResponse(
        success=True,
        data=DriveRecruiterResponse(
            id=assignment.id,
            drive_id=assignment.drive_id,
            recruiter_user_id=assignment.recruiter_user_id,
            recruiter_name=assignment.recruiter.full_name if assignment.recruiter else "Recruiter",
            recruiter_email=assignment.recruiter.email if assignment.recruiter else "",
            can_score_rounds=assignment.can_score_rounds,
            can_issue_offers=assignment.can_issue_offers,
        ),
        message="Recruiter assigned to drive with authorized operational scopes.",
    )


@router.get(
    "/{drive_id}/recruiters",
    response_model=StandardResponse[List[DriveRecruiterResponse]],
    summary="List recruiters assigned to this placement drive",
)
async def list_drive_recruiters(
    drive_id: int,
    tenant: Institution = Depends(require_active_tenant),
    _current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[List[DriveRecruiterResponse]]:
    service = PlacementDriveService(db)
    drive = await service.get_drive_by_id(drive_id, tenant.id)
    if not drive:
        raise NotFoundException("Placement drive not found.")

    recruiters = [
        DriveRecruiterResponse(
            id=r.id,
            drive_id=r.drive_id,
            recruiter_user_id=r.recruiter_user_id,
            recruiter_name=r.recruiter.full_name if r.recruiter else "Recruiter",
            recruiter_email=r.recruiter.email if r.recruiter else "",
            can_score_rounds=r.can_score_rounds,
            can_issue_offers=r.can_issue_offers,
        )
        for r in (drive.recruiters or [])
    ]
    return StandardResponse(
        success=True,
        data=recruiters,
        message=f"Retrieved {len(recruiters)} assigned recruiters.",
    )


@router.post(
    "/{drive_id}/documents",
    response_model=StandardResponse[DriveDocumentResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Upload PDF document (JD brochure, bond agreement) for a placement drive",
)
async def upload_drive_document(
    drive_id: int,
    file: UploadFile = File(...),
    document_kind: str = Form("JD_BROCHURE"),  # JD_BROCHURE, BOND, OTHER
    title: Optional[str] = Form(None),
    tenant: Institution = Depends(require_active_tenant),
    current_user: User = Depends(
        require_roles(UserRole.SUPER_ADMIN, UserRole.INSTITUTION_ADMIN, UserRole.PLACEMENT_OFFICER)
    ),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[DriveDocumentResponse]:
    service = PlacementDriveService(db)
    content = await file.read()
    doc = await service.upload_drive_document(
        institution_id=tenant.id,
        drive_id=drive_id,
        uploaded_by_user_id=current_user.id,
        title=title or file.filename or "Drive Document",
        document_kind=document_kind,
        filename=file.filename or "document.pdf",
        file_bytes=content,
    )
    return StandardResponse(
        success=True,
        data=DriveDocumentResponse.model_validate(doc),
        message=f"Drive document '{doc.title}' uploaded successfully.",
    )


@router.get(
    "/{drive_id}/documents",
    response_model=StandardResponse[List[DriveDocumentResponse]],
    summary="List all documents associated with a placement drive",
)
async def list_drive_documents(
    drive_id: int,
    tenant: Institution = Depends(require_active_tenant),
    _current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[List[DriveDocumentResponse]]:
    service = PlacementDriveService(db)
    docs = await service.list_drive_documents(tenant.id, drive_id)
    return StandardResponse(
        success=True,
        data=[DriveDocumentResponse.model_validate(d) for d in docs],
    )


@router.get(
    "/{drive_id}/documents/{document_id}/download",
    summary="Download drive PDF document",
)
async def download_drive_document(
    drive_id: int,
    document_id: int,
    tenant: Institution = Depends(require_active_tenant),
    _current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    service = PlacementDriveService(db)
    doc = await service.get_drive_document(tenant.id, drive_id, document_id)
    storage = get_storage_provider()
    file_bytes = await storage.get_file_bytes(doc.file_path)
    return Response(
        content=file_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'inline; filename="{doc.file_name}"',
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.delete(
    "/{drive_id}/documents/{document_id}",
    response_model=StandardResponse[bool],
    summary="Delete drive PDF document",
)
async def delete_drive_document(
    drive_id: int,
    document_id: int,
    tenant: Institution = Depends(require_active_tenant),
    _current_user: User = Depends(
        require_roles(UserRole.SUPER_ADMIN, UserRole.INSTITUTION_ADMIN, UserRole.PLACEMENT_OFFICER)
    ),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[bool]:
    service = PlacementDriveService(db)
    success = await service.delete_drive_document(tenant.id, drive_id, document_id)
    return StandardResponse(
        success=True,
        data=success,
        message="Drive document deleted successfully.",
    )


@router.get(
    "/{drive_id}/applicants/export",
    summary="Export drive candidate roster to CSV with formula injection protection (TPO only)",
)
async def export_drive_applicants(
    drive_id: int,
    tenant: Institution = Depends(require_active_tenant),
    _current_user: User = Depends(
        require_roles(UserRole.SUPER_ADMIN, UserRole.INSTITUTION_ADMIN, UserRole.PLACEMENT_OFFICER)
    ),
    db: AsyncSession = Depends(get_db),
) -> Response:
    content, filename = await SpreadsheetService.export_drive_applicants_csv(db, drive_id, tenant.id)
    return Response(
        content=content,
        media_type="text/csv",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get(
    "/{drive_id}/resumes/zip",
    summary="Download ZIP archive of submitted candidate resumes formatted as ROLLNO_Name.pdf",
)
async def download_resumes_zip(
    drive_id: int,
    status_filter: Optional[str] = Query(None, alias="status"),
    tenant: Institution = Depends(require_active_tenant),
    _current_user: User = Depends(
        require_roles(UserRole.SUPER_ADMIN, UserRole.INSTITUTION_ADMIN, UserRole.PLACEMENT_OFFICER)
    ),
    db: AsyncSession = Depends(get_db),
) -> Response:
    zip_bytes, filename = await SpreadsheetService.export_drive_resumes_zip(
        db, drive_id, tenant.id, status_filter=status_filter
    )
    return Response(
        content=zip_bytes,
        media_type="application/zip",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.post(
    "/{drive_id}/sheet-upload/preview",
    response_model=StandardResponse[Dict[str, Any]],
    summary="Dry-run preview of company result spreadsheet (Shortlist, Round Results, Offers)",
)
async def preview_company_sheet_upload(
    drive_id: int,
    file: UploadFile = File(...),
    kind: str = Form("SHORTLIST"),  # SHORTLIST, ROUND_RESULT, SELECTION_OFFERS
    round_id: Optional[int] = Form(None),
    tenant: Institution = Depends(require_active_tenant),
    current_user: User = Depends(
        require_roles(UserRole.SUPER_ADMIN, UserRole.INSTITUTION_ADMIN, UserRole.PLACEMENT_OFFICER)
    ),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[Dict[str, Any]]:
    file_bytes = await file.read()
    result = await SpreadsheetService.process_company_sheet(
        db=db,
        institution_id=tenant.id,
        drive_id=drive_id,
        uploaded_by_user_id=current_user.id,
        file_bytes=file_bytes,
        filename=file.filename or "company_sheet.csv",
        kind=kind.upper(),
        round_id=round_id,
        dry_run=True,
    )
    return StandardResponse(
        success=True,
        data=result,
        message=f"Spreadsheet dry-run parsed: {result['summary']['valid_count']} valid rows, {result['summary']['error_count']} errors.",
    )


@router.post(
    "/{drive_id}/sheet-upload/commit",
    response_model=StandardResponse[Dict[str, Any]],
    summary="Commit validated company result spreadsheet to update candidate pipeline",
)
async def commit_company_sheet_upload(
    drive_id: int,
    file: UploadFile = File(...),
    kind: str = Form("SHORTLIST"),
    round_id: Optional[int] = Form(None),
    apply_valid_only: bool = Form(False),
    tenant: Institution = Depends(require_active_tenant),
    current_user: User = Depends(
        require_roles(UserRole.SUPER_ADMIN, UserRole.INSTITUTION_ADMIN, UserRole.PLACEMENT_OFFICER)
    ),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[Dict[str, Any]]:
    file_bytes = await file.read()
    result = await SpreadsheetService.process_company_sheet(
        db=db,
        institution_id=tenant.id,
        drive_id=drive_id,
        uploaded_by_user_id=current_user.id,
        file_bytes=file_bytes,
        filename=file.filename or "company_sheet.csv",
        kind=kind.upper(),
        round_id=round_id,
        dry_run=False,
        apply_valid_only=apply_valid_only,
    )
    return StandardResponse(
        success=True,
        data=result,
        message=f"Successfully applied {result['summary']['valid_count']} candidate updates from {kind} sheet.",
    )


@router.post(
    "/{drive_id}/upload-shortlist-sheet",
    response_model=StandardResponse[Dict[str, Any]],
    summary="Upload and process candidate shortlist spreadsheet for a placement drive",
)
async def upload_shortlist_sheet(
    drive_id: int,
    file: UploadFile = File(...),
    tenant: Institution = Depends(require_active_tenant),
    current_user: User = Depends(
        require_roles(UserRole.SUPER_ADMIN, UserRole.INSTITUTION_ADMIN, UserRole.PLACEMENT_OFFICER)
    ),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[Dict[str, Any]]:
    file_bytes = await file.read()
    result = await SpreadsheetService.process_company_sheet(
        db=db,
        institution_id=tenant.id,
        drive_id=drive_id,
        uploaded_by_user_id=current_user.id,
        file_bytes=file_bytes,
        filename=file.filename or "shortlist.xlsx",
        kind="SHORTLIST",
        dry_run=False,
        apply_valid_only=True,
    )

    # If Round 1 exists, propagate any passed & present candidates to Round 2
    first_r_stmt = select(RecruitmentRound).where(
        RecruitmentRound.drive_id == drive_id,
        RecruitmentRound.round_number == 1,
    )
    first_r = (await db.execute(first_r_stmt)).scalars().first()
    if first_r:
        from app.modules.rounds.service import RoundService
        await RoundService._propagate_passed_and_present_candidates_to_next_round(
            db=db,
            drive_id=drive_id,
            current_round_id=first_r.id,
            user_id=current_user.id,
        )
        await db.commit()

    return StandardResponse(
        success=True,
        data=result,
        message=f"Shortlist processed successfully: {result['summary']['valid_count']} candidates updated.",
    )


@router.post(
    "/{drive_id}/upload-round-results-sheet",
    response_model=StandardResponse[Dict[str, Any]],
    summary="Upload and process round results spreadsheet (scores, pass/fail) for a placement drive",
)
async def upload_round_results_sheet(
    drive_id: int,
    file: UploadFile = File(...),
    round_name: Optional[str] = Query(None),
    round_id: Optional[int] = Query(None),
    unlisted_action: Optional[str] = Query(None),
    tenant: Institution = Depends(require_active_tenant),
    current_user: User = Depends(
        require_roles(UserRole.SUPER_ADMIN, UserRole.INSTITUTION_ADMIN, UserRole.PLACEMENT_OFFICER)
    ),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[Dict[str, Any]]:
    target_round_id = round_id
    if not target_round_id:
        clean_name = (round_name or "").strip()
        if clean_name:
            r_stmt = select(RecruitmentRound).where(
                RecruitmentRound.drive_id == drive_id,
                func.lower(RecruitmentRound.name) == clean_name.lower(),
            )
            r_existing = (await db.execute(r_stmt)).scalars().first()
            if r_existing:
                target_round_id = r_existing.id
            else:
                max_order_stmt = select(func.max(RecruitmentRound.round_number)).where(
                    RecruitmentRound.drive_id == drive_id
                )
                max_order = (await db.execute(max_order_stmt)).scalar() or 0
                new_round = RecruitmentRound(
                    drive_id=drive_id,
                    name=clean_name,
                    round_number=max_order + 1,
                    round_type="TECHNICAL_INTERVIEW" if "tech" in clean_name.lower() else "ONLINE_TEST",
                    status="COMPLETED",
                    is_completed=True,
                )
                db.add(new_round)
                await db.flush()
                target_round_id = new_round.id
        else:
            first_r_stmt = select(RecruitmentRound).where(
                RecruitmentRound.drive_id == drive_id
            ).order_by(RecruitmentRound.round_number.asc())
            first_r = (await db.execute(first_r_stmt)).scalars().first()
            if first_r:
                target_round_id = first_r.id
            else:
                new_round = RecruitmentRound(
                    drive_id=drive_id,
                    name="Round 1 - Assessment",
                    round_number=1,
                    round_type="ONLINE_TEST",
                    status="COMPLETED",
                    is_completed=True,
                )
                db.add(new_round)
                await db.flush()
                target_round_id = new_round.id

    # Ensure drive status transitions to IN_PROGRESS
    drive = await db.get(PlacementDrive, drive_id)
    if drive and drive.status not in ["IN_PROGRESS", "COMPLETED"]:
        drive.status = "IN_PROGRESS"
        await db.flush()

    file_bytes = await file.read()
    result = await SpreadsheetService.process_company_sheet(
        db=db,
        institution_id=tenant.id,
        drive_id=drive_id,
        uploaded_by_user_id=current_user.id,
        file_bytes=file_bytes,
        filename=file.filename or "round_results.xlsx",
        kind="ROUND_RESULT",
        round_id=target_round_id,
        dry_run=False,
        apply_valid_only=True,
        unlisted_action=unlisted_action,
    )

    # Propagate any passed & present candidates to the next sequential round
    if target_round_id:
        from app.modules.rounds.service import RoundService
        await RoundService._propagate_passed_and_present_candidates_to_next_round(
            db=db,
            drive_id=drive_id,
            current_round_id=target_round_id,
            user_id=current_user.id,
        )
        await db.commit()

    return StandardResponse(
        success=True,
        data=result,
        message=f"Round results processed successfully: {result['summary']['valid_count']} candidates updated.",
    )