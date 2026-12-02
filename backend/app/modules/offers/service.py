import os
from datetime import date, datetime, timezone
from typing import List, Optional
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import (
    BadRequestException,
    ConflictException,
    ForbiddenException,
    NotFoundException,
)
from app.core.permissions import UserRole
from app.core.storage import get_storage_provider
from app.modules.applications.models import Application, ApplicationStageHistory
from app.modules.auth.models import User
from app.modules.companies.models import Company
from app.modules.drives.models import DriveRecruiter, JobPosition, PlacementDrive
from app.modules.offers.models import (
    JoiningRecord,
    Offer,
    OfferDocument,
    OfferPackageComponent,
)
from app.modules.offers.schemas import (
    JoiningRecordResponse,
    JoiningStatusUpdateRequest,
    JoiningTrackerItemResponse,
    OfferAcceptRequest,
    OfferCreate,
    OfferDeclineRequest,
    OfferDocumentResponse,
    OfferPackageComponentResponse,
    OfferResponse,
    OfferRevokeRequest,
    OfferUpdate,
)
from app.modules.policies.models import StudentPlacementStatus
from app.modules.policies.service import PolicyService
from app.modules.students.models import StudentProfile


async def verify_recruiter_drive_access(
    db: AsyncSession, drive_id: int, user: User
) -> None:
    if user.role == UserRole.RECRUITER or str(user.role) == "RECRUITER":
        assignment = await db.scalar(
            select(DriveRecruiter).where(
                DriveRecruiter.drive_id == drive_id,
                DriveRecruiter.recruiter_user_id == user.id,
            )
        )
        if not assignment:
            raise ForbiddenException(
                "You are not assigned to manage this placement drive"
            )


def _build_offer_response(offer: Offer) -> OfferResponse:
    student = offer.student if offer.student else None
    st_user = student.user if student else None
    dept = student.department if student else None
    drive = offer.drive if offer.drive else None
    company = drive.company if drive else None
    position = offer.job_position if offer.job_position else None

    components = [
        OfferPackageComponentResponse(
            id=c.id,
            component_name=c.component_name,
            amount=float(c.amount),
            is_fixed=c.is_fixed,
        )
        for c in (offer.package_components or [])
    ]

    docs = [
        OfferDocumentResponse(
            id=d.id,
            offer_id=d.offer_id,
            document_type=d.document_type,
            file_path=d.file_path,
            file_name=d.file_name,
            file_size_bytes=d.file_size_bytes,
            mime_type=d.mime_type,
            is_verified=d.is_verified,
            verified_by_user_id=d.verified_by_user_id,
            verified_by_name=d.verified_by.full_name if d.verified_by else None,
            verified_at=d.verified_at,
            created_at=d.created_at,
        )
        for d in (offer.documents or [])
    ]

    joining_resp = None
    if offer.joining_record:
        jr = offer.joining_record
        joining_resp = JoiningRecordResponse(
            id=jr.id,
            offer_id=jr.offer_id,
            status=jr.status,
            actual_joining_date=jr.actual_joining_date,
            confirmation_notes=jr.confirmation_notes,
            updated_at=jr.updated_at,
        )

    company_name = (
        (company.trade_name or company.legal_name) if company else "Unknown Company"
    )

    return OfferResponse(
        id=offer.id,
        drive_id=offer.drive_id,
        drive_title=drive.title if drive else "Unknown Drive",
        company_name=company_name,
        job_position_id=offer.job_position_id,
        role_title=position.role_title if position else "N/A",
        student_id=offer.student_id,
        student_name=st_user.full_name if st_user else "Unknown Student",
        roll_number=student.roll_number if student else "N/A",
        department_name=dept.name if dept else None,
        total_ctc=float(offer.total_ctc),
        offer_status=offer.offer_status,
        issued_at=offer.issued_at,
        decision_deadline=offer.decision_deadline,
        student_decision_at=offer.student_decision_at,
        student_decision_notes=offer.student_decision_notes,
        expected_joining_date=offer.expected_joining_date,
        revocation_reason=offer.revocation_reason,
        package_components=components,
        documents=docs,
        joining_record=joining_resp,
        created_at=offer.created_at,
    )


