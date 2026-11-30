from typing import List, Optional
from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ForbiddenException, NotFoundException
from app.core.permissions import UserRole
from app.database.session import get_db
from app.modules.auth.dependencies import get_current_user, require_roles
from app.modules.auth.models import User
from app.modules.companies.models import CandidateDataAccessLog, Company, InstitutionCompanyRelationship
from app.modules.companies.schemas import (
    AcceptInvitationRequest,
    CandidateDataAccessLogResponse,
    CompanyDirectCreate,
    CompanyGrantAccessRequest,
    CompanyInvitationCreate,
    CompanyInvitationResponse,
    CompanyInvitationValidationResponse,
    CompanyMemberResponse,
    CompanyResponse,
    CompanyVerificationRequestResponse,
    CompanyVerificationSubmit,
    PartnershipApprovalRequest,
    RecruiterInviteRequest,
)
from app.modules.companies.service import CompanyService
from app.modules.institutions.dependencies import require_active_tenant
from app.modules.institutions.models import Institution
from app.shared.serializers import StandardResponse

router = APIRouter(prefix="/companies", tags=["Companies & Recruiter Governance"])


@router.post(
    "/invitations",
    response_model=StandardResponse[CompanyInvitationResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Issue formal company invitation (TPO / Admin)",
)
async def create_company_invitation(
    payload: CompanyInvitationCreate,
    tenant: Institution = Depends(require_active_tenant),
    current_user: User = Depends(
        require_roles(UserRole.SUPER_ADMIN, UserRole.INSTITUTION_ADMIN, UserRole.PLACEMENT_OFFICER)
    ),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[CompanyInvitationResponse]:
    service = CompanyService(db)
    invitation, raw_token = await service.create_invitation(
        institution_id=tenant.id,
        invited_by_user_id=current_user.id,
        payload=payload,
    )
    resp = CompanyInvitationResponse.model_validate(invitation)
    resp.invitation_token = raw_token
    return StandardResponse(
        success=True,
        data=resp,
        message=f"Invitation issued to {invitation.contact_email}. Single-use token generated.",
    )


@router.post(
    "/direct",
    response_model=StandardResponse[CompanyResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Directly onboard partner company (TPO - Scenario C Quick Add)",
)
async def create_direct_company(
    payload: CompanyDirectCreate,
    tenant: Institution = Depends(require_active_tenant),
    current_user: User = Depends(
        require_roles(UserRole.SUPER_ADMIN, UserRole.INSTITUTION_ADMIN, UserRole.PLACEMENT_OFFICER)
    ),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[CompanyResponse]:
    service = CompanyService(db)
    company = await service.create_direct_company(
        institution_id=tenant.id,
        creator_user=current_user,
        payload=payload,
    )
    extra = await service.get_company_extra_info(company.id, tenant.id)
    resp = CompanyResponse.model_validate(company)
    resp.partnership_status = "APPROVED"
    resp.partnership_tier = payload.partnership_tier
    resp.contact_person = payload.contact_person
    resp.contact_email = payload.contact_email
    resp.contact_phone = payload.contact_phone
    resp.mode = payload.mode
    resp.has_active_recruiter = extra["has_active_recruiter"]
    resp.active_drives_count = 0

    return StandardResponse(
        success=True,
        data=resp,
        message=f"Company '{company.legal_name}' added to {tenant.name} partner directory successfully.",
    )


@router.get(
    "/invitations/{token}",
    response_model=StandardResponse[CompanyInvitationValidationResponse],
    summary="Validate invitation token metadata (Public)",
)
async def validate_company_invitation(
    token: str,
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[CompanyInvitationValidationResponse]:
    service = CompanyService(db)
    invitation, institution = await service.validate_invitation(token)
    return StandardResponse(
        success=True,
        data=CompanyInvitationValidationResponse(
            is_valid=True,
            company_name=invitation.company_name,
            contact_email=invitation.contact_email,
            institution_id=institution.id,
            institution_name=institution.name,
            expires_at=invitation.expires_at,
        ),
    )


@router.post(
    "/invitations/{token}/accept",
    response_model=StandardResponse[dict],
    status_code=status.HTTP_201_CREATED,
    summary="Accept company invitation and onboard corporate entity (Option A)",
)
async def accept_company_invitation(
    token: str,
    payload: AcceptInvitationRequest,
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[dict]:
    service = CompanyService(db)
    company, user, access_token = await service.accept_invitation(token, payload)
    return StandardResponse(
        success=True,
        data={
            "company": CompanyResponse.model_validate(company),
            "access_token": access_token,
            "user_id": user.id,
            "role": user.role,
        },
        message="Company onboarded and linked to institution successfully.",
    )


@router.post(
    "/{company_id}/verification",
    response_model=StandardResponse[CompanyVerificationRequestResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Submit KYC registration and PAN documents for verification",
)
async def submit_company_verification(
    company_id: int,
    payload: CompanyVerificationSubmit,
    current_user: User = Depends(require_roles(UserRole.COMPANY_ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[CompanyVerificationRequestResponse]:
    service = CompanyService(db)
    verification_req = await service.submit_verification(
        company_id=company_id,
        submitted_by_user_id=current_user.id,
        payload=payload,
    )
    return StandardResponse(
        success=True,
        data=CompanyVerificationRequestResponse.model_validate(verification_req),
        message=f"KYC verification status: {verification_req.status}.",
    )


@router.post(
    "/{company_id}/approve-partnership",
    response_model=StandardResponse[dict],
    summary="Approve or update institution-company partnership (TPO)",
)
async def approve_company_partnership(
    company_id: int,
    payload: PartnershipApprovalRequest,
    tenant: Institution = Depends(require_active_tenant),
    current_user: User = Depends(
        require_roles(UserRole.SUPER_ADMIN, UserRole.INSTITUTION_ADMIN, UserRole.PLACEMENT_OFFICER)
    ),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[dict]:
    service = CompanyService(db)
    rel = await service.approve_partnership(
        institution_id=tenant.id,
        company_id=company_id,
        approved_by_user_id=current_user.id,
        payload=payload,
    )
    return StandardResponse(
        success=True,
        data={
            "institution_id": rel.institution_id,
            "company_id": rel.company_id,
            "partnership_status": rel.partnership_status,
            "partnership_tier": rel.partnership_tier,
        },
        message=f"Partnership {rel.partnership_status.lower()}.",
    )


@router.get(
    "",
    response_model=StandardResponse[List[CompanyResponse]],
    summary="List partner companies for current institution",
)
async def list_partner_companies(
    status_filter: Optional[str] = Query(None, alias="status"),
    tenant: Institution = Depends(require_active_tenant),
    _current_user: User = Depends(
        require_roles(
            UserRole.SUPER_ADMIN,
            UserRole.INSTITUTION_ADMIN,
            UserRole.PLACEMENT_OFFICER,
            UserRole.FACULTY_COORDINATOR,
        )
    ),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[List[CompanyResponse]]:
    service = CompanyService(db)
    items = await service.list_companies(institution_id=tenant.id, status_filter=status_filter)
    result = []
    for comp, rel in items:
        extra = await service.get_company_extra_info(comp.id, tenant.id)
        resp = CompanyResponse.model_validate(comp)
        resp.partnership_status = rel.partnership_status
        resp.partnership_tier = rel.partnership_tier
        resp.has_active_recruiter = extra["has_active_recruiter"]
        resp.mode = extra["mode"]
        resp.contact_person = extra["contact_person"]
        resp.contact_email = extra["contact_email"]
        resp.contact_phone = extra["contact_phone"]
        resp.active_drives_count = extra["active_drives_count"]
        result.append(resp)

    return StandardResponse(
        success=True,
        data=result,
        message=f"Retrieved {len(result)} partner companies.",
    )


@router.post(
    "/{company_id}/grant-access",
    response_model=StandardResponse[dict],
    summary="Grant portal access or issue invite link to company recruiter (TPO - Scenario C)",
)
async def grant_company_portal_access(
    company_id: int,
    payload: CompanyGrantAccessRequest,
    tenant: Institution = Depends(require_active_tenant),
    current_user: User = Depends(
        require_roles(UserRole.SUPER_ADMIN, UserRole.INSTITUTION_ADMIN, UserRole.PLACEMENT_OFFICER)
    ),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[dict]:
    service = CompanyService(db)
    result = await service.grant_portal_access(
        institution_id=tenant.id,
        company_id=company_id,
        inviter_user=current_user,
        payload=payload,
    )
    return StandardResponse(
        success=True,
        data=result,
        message=result.get("message", "Access credentials or invitation generated."),
    )


@router.get(
    "/{company_id}",
    response_model=StandardResponse[CompanyResponse],
    summary="Get company profile details",
)
async def get_company_by_id(
    company_id: int,
    db: AsyncSession = Depends(get_db),
    _current_user: User = Depends(get_current_user),
) -> StandardResponse[CompanyResponse]:
    service = CompanyService(db)
    company = await service.get_company_by_id(company_id)
    if not company:
        raise NotFoundException("Company not found.")
    return StandardResponse(
        success=True,
        data=CompanyResponse.model_validate(company),
    )


@router.post(
    "/{company_id}/recruiters",
    response_model=StandardResponse[CompanyMemberResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Company Admin invites recruiter member to company",
)
async def invite_recruiter_member(
    company_id: int,
    payload: RecruiterInviteRequest,
    current_user: User = Depends(require_roles(UserRole.COMPANY_ADMIN)),
    tenant: Institution = Depends(require_active_tenant),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[CompanyMemberResponse]:
    service = CompanyService(db)
    membership = await service.invite_recruiter(
        company_id=company_id,
        institution_id=tenant.id,
        inviter_user=current_user,
        payload=payload,
    )
    return StandardResponse(
        success=True,
        data=CompanyMemberResponse(
            id=membership.id,
            company_id=membership.company_id,
            user_id=membership.user_id,
            full_name=payload.full_name,
            email=payload.email,
            phone_number=payload.phone_number,
            company_role=membership.company_role,
            is_active=membership.is_active,
            created_at=membership.created_at,
        ),
        message="Recruiter member invited successfully.",
    )


@router.get(
    "/{company_id}/access-logs",
    response_model=StandardResponse[List[CandidateDataAccessLogResponse]],
    summary="Candidate data access audit logs",
)
async def get_candidate_data_access_logs(
    company_id: int,
    drive_id: Optional[int] = Query(None),
    _current_user: User = Depends(
        require_roles(UserRole.SUPER_ADMIN, UserRole.INSTITUTION_ADMIN, UserRole.PLACEMENT_OFFICER, UserRole.COMPANY_ADMIN)
    ),
    db: AsyncSession = Depends(get_db),
) -> StandardResponse[List[CandidateDataAccessLogResponse]]:
    service = CompanyService(db)
    logs = await service.get_access_logs(company_id=company_id, drive_id=drive_id)
    result = [
        CandidateDataAccessLogResponse(
            id=log.id,
            recruiter_user_id=log.recruiter_user_id,
            recruiter_name=log.recruiter.full_name if log.recruiter else "Recruiter",
            student_profile_id=log.student_profile_id,
            student_roll_number=log.student.roll_number if log.student else "Student",
            drive_id=log.drive_id,
            access_type=log.access_type,
            ip_address=log.ip_address,
            created_at=log.created_at,
        )
        for log in logs
    ]
    return StandardResponse(
        success=True,
        data=result,
        message=f"Retrieved {len(result)} data access audit records.",
    )