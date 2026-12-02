from typing import List, Optional
from fastapi import APIRouter, Depends, File, Form, Query, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BadRequestException
from app.core.permissions import UserRole
from app.database.session import get_db
from app.modules.auth.dependencies import get_current_user, require_roles
from app.modules.auth.models import User
from app.modules.institutions.dependencies import require_active_tenant
from app.modules.institutions.models import Institution
from app.modules.offers.schemas import (
    JoiningRecordResponse,
    JoiningStatusUpdateRequest,
    JoiningTrackerItemResponse,
    OfferAcceptRequest,
    OfferCreate,
    OfferDeclineRequest,
    OfferDocumentResponse,
    OfferResponse,
    OfferRevokeRequest,
)
from app.modules.offers.service import (
    accept_offer,
    decline_offer,
    get_joining_tracker,
    get_offer,
    issue_offer,
    list_offers,
    revoke_offer,
    update_joining_status,
    upload_offer_document,
    verify_offer_document,
)
from app.shared.serializers import StandardResponse

router = APIRouter(tags=["Offers & Placement Tracking"])


# ---------------------------------------------------------------------------
# Drive-level Offer Endpoints
# ---------------------------------------------------------------------------
@router.post(
    "/drives/{drive_id}/offers",
    response_model=StandardResponse[OfferResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Issue official employment offer to student with compensation breakdown",
)
async def issue_offer_endpoint(
    drive_id: int,
    payload: OfferCreate,
    tenant: Institution = Depends(require_active_tenant),
    current_user: User = Depends(
        require_roles(
            UserRole.SUPER_ADMIN,
            UserRole.INSTITUTION_ADMIN,
            UserRole.PLACEMENT_OFFICER,
            UserRole.RECRUITER,
        )
    ),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[OfferResponse]:
    res = await issue_offer(
        db=db,
        institution_id=tenant.id,
        drive_id=drive_id,
        offer_in=payload,
        current_user=current_user,
    )
    return StandardResponse(
        success=True,
        data=res,
        message=f"Offer issued successfully to candidate {res.roll_number}",
    )


@router.get(
    "/drives/{drive_id}/offers",
    response_model=StandardResponse[List[OfferResponse]],
    summary="List all offers issued under a specific placement drive",
)
async def list_drive_offers_endpoint(
    drive_id: int,
    offer_status: Optional[str] = Query(None, description="Filter by status"),
    tenant: Institution = Depends(require_active_tenant),
    current_user: User = Depends(
        require_roles(
            UserRole.SUPER_ADMIN,
            UserRole.INSTITUTION_ADMIN,
            UserRole.PLACEMENT_OFFICER,
            UserRole.FACULTY_COORDINATOR,
            UserRole.RECRUITER,
        )
    ),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[List[OfferResponse]]:
    res = await list_offers(
        db=db,
        institution_id=tenant.id,
        current_user=current_user,
        drive_id=drive_id,
        offer_status=offer_status,
    )
    return StandardResponse(success=True, data=res)


# ---------------------------------------------------------------------------
# Institution-level Offer Endpoints
# ---------------------------------------------------------------------------
@router.get(
    "/offers",
    response_model=StandardResponse[List[OfferResponse]],
    summary="List offers across the institution with filters",
)
async def list_offers_endpoint(
    drive_id: Optional[int] = Query(None, description="Filter by placement drive"),
    student_id: Optional[int] = Query(None, description="Filter by student ID"),
    offer_status: Optional[str] = Query(None, description="Filter by status"),
    tenant: Institution = Depends(require_active_tenant),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[List[OfferResponse]]:
    res = await list_offers(
        db=db,
        institution_id=tenant.id,
        current_user=current_user,
        drive_id=drive_id,
        student_id=student_id,
        offer_status=offer_status,
    )
    return StandardResponse(success=True, data=res)


@router.get(
    "/offers/me",
    response_model=StandardResponse[List[OfferResponse]],
    summary="Get all employment offers issued to the current student",
)
async def get_my_offers_endpoint(
    tenant: Institution = Depends(require_active_tenant),
    current_user: User = Depends(require_roles(UserRole.STUDENT)),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[List[OfferResponse]]:
    res = await list_offers(
        db=db,
        institution_id=tenant.id,
        current_user=current_user,
    )
    return StandardResponse(success=True, data=res)


@router.get(
    "/offers/joining-tracker",
    response_model=StandardResponse[List[JoiningTrackerItemResponse]],
    summary="Post-offer onboarding and joining verification board",
)
async def get_joining_tracker_endpoint(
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
) -> StandardResponse[List[JoiningTrackerItemResponse]]:
    res = await get_joining_tracker(db=db, institution_id=tenant.id)
    return StandardResponse(success=True, data=res)


@router.get(
    "/offers/{offer_id}",
    response_model=StandardResponse[OfferResponse],
    summary="Get single offer details with compensation breakdown",
)
async def get_offer_endpoint(
    offer_id: int,
    tenant: Institution = Depends(require_active_tenant),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[OfferResponse]:
    res = await get_offer(
        db=db,
        institution_id=tenant.id,
        offer_id=offer_id,
        current_user=current_user,
    )
    return StandardResponse(success=True, data=res)


# ---------------------------------------------------------------------------
# Decision Lifecycle: Accept / Decline / Revoke
# ---------------------------------------------------------------------------
@router.post(
    "/offers/{offer_id}/accept",
    response_model=StandardResponse[OfferResponse],
    summary="Student accepts employment offer, updating placement status and onboarding record",
)
async def accept_offer_endpoint(
    offer_id: int,
    payload: OfferAcceptRequest = OfferAcceptRequest(),
    tenant: Institution = Depends(require_active_tenant),
    current_user: User = Depends(require_roles(UserRole.STUDENT)),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[OfferResponse]:
    res = await accept_offer(
        db=db,
        institution_id=tenant.id,
        offer_id=offer_id,
        accept_in=payload,
        current_user=current_user,
    )
    return StandardResponse(
        success=True,
        data=res,
        message="Congratulations! Offer accepted successfully and registered in the joining tracker",
    )


@router.post(
    "/offers/{offer_id}/decline",
    response_model=StandardResponse[OfferResponse],
    summary="Student declines employment offer with mandatory reasoning",
)
async def decline_offer_endpoint(
    offer_id: int,
    payload: OfferDeclineRequest,
    tenant: Institution = Depends(require_active_tenant),
    current_user: User = Depends(require_roles(UserRole.STUDENT)),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[OfferResponse]:
    res = await decline_offer(
        db=db,
        institution_id=tenant.id,
        offer_id=offer_id,
        decline_in=payload,
        current_user=current_user,
    )
    return StandardResponse(
        success=True,
        data=res,
        message="Offer declined. Placement records have been updated",
    )


@router.post(
    "/offers/{offer_id}/revoke",
    response_model=StandardResponse[OfferResponse],
    summary="Revoke an issued or accepted offer with mandatory justification",
)
async def revoke_offer_endpoint(
    offer_id: int,
    payload: OfferRevokeRequest,
    tenant: Institution = Depends(require_active_tenant),
    current_user: User = Depends(
        require_roles(
            UserRole.SUPER_ADMIN,
            UserRole.INSTITUTION_ADMIN,
            UserRole.PLACEMENT_OFFICER,
            UserRole.RECRUITER,
        )
    ),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[OfferResponse]:
    res = await revoke_offer(
        db=db,
        institution_id=tenant.id,
        offer_id=offer_id,
        revoke_in=payload,
        current_user=current_user,
    )
    return StandardResponse(
        success=True,
        data=res,
        message="Offer has been revoked successfully",
    )


# ---------------------------------------------------------------------------
# Document Verification & Onboarding Updates
# ---------------------------------------------------------------------------
@router.post(
    "/offers/{offer_id}/documents",
    response_model=StandardResponse[OfferDocumentResponse],
    summary="Upload official offer letter or signed student acceptance document",
)
async def upload_offer_document_endpoint(
    offer_id: int,
    document_type: str = Form(
        ...,
        pattern="^(OFFICIAL_OFFER_LETTER|SIGNED_ACCEPTANCE)$",
        description="Type of document",
    ),
    file: UploadFile = File(..., description="Offer letter or acceptance proof"),
    tenant: Institution = Depends(require_active_tenant),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[OfferDocumentResponse]:
    if not file.filename:
        raise BadRequestException("A valid file with filename is required")

    file_bytes = await file.read()
    if len(file_bytes) == 0:
        raise BadRequestException("Uploaded file cannot be empty")

    res = await upload_offer_document(
        db=db,
        institution_id=tenant.id,
        offer_id=offer_id,
        document_type=document_type,
        file_bytes=file_bytes,
        filename=file.filename,
        content_type=file.content_type or "application/octet-stream",
        current_user=current_user,
    )
    return StandardResponse(
        success=True,
        data=res,
        message=f"{document_type} uploaded successfully",
    )


@router.put(
    "/offers/documents/{document_id}/verify",
    response_model=StandardResponse[OfferDocumentResponse],
    summary="Verify an uploaded offer letter or signed acceptance document",
)
async def verify_offer_document_endpoint(
    document_id: int,
    tenant: Institution = Depends(require_active_tenant),
    current_user: User = Depends(
        require_roles(
            UserRole.SUPER_ADMIN,
            UserRole.INSTITUTION_ADMIN,
            UserRole.PLACEMENT_OFFICER,
        )
    ),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[OfferDocumentResponse]:
    res = await verify_offer_document(
        db=db,
        institution_id=tenant.id,
        document_id=document_id,
        current_user=current_user,
    )
    return StandardResponse(
        success=True,
        data=res,
        message="Offer document verified successfully",
    )


@router.put(
    "/offers/{offer_id}/joining-status",
    response_model=StandardResponse[JoiningRecordResponse],
    summary="Update student joining status and onboarding verification notes",
)
async def update_joining_status_endpoint(
    offer_id: int,
    payload: JoiningStatusUpdateRequest,
    tenant: Institution = Depends(require_active_tenant),
    current_user: User = Depends(
        require_roles(
            UserRole.SUPER_ADMIN,
            UserRole.INSTITUTION_ADMIN,
            UserRole.PLACEMENT_OFFICER,
        )
    ),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[JoiningRecordResponse]:
    res = await update_joining_status(
        db=db,
        institution_id=tenant.id,
        offer_id=offer_id,
        status_in=payload,
        current_user=current_user,
    )
    return StandardResponse(
        success=True,
        data=res,
        message=f"Joining status updated to '{res.status}'",
    )