# ---------------------------------------------------------------------------
# Offer Management
# ---------------------------------------------------------------------------
async def issue_offer(
    db: AsyncSession,
    institution_id: int,
    drive_id: int,
    offer_in: OfferCreate,
    current_user: User,
) -> OfferResponse:
    drive = await db.scalar(
        select(PlacementDrive).where(
            PlacementDrive.id == drive_id,
            PlacementDrive.institution_id == institution_id,
        )
    )
    if not drive:
        raise NotFoundException("Placement drive not found")

    await verify_recruiter_drive_access(db, drive.id, current_user)

    position = await db.scalar(
        select(JobPosition).where(
            JobPosition.id == offer_in.job_position_id,
            JobPosition.drive_id == drive.id,
        )
    )
    if not position:
        raise NotFoundException("Job position not found for this drive")

    student = await db.scalar(
        select(StudentProfile).where(
            StudentProfile.id == offer_in.student_id,
            StudentProfile.institution_id == institution_id,
        )
    )
    if not student:
        raise NotFoundException("Student profile not found")

    # Prevent duplicate offer for same drive and student
    existing_offer = await db.scalar(
        select(Offer).where(
            Offer.drive_id == drive.id,
            Offer.student_id == student.id,
        )
    )
    if existing_offer:
        raise ConflictException(
            "An offer has already been issued to this student for this placement drive"
        )

    # Check student application
    app = await db.scalar(
        select(Application).where(
            Application.drive_id == drive.id,
            Application.student_id == student.id,
        )
    )
    if not app:
        raise BadRequestException(
            "Candidate does not have an active application for this placement drive"
        )

    offer = Offer(
        drive_id=drive.id,
        job_position_id=position.id,
        student_id=student.id,
        institution_id=institution_id,
        total_ctc=offer_in.total_ctc,
        offer_status=offer_in.offer_status,
        decision_deadline=offer_in.decision_deadline,
        expected_joining_date=offer_in.expected_joining_date,
        created_by_user_id=current_user.id,
    )
    db.add(offer)
    await db.flush()

    if offer_in.package_components:
        for comp in offer_in.package_components:
            db.add(
                OfferPackageComponent(
                    offer_id=offer.id,
                    component_name=comp.component_name.strip(),
                    amount=comp.amount,
                    is_fixed=comp.is_fixed,
                )
            )

    if offer_in.offer_status == "ISSUED":
        prev_stage = app.status
        app.status = "OFFER_ISSUED"
        db.add(
            ApplicationStageHistory(
                application_id=app.id,
                from_stage=prev_stage,
                to_stage="OFFER_ISSUED",
                changed_by_user_id=current_user.id,
                notes="Official employment offer issued",
            )
        )

    await db.commit()

    loaded = await db.scalar(
        select(Offer)
        .where(Offer.id == offer.id)
        .options(
            selectinload(Offer.drive).selectinload(PlacementDrive.company),
            selectinload(Offer.job_position),
            selectinload(Offer.student).selectinload(StudentProfile.user),
            selectinload(Offer.student).selectinload(StudentProfile.department),
            selectinload(Offer.package_components),
            selectinload(Offer.documents).selectinload(OfferDocument.verified_by),
            selectinload(Offer.joining_record),
        )
    )
    return _build_offer_response(loaded)


async def get_offer(
    db: AsyncSession,
    institution_id: int,
    offer_id: int,
    current_user: User,
) -> OfferResponse:
    offer = await db.scalar(
        select(Offer)
        .where(
            Offer.id == offer_id,
            Offer.institution_id == institution_id,
        )
        .options(
            selectinload(Offer.drive).selectinload(PlacementDrive.company),
            selectinload(Offer.job_position),
            selectinload(Offer.student).selectinload(StudentProfile.user),
            selectinload(Offer.student).selectinload(StudentProfile.department),
            selectinload(Offer.package_components),
            selectinload(Offer.documents).selectinload(OfferDocument.verified_by),
            selectinload(Offer.joining_record),
        )
    )
    if not offer:
        raise NotFoundException("Offer not found")

    if current_user.role == UserRole.STUDENT or str(current_user.role) == "STUDENT":
        if offer.student.user_id != current_user.id:
            raise ForbiddenException("You can only access your own offer")
    elif current_user.role == UserRole.RECRUITER or str(current_user.role) == "RECRUITER":
        await verify_recruiter_drive_access(db, offer.drive_id, current_user)

    return _build_offer_response(offer)


