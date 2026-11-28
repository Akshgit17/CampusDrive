from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, File, Form, Query, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BadRequestException, ForbiddenException, NotFoundException
from app.core.permissions import UserRole
from app.core.storage import get_storage_provider
from app.database.session import get_db
from app.modules.auth.dependencies import get_current_user, require_roles
from app.modules.auth.models import User
from app.modules.institutions.dependencies import require_active_tenant
from app.modules.institutions.models import Institution
from app.modules.students.importer import UniversalStudentImporter
from app.modules.students.models import StudentDocument, StudentProfile
from app.modules.students.schemas import (
    AcademicRecordResponse,
    AcademicRecordUpdate,
    AcademicVerificationRequest,
    BulkImportResponse,
    ChangeRequestReviewAction,
    ProfileChangeRequestCreate,
    ProfileChangeRequestResponse,
    SemesterResultResponse,
    StudentAcademicDetailsUpdate,
    StudentDocumentResponse,
    StudentProfileCreate,
    StudentProfileResponse,
    StudentProfileUpdate,
    StudentVerificationReview,
)
from app.modules.students.service import StudentService
from app.shared.serializers import StandardResponse

router = APIRouter(prefix="/students", tags=["Students & Academic Records"])


def _format_student_response(student: StudentProfile, service: StudentService) -> StudentProfileResponse:
    has_default_resume = any(d.is_default_resume for d in (student.documents or []))
    strength = service.calculate_profile_strength(student, student.academic_record, has_default_resume)

    academic_resp = None
    if student.academic_record:
        sem_resps = []
        if "semester_results" in student.academic_record.__dict__ and student.academic_record.semester_results:
            sem_resps = [
                SemesterResultResponse(
                    id=s.id,
                    semester_number=s.semester_number,
                    sgpa=float(s.sgpa),
                    cgpa_until_semester=float(s.cgpa_until_semester) if s.cgpa_until_semester is not None else None,
                    credits_registered=s.credits_registered,
                    credits_earned=s.credits_earned,
                    backlogs_in_semester=s.backlogs_in_semester,
                    cleared_backlogs=getattr(s, "cleared_backlogs", 0),
                    marksheet_document_id=getattr(s, "marksheet_document_id", None),
                )
                for s in sorted(student.academic_record.semester_results, key=lambda x: x.semester_number)
            ]
        academic_resp = AcademicRecordResponse(
            id=student.academic_record.id,
            current_cgpa=float(student.academic_record.current_cgpa),
            tenth_percentage=float(student.academic_record.tenth_percentage),
            twelfth_percentage=float(student.academic_record.twelfth_percentage) if student.academic_record.twelfth_percentage is not None else None,
            diploma_percentage=float(student.academic_record.diploma_percentage) if student.academic_record.diploma_percentage is not None else None,
            active_backlogs=student.academic_record.active_backlogs,
            historical_backlogs=student.academic_record.historical_backlogs,
            is_locked_for_editing=student.academic_record.is_locked_for_editing,
            semester_results=sem_resps,
        )

    doc_resps = []
    if "documents" in student.__dict__ and student.documents:
        doc_resps = [
            StudentDocumentResponse(
                id=d.id,
                document_type=d.document_type,
                title=d.title,
                file_path=d.file_path,
                file_size_bytes=d.file_size_bytes,
                mime_type=d.mime_type,
                is_default_resume=d.is_default_resume,
                is_verified=d.is_verified,
                created_at=d.created_at,
            )
            for d in student.documents
        ]

    tenth_pct = float(student.tenth_percentage) if (student.tenth_percentage is not None and float(student.tenth_percentage) > 0) else (float(student.academic_record.tenth_percentage) if student.academic_record and student.academic_record.tenth_percentage is not None and float(student.academic_record.tenth_percentage) > 0 else None)
    twelfth_pct = float(student.twelfth_percentage) if (student.twelfth_percentage is not None and float(student.twelfth_percentage) > 0) else (float(student.academic_record.twelfth_percentage) if student.academic_record and student.academic_record.twelfth_percentage is not None and float(student.academic_record.twelfth_percentage) > 0 else None)
    cgpa_val = float(student.cgpa) if (student.cgpa is not None and float(student.cgpa) > 0) else (float(student.academic_record.current_cgpa) if student.academic_record and student.academic_record.current_cgpa is not None and float(student.academic_record.current_cgpa) > 0 else None)
    college_pct = float(student.college_percentage) if student.college_percentage is not None else None
    act_backlogs = student.active_backlogs if student.active_backlogs is not None else (student.academic_record.active_backlogs if student.academic_record else 0)
    dead_backlogs = student.dead_backlogs if student.dead_backlogs is not None else 0
    v_status = student.verification_status or ("VERIFIED" if student.is_verified else "DRAFT")
    p_status = student.placement_status or "UNPLACED"

    return StudentProfileResponse(
        id=student.id,
        user_id=student.user_id,
        institution_id=student.institution_id,
        department_id=student.department_id,
        batch_id=student.batch_id,
        roll_number=student.roll_number,
        full_name=student.user.full_name if student.user else "",
        email=student.user.email if student.user else "",
        phone_number=student.user.phone_number if student.user else None,
        gender=student.gender,
        date_of_birth=student.date_of_birth,
        category=student.category,
        skills=student.skills or [],
        linkedin_url=student.linkedin_url,
        github_url=student.github_url,
        portfolio_url=student.portfolio_url,
        is_opted_out=student.is_opted_out,
        opt_out_reason=student.opt_out_reason,
        is_verified=student.is_verified,
        verified_at=student.verified_at,
        tenth_percentage=tenth_pct,
        tenth_board=student.tenth_board,
        tenth_school_name=student.tenth_school_name,
        tenth_roll_number=student.tenth_roll_number,
        tenth_passing_year=student.tenth_passing_year,
        twelfth_percentage=twelfth_pct,
        twelfth_board=student.twelfth_board,
        twelfth_school_name=student.twelfth_school_name,
        twelfth_stream=student.twelfth_stream,
        twelfth_roll_number=student.twelfth_roll_number,
        twelfth_passing_year=student.twelfth_passing_year,
        degree_name=student.degree_name,
        current_semester=student.current_semester or 6,
        cgpa=cgpa_val,
        college_percentage=college_pct,
        active_backlogs=act_backlogs,
        dead_backlogs=dead_backlogs,
        verification_status=v_status,
        verification_notes=student.verification_notes,
        placement_status=p_status,
        department_name=student.department.name if student.department else None,
        batch_name=student.batch.batch_name if student.batch else None,
        academic_record=academic_resp,
        documents=doc_resps,
        profile_strength_percent=strength,
        created_at=student.created_at,
    )