async def list_offers(
    db: AsyncSession,
    institution_id: int,
    current_user: User,
    drive_id: Optional[int] = None,
    student_id: Optional[int] = None,
    offer_status: Optional[str] = None,
) -> List[OfferResponse]:
    query = (
        select(Offer)
        .where(Offer.institution_id == institution_id)
        .options(
            selectinload(Offer.drive).selectinload(PlacementDrive.company),
            selectinload(Offer.job_position),
            selectinload(Offer.student).selectinload(StudentProfile.user),
            selectinload(Offer.student).selectinload(StudentProfile.department),
            selectinload(Offer.package_components),
            selectinload(Offer.documents).selectinload(OfferDocument.verified_by),
            selectinload(Offer.joining_record),
        )
    )

    if current_user.role == UserRole.STUDENT or str(current_user.role) == "STUDENT":
        profile = await db.scalar(
            select(StudentProfile).where(
                StudentProfile.user_id == current_user.id,
                StudentProfile.institution_id == institution_id,
            )
        )
        if not profile:
            return []
        query = query.where(Offer.student_id == profile.id)
    elif current_user.role == UserRole.RECRUITER or str(current_user.role) == "RECRUITER":
        assigned_drives = (
            await db.scalars(
                select(DriveRecruiter.drive_id).where(
                    DriveRecruiter.recruiter_user_id == current_user.id
                )
            )
        ).all()
        query = query.where(Offer.drive_id.in_(assigned_drives))

    if drive_id:
        query = query.where(Offer.drive_id == drive_id)
    if student_id:
        query = query.where(Offer.student_id == student_id)
    if offer_status:
        query = query.where(Offer.offer_status == offer_status)

    query = query.order_by(Offer.created_at.desc())
    offers = (await db.scalars(query)).all()
    return [_build_offer_response(o) for o in offers]


async def accept_offer(
    db: AsyncSession,
    institution_id: int,
    offer_id: int,
    accept_in: OfferAcceptRequest,
    current_user: User,
) -> OfferResponse:
    offer = await db.scalar(
        select(Offer)
        .where(
            Offer.id == offer_id,
            Offer.institution_id == institution_id,
        )
        .options(
            selectinload(Offer.drive).selectinload(PlacementDrive.company),
            selectinload(Offer.job_position),
            selectinload(Offer.student).selectinload(StudentProfile.user),
            selectinload(Offer.student).selectinload(StudentProfile.department),
            selectinload(Offer.package_components),
            selectinload(Offer.documents).selectinload(OfferDocument.verified_by),
            selectinload(Offer.joining_record),
        )
    )
    if not offer:
        raise NotFoundException("Offer not found")

    if offer.student.user_id != current_user.id:
        raise ForbiddenException("You can only accept your own offer")

    if offer.offer_status == "ACCEPTED":
        return _build_offer_response(offer)

    if offer.offer_status != "ISSUED":
        raise BadRequestException(f"Cannot accept offer in '{offer.offer_status}' status")

    now = datetime.now(timezone.utc)
    if offer.decision_deadline.tzinfo is None:
        deadline = offer.decision_deadline.replace(tzinfo=timezone.utc)
    else:
        deadline = offer.decision_deadline

    if now > deadline:
        offer.offer_status = "EXPIRED"
        await db.commit()
        raise BadRequestException("The decision deadline for this offer has expired")

    offer.offer_status = "ACCEPTED"
    offer.student_decision_at = now
    if accept_in.notes is not None:
        offer.student_decision_notes = accept_in.notes

    # Synchronize Application
    app = await db.scalar(
        select(Application).where(
            Application.drive_id == offer.drive_id,
            Application.student_id == offer.student_id,
        )
    )
    if app:
        prev_stage = app.status
        app.status = "OFFER_ACCEPTED"
        db.add(
            ApplicationStageHistory(
                application_id=app.id,
                from_stage=prev_stage,
                to_stage="OFFER_ACCEPTED",
                changed_by_user_id=current_user.id,
                notes="Student accepted employment offer",
            )
        )

    # Synchronize StudentPlacementStatus
    placement_status = await PolicyService.get_or_create_student_status(
        db, offer.student_id, institution_id
    )
    placement_status.current_status = "PLACED"
    placement_status.accepted_offer_id = offer.id
    placement_status.total_offers_count += 1
    if float(offer.total_ctc) > float(placement_status.current_highest_ctc):
        placement_status.current_highest_ctc = float(offer.total_ctc)

    # Initialize JoiningRecord
    if not offer.joining_record:
        joining = JoiningRecord(
            offer_id=offer.id,
            status="AWAITING_ONBOARDING",
            actual_joining_date=None,
            confirmation_notes=None,
        )
        db.add(joining)

    await db.commit()
    await db.refresh(offer)
    return _build_offer_response(offer)


async def decline_offer(
    db: AsyncSession,
    institution_id: int,
    offer_id: int,
    decline_in: OfferDeclineRequest,
    current_user: User,
) -> OfferResponse:
    offer = await db.scalar(
        select(Offer)
        .where(
            Offer.id == offer_id,
            Offer.institution_id == institution_id,
        )
        .options(
            selectinload(Offer.drive).selectinload(PlacementDrive.company),
            selectinload(Offer.job_position),
            selectinload(Offer.student).selectinload(StudentProfile.user),
            selectinload(Offer.student).selectinload(StudentProfile.department),
            selectinload(Offer.package_components),
            selectinload(Offer.documents).selectinload(OfferDocument.verified_by),
            selectinload(Offer.joining_record),
        )
    )
    if not offer:
        raise NotFoundException("Offer not found")

    if offer.student.user_id != current_user.id:
        raise ForbiddenException("You can only decline your own offer")

    if offer.offer_status != "ISSUED":
        raise BadRequestException(f"Cannot decline offer in '{offer.offer_status}' status")

    now = datetime.now(timezone.utc)
    offer.offer_status = "DECLINED"
    offer.student_decision_at = now
    offer.student_decision_notes = decline_in.reason

    app = await db.scalar(
        select(Application).where(
            Application.drive_id == offer.drive_id,
            Application.student_id == offer.student_id,
        )
    )
    if app:
        prev_stage = app.status
        app.status = "OFFER_DECLINED"
        db.add(
            ApplicationStageHistory(
                application_id=app.id,
                from_stage=prev_stage,
                to_stage="OFFER_DECLINED",
                changed_by_user_id=current_user.id,
                notes=f"Candidate declined offer: {decline_in.reason}",
            )
        )

    await db.commit()
    await db.refresh(offer)
    return _build_offer_response(offer)


async def revoke_offer(
    db: AsyncSession,
    institution_id: int,
    offer_id: int,
    revoke_in: OfferRevokeRequest,
    current_user: User,
) -> OfferResponse:
    offer = await db.scalar(
        select(Offer)
        .where(
            Offer.id == offer_id,
            Offer.institution_id == institution_id,
        )
        .options(
            selectinload(Offer.drive).selectinload(PlacementDrive.company),
            selectinload(Offer.job_position),
            selectinload(Offer.student).selectinload(StudentProfile.user),
            selectinload(Offer.student).selectinload(StudentProfile.department),
            selectinload(Offer.package_components),
            selectinload(Offer.documents).selectinload(OfferDocument.verified_by),
            selectinload(Offer.joining_record),
        )
    )
    if not offer:
        raise NotFoundException("Offer not found")

    await verify_recruiter_drive_access(db, offer.drive_id, current_user)

    if offer.offer_status not in ("ISSUED", "ACCEPTED"):
        raise BadRequestException(f"Cannot revoke offer in '{offer.offer_status}' status")

    was_accepted = offer.offer_status == "ACCEPTED"
    offer.offer_status = "REVOKED"
    offer.revocation_reason = revoke_in.reason

    if offer.joining_record:
        offer.joining_record.status = "OFFER_REVOKED_BY_COMPANY"
        offer.joining_record.confirmation_notes = f"Offer revoked: {revoke_in.reason}"
        offer.joining_record.updated_by_user_id = current_user.id

    if was_accepted:
        other_accepted = await db.scalar(
            select(Offer).where(
                Offer.student_id == offer.student_id,
                Offer.id != offer.id,
                Offer.offer_status == "ACCEPTED",
            )
        )
        placement_status = await PolicyService.get_or_create_student_status(
            db, offer.student_id, institution_id
        )
        if not other_accepted:
            placement_status.current_status = "UNPLACED"
            placement_status.accepted_offer_id = None
            placement_status.current_highest_ctc = 0.00

    app = await db.scalar(
        select(Application).where(
            Application.drive_id == offer.drive_id,
            Application.student_id == offer.student_id,
        )
    )
    if app:
        prev_stage = app.status
        app.status = "REJECTED"
        db.add(
            ApplicationStageHistory(
                application_id=app.id,
                from_stage=prev_stage,
                to_stage="REJECTED",
                changed_by_user_id=current_user.id,
                notes=f"Offer revoked: {revoke_in.reason}",
            )
        )

    await db.commit()
    await db.refresh(offer)
    return _build_offer_response(offer)