@router.get(
    "",
    response_model=StandardResponse[List[StudentProfileResponse]],
    summary="List and filter students across current tenant",
)
async def list_students(
    department_id: Optional[int] = Query(None),
    batch_id: Optional[int] = Query(None),
    is_verified: Optional[bool] = Query(None),
    search: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    tenant: Institution = Depends(require_active_tenant),
    db: AsyncSession = Depends(get_db),
    _current_user: User = Depends(get_current_user),
) -> StandardResponse[List[StudentProfileResponse]]:
    service = StudentService(db)
    students, total_count = await service.list_students(
        institution_id=tenant.id,
        department_id=department_id,
        batch_id=batch_id,
        is_verified=is_verified,
        search=search,
        page=page,
        page_size=page_size,
    )
    data = [_format_student_response(s, service) for s in students]
    return StandardResponse(
        success=True,
        data=data,
        message=f"Retrieved {len(data)} of {total_count} students.",
    )


@router.get(
    "/me/profile",
    response_model=StandardResponse[StudentProfileResponse],
    summary="View authenticated student profile",
)
async def get_my_profile(
    tenant: Institution = Depends(require_active_tenant),
    current_user: User = Depends(require_roles(UserRole.STUDENT)),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[StudentProfileResponse]:
    service = StudentService(db)
    student = await service.get_student_by_user_id(current_user.id)
    if not student:
        raise NotFoundException("Student profile has not been created yet.", code="PROFILE_NOT_FOUND")
    return StandardResponse(
        success=True,
        data=_format_student_response(student, service),
    )


@router.put(
    "/me/profile",
    response_model=StandardResponse[StudentProfileResponse],
    summary="Update personal and professional details",
)
async def update_my_profile(
    payload: StudentProfileUpdate,
    tenant: Institution = Depends(require_active_tenant),
    current_user: User = Depends(require_roles(UserRole.STUDENT)),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[StudentProfileResponse]:
    service = StudentService(db)
    student = await service.get_student_by_user_id(current_user.id)
    if not student:
        raise NotFoundException("Student profile not found.")
    updated = await service.update_student_profile(student.id, tenant.id, payload)
    return StandardResponse(
        success=True,
        data=_format_student_response(updated, service),
        message="Profile details updated successfully.",
    )


@router.put(
    "/me/academics",
    response_model=StandardResponse[AcademicRecordResponse],
    summary="Direct update to academic record (disabled once marks are locked)",
)
async def update_my_academic_record(
    payload: AcademicRecordUpdate,
    tenant: Institution = Depends(require_active_tenant),
    current_user: User = Depends(require_roles(UserRole.STUDENT)),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[AcademicRecordResponse]:
    service = StudentService(db)
    student = await service.get_student_by_user_id(current_user.id)
    if not student:
        raise NotFoundException("Student profile not found.")
    academics = await service.update_academic_record(student.id, tenant.id, payload)
    sem_resps = []
    if "semester_results" in academics.__dict__ and academics.semester_results:
        sem_resps = [SemesterResultResponse.model_validate(s) for s in academics.semester_results]

    acad_resp = AcademicRecordResponse(
        id=academics.id,
        current_cgpa=float(academics.current_cgpa),
        cgpa=getattr(academics, "cgpa", float(academics.current_cgpa)),
        tenth_percentage=float(academics.tenth_percentage),
        tenth_board=getattr(academics, "tenth_board", None),
        tenth_passing_year=getattr(academics, "tenth_passing_year", None),
        twelfth_percentage=float(academics.twelfth_percentage) if academics.twelfth_percentage is not None else None,
        twelfth_board=getattr(academics, "twelfth_board", None),
        twelfth_passing_year=getattr(academics, "twelfth_passing_year", None),
        diploma_percentage=float(academics.diploma_percentage) if academics.diploma_percentage is not None else None,
        college_percentage=getattr(academics, "college_percentage", None),
        active_backlogs=academics.active_backlogs,
        historical_backlogs=academics.historical_backlogs,
        is_locked_for_editing=academics.is_locked_for_editing,
        semester_results=sem_resps,
    )
    return StandardResponse(
        success=True,
        data=acad_resp,
        message="Academic record updated.",
    )


@router.post(
    "/me/change-requests",
    response_model=StandardResponse[ProfileChangeRequestResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Submit change request for locked academic marks",
)
async def submit_profile_change_request(
    payload: ProfileChangeRequestCreate,
    tenant: Institution = Depends(require_active_tenant),
    current_user: User = Depends(require_roles(UserRole.STUDENT)),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[ProfileChangeRequestResponse]:
    service = StudentService(db)
    student = await service.get_student_by_user_id(current_user.id)
    if not student:
        raise NotFoundException("Student profile not found.")
    req = await service.submit_change_request(student.id, tenant.id, payload)
    return StandardResponse(
        success=True,
        data=ProfileChangeRequestResponse.model_validate(req),
        message="Change request submitted for faculty coordinator review.",
    )


@router.get(
    "/me",
    response_model=StandardResponse[StudentProfileResponse],
    summary="Get profile of logged-in student",
)
async def get_my_profile(
    tenant: Institution = Depends(require_active_tenant),
    current_user: User = Depends(require_roles(UserRole.STUDENT)),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[StudentProfileResponse]:
    service = StudentService(db)
    student = await service.get_student_by_user_id(current_user.id)
    if not student:
        raise NotFoundException("Student profile not found.")
    return StandardResponse(
        success=True,
        data=_format_student_response(student, service),
    )


@router.post(
    "/me/documents",
    response_model=StandardResponse[StudentDocumentResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Upload student document (Marksheet or Resume)",
)
async def upload_student_document(
    file: UploadFile = File(...),
    document_type: str = Form(...),
    title: str = Form("Document"),
    is_default: bool = Form(False),
    tenant: Institution = Depends(require_active_tenant),
    current_user: User = Depends(require_roles(UserRole.STUDENT)),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[StudentDocumentResponse]:
    service = StudentService(db)
    student = await service.get_student_by_user_id(current_user.id)
    if not student:
        raise NotFoundException("Student profile not found.")

    doc_type_upper = document_type.strip().upper()
    valid_types = {
        "TENTH_MARKSHEET",
        "TWELFTH_MARKSHEET",
        "COLLEGE_MARKSHEET",
        "RESUME",
        "OTHER",
        "SEM_1_MARKSHEET",
        "SEM_2_MARKSHEET",
        "SEM_3_MARKSHEET",
        "SEM_4_MARKSHEET",
        "SEM_5_MARKSHEET",
        "SEM_6_MARKSHEET",
        "SEM_7_MARKSHEET",
        "SEM_8_MARKSHEET",
    }
    if doc_type_upper not in valid_types:
        raise BadRequestException(f"Invalid document type. Allowed types: {', '.join(valid_types)}")

    ext = file.filename.lower()
    if doc_type_upper == "RESUME":
        if not ext.endswith((".pdf", ".doc", ".docx")):
            raise BadRequestException("Only PDF and Word documents are permitted for resume uploads.")
    else:
        if not ext.endswith((".pdf", ".png", ".jpg", ".jpeg")):
            raise BadRequestException("Only PDF, PNG, and JPG files are permitted for marksheet uploads.")

    content = await file.read()
    storage = get_storage_provider()
    rel_path = await storage.save_file(content, file.filename, subfolder=f"student_docs/{tenant.id}/{student.roll_number}")

    doc = await service.upload_document(
        student_id=student.id,
        institution_id=tenant.id,
        document_type=doc_type_upper,
        title=title,
        file_path=rel_path,
        file_size_bytes=len(content),
        mime_type=file.content_type or "application/octet-stream",
        is_default_resume=is_default,
    )
    return StandardResponse(
        success=True,
        data=StudentDocumentResponse.model_validate(doc),
        message=f"{doc_type_upper} uploaded successfully.",
    )


@router.post(
    "/me/submit-for-verification",
    response_model=StandardResponse[StudentProfileResponse],
    summary="Submit student profile and marksheets for verification",
)
async def submit_my_profile_for_verification(
    tenant: Institution = Depends(require_active_tenant),
    current_user: User = Depends(require_roles(UserRole.STUDENT)),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[StudentProfileResponse]:
    service = StudentService(db)
    student = await service.get_student_by_user_id(current_user.id)
    if not student:
        raise NotFoundException("Student profile not found.")
    submitted = await service.submit_for_verification(student.id, tenant.id)
    return StandardResponse(
        success=True,
        data=_format_student_response(submitted, service),
        message="Profile and marksheets submitted for TPO / Faculty Coordinator verification.",
    )


@router.post(
    "/{student_id}/review-verification",
    response_model=StandardResponse[StudentProfileResponse],
    summary="Review student verification (Approve or Request Changes)",
)
async def review_student_verification(
    student_id: int,
    payload: StudentVerificationReview,
    tenant: Institution = Depends(require_active_tenant),
    current_user: User = Depends(
        require_roles(
            UserRole.SUPER_ADMIN,
            UserRole.INSTITUTION_ADMIN,
            UserRole.PLACEMENT_OFFICER,
            UserRole.FACULTY_COORDINATOR,
        )
    ),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[StudentProfileResponse]:
    service = StudentService(db)
    reviewed = await service.review_student_verification(
        student_id=student_id,
        institution_id=tenant.id,
        verifier_user=current_user,
        decision=payload.decision,
        notes=payload.notes,
    )
    return StandardResponse(
        success=True,
        data=_format_student_response(reviewed, service),
        message=f"Student verification status updated to '{payload.decision}'.",
    )


@router.post(
    "/me/resumes",
    response_model=StandardResponse[StudentDocumentResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Upload resume PDF document",
)
async def upload_resume(
    file: UploadFile = File(...),
    title: str = Form("Default Resume"),
    is_default: bool = Form(True),
    tenant: Institution = Depends(require_active_tenant),
    current_user: User = Depends(require_roles(UserRole.STUDENT)),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[StudentDocumentResponse]:
    service = StudentService(db)
    student = await service.get_student_by_user_id(current_user.id)
    if not student:
        raise NotFoundException("Student profile not found.")

    if not file.filename.lower().endswith((".pdf", ".doc", ".docx")):
        raise BadRequestException("Only PDF and Word documents are permitted for resume uploads.")

    content = await file.read()
    storage = get_storage_provider()
    rel_path = await storage.save_file(content, file.filename, subfolder=f"resumes/{tenant.id}")

    doc = await service.upload_document(
        student_id=student.id,
        institution_id=tenant.id,
        document_type="RESUME",
        title=title,
        file_path=rel_path,
        file_size_bytes=len(content),
        mime_type=file.content_type or "application/pdf",
        is_default_resume=is_default,
    )
    return StandardResponse(
        success=True,
        data=StudentDocumentResponse.model_validate(doc),
        message="Resume uploaded successfully.",
    )


@router.put(
    "/me/resumes/{document_id}/default",
    response_model=StandardResponse[StudentDocumentResponse],
    summary="Set primary default resume",
)
async def set_default_resume(
    document_id: int,
    tenant: Institution = Depends(require_active_tenant),
    current_user: User = Depends(require_roles(UserRole.STUDENT)),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[StudentDocumentResponse]:
    service = StudentService(db)
    student = await service.get_student_by_user_id(current_user.id)
    if not student:
        raise NotFoundException("Student profile not found.")
    doc = await service.set_default_resume(student.id, tenant.id, document_id)
    return StandardResponse(
        success=True,
        data=StudentDocumentResponse.model_validate(doc),
        message="Default resume updated.",
    )


@router.get(
    "/me/resumes",
    response_model=StandardResponse[List[StudentDocumentResponse]],
    summary="List all uploaded resume documents for logged-in student",
)
async def get_my_resumes(
    tenant: Institution = Depends(require_active_tenant),
    current_user: User = Depends(require_roles(UserRole.STUDENT)),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[List[StudentDocumentResponse]]:
    service = StudentService(db)
    student = await service.get_student_by_user_id(current_user.id)
    if not student:
        raise NotFoundException("Student profile not found.")
    docs = await service.list_resumes(student.id, tenant.id)
    return StandardResponse(
        success=True,
        data=[StudentDocumentResponse.model_validate(d) for d in docs],
    )


@router.get(
    "/documents/{document_id}/download",
    summary="Download or view student marksheet or resume document",
)
async def download_student_document(
    document_id: int,
    tenant: Institution = Depends(require_active_tenant),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from fastapi import Response
    from sqlalchemy import select
    service = StudentService(db)
    doc_res = await db.execute(
        select(StudentDocument).where(
            StudentDocument.id == document_id,
            StudentDocument.institution_id == tenant.id,
        )
    )
    doc = doc_res.scalar_one_or_none()
    if not doc:
        raise NotFoundException("Document not found.")

    if current_user.role in [UserRole.STUDENT.value, "STUDENT"]:
        student = await service.get_student_by_user_id(current_user.id)
        if not student or student.id != doc.student_id:
            raise ForbiddenException("Access denied. You can only view your own documents.")

    storage = get_storage_provider()
    try:
        content = await storage.get_file_bytes(doc.file_path)
    except Exception:
        content = b"%PDF-1.4 Mock Document Content"

    safe_title = doc.title or "document.pdf"
    return Response(
        content=content,
        media_type=doc.mime_type or "application/pdf",
        headers={
            "Content-Disposition": f'inline; filename="{safe_title}"'
        },
    )


@router.delete(
    "/me/documents/{document_id}",
    response_model=StandardResponse[Dict[str, str]],
    summary="Delete an uploaded student document or resume",
)
async def delete_my_document(
    document_id: int,
    tenant: Institution = Depends(require_active_tenant),
    current_user: User = Depends(require_roles(UserRole.STUDENT)),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[Dict[str, str]]:
    service = StudentService(db)
    profile = await service.get_student_by_user_id(current_user.id)
    if not profile:
        raise NotFoundException("Student profile not found.")

    await service.delete_document(
        student_id=profile.id,
        institution_id=tenant.id,
        document_id=document_id,
    )
    return StandardResponse(
        data={"message": "Document deleted successfully."},
        message="Document deleted successfully.",
    )


@router.put(
    "/me/academic-details",
    response_model=StandardResponse[StudentProfileResponse],
    summary="Update academic marks and backlogs (syncs profile and record)",
)
async def update_my_academic_details(
    payload: StudentAcademicDetailsUpdate,
    tenant: Institution = Depends(require_active_tenant),
    current_user: User = Depends(require_roles(UserRole.STUDENT)),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[StudentProfileResponse]:
    service = StudentService(db)
    student = await service.get_student_by_user_id(current_user.id)
    if not student:
        raise NotFoundException("Student profile not found.")
    updated = await service.update_academic_details(student.id, tenant.id, payload)
    return StandardResponse(
        success=True,
        data=_format_student_response(updated, service),
        message="Academic details updated successfully.",
    )


@router.get(
    "/verification/queue",
    response_model=StandardResponse[List[StudentProfileResponse]],
    summary="Get verification queue for faculty coordinators and placement officers",
)
async def get_verification_queue(
    department_id: Optional[int] = Query(None),
    tenant: Institution = Depends(require_active_tenant),
    current_user: User = Depends(
        require_roles(
            UserRole.SUPER_ADMIN,
            UserRole.INSTITUTION_ADMIN,
            UserRole.PLACEMENT_OFFICER,
            UserRole.FACULTY_COORDINATOR,
        )
    ),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[List[StudentProfileResponse]]:
    service = StudentService(db)
    students = await service.get_verification_queue(tenant.id, department_id)
    data = [_format_student_response(s, service) for s in students]
    return StandardResponse(
        success=True,
        data=data,
        message=f"{len(data)} profiles awaiting verification.",
    )


@router.post(
    "/verify-academics",
    response_model=StandardResponse[StudentProfileResponse],
    summary="Verify student academic marks and lock them",
)
async def verify_student_academics(
    payload: AcademicVerificationRequest,
    tenant: Institution = Depends(require_active_tenant),
    current_user: User = Depends(
        require_roles(
            UserRole.SUPER_ADMIN,
            UserRole.INSTITUTION_ADMIN,
            UserRole.PLACEMENT_OFFICER,
            UserRole.FACULTY_COORDINATOR,
        )
    ),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[StudentProfileResponse]:
    service = StudentService(db)
    verified_student = await service.verify_academics(
        student_id=payload.student_id,
        institution_id=tenant.id,
        verifier_user=current_user,
        action=payload.action,
        notes=payload.notes,
    )
    return StandardResponse(
        success=True,
        data=_format_student_response(verified_student, service),
        message="Student academic record verification state updated.",
    )


@router.post(
    "/change-requests/{request_id}/review",
    response_model=StandardResponse[ProfileChangeRequestResponse],
    summary="Review student profile change request",
)
async def review_profile_change_request(
    request_id: int,
    payload: ChangeRequestReviewAction,
    tenant: Institution = Depends(require_active_tenant),
    current_user: User = Depends(
        require_roles(
            UserRole.SUPER_ADMIN,
            UserRole.INSTITUTION_ADMIN,
            UserRole.PLACEMENT_OFFICER,
            UserRole.FACULTY_COORDINATOR,
        )
    ),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[ProfileChangeRequestResponse]:
    service = StudentService(db)
    req = await service.review_change_request(
        request_id=request_id,
        institution_id=tenant.id,
        reviewer_id=current_user.id,
        action=payload.action,
        notes=payload.review_notes,
    )
    return StandardResponse(
        success=True,
        data=ProfileChangeRequestResponse.model_validate(req),
        message=f"Change request {req.status.lower()} successfully.",
    )


@router.post(
    "/bulk-import",
    response_model=StandardResponse[BulkImportResponse],
    summary="Universal CSV/Excel Student Import Wizard (dry-run & commit)",
)
async def bulk_import_students(
    file: UploadFile = File(...),
    dry_run: bool = Query(True, description="When true, pre-validates and previews without committing records"),
    tenant: Institution = Depends(require_active_tenant),
    _current_user: User = Depends(
        require_roles(UserRole.SUPER_ADMIN, UserRole.INSTITUTION_ADMIN, UserRole.PLACEMENT_OFFICER)
    ),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[BulkImportResponse]:
    content_bytes = await file.read()
    try:
        content_str = content_bytes.decode("utf-8")
    except UnicodeDecodeError:
        content_str = content_bytes.decode("latin-1")

    importer = UniversalStudentImporter(db, tenant.id)
    result = await importer.parse_and_import(content_str, dry_run=dry_run)

    return StandardResponse(
        success=result.error_rows_count == 0,
        data=result,
        message=f"Import dry-run complete: {result.valid_rows_count} valid, {result.error_rows_count} errors."
        if dry_run
        else f"Import complete: {result.imported_count} students provisioned.",
    )


@router.get(
    "/{student_id}",
    response_model=StandardResponse[StudentProfileResponse],
    summary="Get detailed 360° student profile",
)
async def get_student_by_id(
    student_id: int,
    tenant: Institution = Depends(require_active_tenant),
    db: AsyncSession = Depends(get_db),
    _current_user: User = Depends(get_current_user),
) -> StandardResponse[StudentProfileResponse]:
    service = StudentService(db)
    student = await service.get_student_by_id(student_id, tenant.id)
    if not student:
        raise NotFoundException("Student profile not found.")
    return StandardResponse(
        success=True,
        data=_format_student_response(student, service),
    )