# ---------------------------------------------------------------------------
# Offer Documents & Verification
# ---------------------------------------------------------------------------
async def upload_offer_document(
    db: AsyncSession,
    institution_id: int,
    offer_id: int,
    document_type: str,
    file_bytes: bytes,
    filename: str,
    content_type: str,
    current_user: User,
) -> OfferDocumentResponse:
    offer = await db.scalar(
        select(Offer)
        .where(
            Offer.id == offer_id,
            Offer.institution_id == institution_id,
        )
        .options(selectinload(Offer.student))
    )
    if not offer:
        raise NotFoundException("Offer not found")

    if document_type == "SIGNED_ACCEPTANCE":
        if (
            current_user.role == UserRole.STUDENT or str(current_user.role) == "STUDENT"
        ) and offer.student.user_id != current_user.id:
            raise ForbiddenException("You can only upload signed acceptance for your own offer")
    else:
        await verify_recruiter_drive_access(db, offer.drive_id, current_user)

    safe_name = f"{document_type.lower()}_{int(datetime.now(timezone.utc).timestamp())}_{filename}"
    storage = get_storage_provider()
    stored_rel_path = await storage.save_file(
        content=file_bytes,
        filename=safe_name,
        subfolder=f"offers/{institution_id}/{offer.id}",
    )

    doc = OfferDocument(
        offer_id=offer.id,
        document_type=document_type,
        file_path=stored_rel_path,
        file_name=filename,
        file_size_bytes=len(file_bytes),
        mime_type=content_type,
        is_verified=False,
    )
    db.add(doc)
    await db.commit()
    await db.refresh(doc)

    return OfferDocumentResponse(
        id=doc.id,
        offer_id=doc.offer_id,
        document_type=doc.document_type,
        file_path=doc.file_path,
        file_name=doc.file_name,
        file_size_bytes=doc.file_size_bytes,
        mime_type=doc.mime_type,
        is_verified=doc.is_verified,
        verified_by_user_id=None,
        verified_by_name=None,
        verified_at=None,
        created_at=doc.created_at,
    )


async def verify_offer_document(
    db: AsyncSession,
    institution_id: int,
    document_id: int,
    current_user: User,
) -> OfferDocumentResponse:
    doc = await db.scalar(
        select(OfferDocument)
        .join(Offer)
        .where(
            OfferDocument.id == document_id,
            Offer.institution_id == institution_id,
        )
        .options(selectinload(OfferDocument.verified_by))
    )
    if not doc:
        raise NotFoundException("Offer document not found")

    doc.is_verified = True
    doc.verified_by_user_id = current_user.id
    doc.verified_at = datetime.now(timezone.utc)

    await db.commit()
    await db.refresh(doc)

    return OfferDocumentResponse(
        id=doc.id,
        offer_id=doc.offer_id,
        document_type=doc.document_type,
        file_path=doc.file_path,
        file_name=doc.file_name,
        file_size_bytes=doc.file_size_bytes,
        mime_type=doc.mime_type,
        is_verified=doc.is_verified,
        verified_by_user_id=doc.verified_by_user_id,
        verified_by_name=current_user.full_name,
        verified_at=doc.verified_at,
        created_at=doc.created_at,
    )


# ---------------------------------------------------------------------------
# Joining Tracker Board
# ---------------------------------------------------------------------------
async def get_joining_tracker(
    db: AsyncSession,
    institution_id: int,
) -> List[JoiningTrackerItemResponse]:
    query = (
        select(Offer)
        .where(
            Offer.institution_id == institution_id,
            Offer.offer_status.in_(["ACCEPTED", "REVOKED"]),
        )
        .options(
            selectinload(Offer.drive).selectinload(PlacementDrive.company),
            selectinload(Offer.job_position),
            selectinload(Offer.student).selectinload(StudentProfile.user),
            selectinload(Offer.student).selectinload(StudentProfile.department),
            selectinload(Offer.documents),
            selectinload(Offer.joining_record),
        )
        .order_by(Offer.updated_at.desc(), Offer.id.desc())
    )

    offers = (await db.scalars(query)).all()
    tracker_items: List[JoiningTrackerItemResponse] = []

    for o in offers:
        st = o.student
        st_user = st.user if st else None
        dept = st.department if st else None
        comp = o.drive.company if o.drive else None
        comp_name = (comp.trade_name or comp.legal_name) if comp else "Unknown"

        joining_status = (
            o.joining_record.status if o.joining_record else "AWAITING_ONBOARDING"
        )
        actual_date = (
            o.joining_record.actual_joining_date if o.joining_record else None
        )
        notes = o.joining_record.confirmation_notes if o.joining_record else None
        up_at = o.joining_record.updated_at if o.joining_record else o.updated_at

        has_signed = any(d.document_type == "SIGNED_ACCEPTANCE" for d in (o.documents or []))
        is_verified = any(
            d.document_type == "SIGNED_ACCEPTANCE" and d.is_verified
            for d in (o.documents or [])
        )

        tracker_items.append(
            JoiningTrackerItemResponse(
                offer_id=o.id,
                student_id=st.id if st else 0,
                student_name=st_user.full_name if st_user else "Unknown",
                roll_number=st.roll_number if st else "N/A",
                department_name=dept.name if dept else None,
                company_name=comp_name,
                drive_title=o.drive.title if o.drive else "Unknown",
                role_title=o.job_position.role_title if o.job_position else "N/A",
                total_ctc=float(o.total_ctc),
                offer_status=o.offer_status,
                joining_status=joining_status,
                expected_joining_date=o.expected_joining_date,
                actual_joining_date=actual_date,
                has_signed_document=has_signed,
                is_document_verified=is_verified,
                confirmation_notes=notes,
                updated_at=up_at,
            )
        )

    return tracker_items


async def update_joining_status(
    db: AsyncSession,
    institution_id: int,
    offer_id: int,
    status_in: JoiningStatusUpdateRequest,
    current_user: User,
) -> JoiningRecordResponse:
    offer = await db.scalar(
        select(Offer)
        .where(
            Offer.id == offer_id,
            Offer.institution_id == institution_id,
        )
        .options(selectinload(Offer.joining_record))
    )
    if not offer:
        raise NotFoundException("Offer not found")

    jr = offer.joining_record
    if not jr:
        jr = JoiningRecord(
            offer_id=offer.id,
            status=status_in.status,
            actual_joining_date=status_in.actual_joining_date,
            confirmation_notes=status_in.confirmation_notes,
            updated_by_user_id=current_user.id,
        )
        db.add(jr)
    else:
        jr.status = status_in.status
        if status_in.actual_joining_date is not None:
            jr.actual_joining_date = status_in.actual_joining_date
        if status_in.confirmation_notes is not None:
            jr.confirmation_notes = status_in.confirmation_notes
        jr.updated_by_user_id = current_user.id

    await db.commit()
    await db.refresh(jr)

    return JoiningRecordResponse(
        id=jr.id,
        offer_id=jr.offer_id,
        status=jr.status,
        actual_joining_date=jr.actual_joining_date,
        confirmation_notes=jr.confirmation_notes,
        updated_at=jr.updated_at,
    )