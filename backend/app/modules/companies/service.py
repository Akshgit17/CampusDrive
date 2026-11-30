import hashlib
import re
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse
from sqlalchemy import func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import BadRequestException, ConflictException, ForbiddenException, NotFoundException
from app.core.permissions import UserRole
from app.core.security import create_access_token, hash_password
from app.modules.auth.models import User
from app.modules.institutions.models import Institution
from app.modules.students.models import StudentProfile
from app.modules.companies.models import (
    CandidateDataAccessLog,
    Company,
    CompanyDomain,
    CompanyInvitation,
    CompanyMembership,
    CompanyVerificationCheck,
    CompanyVerificationDocument,
    CompanyVerificationRequest,
    InstitutionCompanyRelationship,
)
from app.modules.companies.schemas import (
    AcceptInvitationRequest,
    CompanyDirectCreate,
    CompanyGrantAccessRequest,
    CompanyInvitationCreate,
    CompanyVerificationSubmit,
    PartnershipApprovalRequest,
    RecruiterInviteRequest,
)


class CompanyService:
    def __init__(self, db: AsyncSession):
        self.db = db

    def _hash_token(self, token: str) -> str:
        return hashlib.sha256(token.encode("utf-8")).hexdigest()

    def _extract_domain(self, website_url: str) -> str:
        if not website_url.startswith(("http://", "https://")):
            website_url = "https://" + website_url
        parsed = urlparse(website_url)
        domain = parsed.netloc or parsed.path
        return domain.lower().removeprefix("www.")

    async def create_invitation(
        self, institution_id: int, invited_by_user_id: int, payload: CompanyInvitationCreate
    ) -> Tuple[CompanyInvitation, str]:
        contact_email = payload.contact_email.strip().lower()

        # Check for existing pending invitation for this email and institution
        existing_res = await self.db.execute(
            select(CompanyInvitation).where(
                CompanyInvitation.institution_id == institution_id,
                CompanyInvitation.contact_email == contact_email,
                CompanyInvitation.status == "PENDING",
            )
        )
        existing = existing_res.scalar_one_or_none()
        if existing:
            if existing.expires_at.tzinfo is None:
                expires_at = existing.expires_at.replace(tzinfo=timezone.utc)
            else:
                expires_at = existing.expires_at

            if expires_at > datetime.now(timezone.utc):
                raise ConflictException("An active invitation has already been issued to this email address.")

        raw_token = secrets.token_urlsafe(32)
        token_hash = self._hash_token(raw_token)
        expires_at = datetime.now(timezone.utc) + timedelta(days=7)

        invitation = CompanyInvitation(
            institution_id=institution_id,
            company_name=payload.company_name.strip(),
            contact_email=contact_email,
            contact_person=payload.contact_person,
            invitation_token_hash=token_hash,
            status="PENDING",
            invited_by_user_id=invited_by_user_id,
            expires_at=expires_at,
        )
        self.db.add(invitation)
        await self.db.flush()
        return invitation, raw_token

    async def validate_invitation(self, raw_token: str) -> Tuple[CompanyInvitation, Institution]:
        token_hash = self._hash_token(raw_token)
        res = await self.db.execute(
            select(CompanyInvitation).where(CompanyInvitation.invitation_token_hash == token_hash)
        )
        invitation = res.scalar_one_or_none()
        if not invitation:
            raise NotFoundException("Invalid or non-existent invitation token.", code="INVALID_INVITATION")

        if invitation.status != "PENDING":
            raise ConflictException(f"This invitation has already been {invitation.status.lower()}.", code="INVITATION_USED")

        expires_at = invitation.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)

        if expires_at < datetime.now(timezone.utc):
            invitation.status = "EXPIRED"
            await self.db.flush()
            raise BadRequestException("This invitation link has expired. Please contact the institution placement cell.", code="INVITATION_EXPIRED")

        inst_res = await self.db.execute(select(Institution).where(Institution.id == invitation.institution_id))
        institution = inst_res.scalar_one_or_none()
        if not institution:
            raise NotFoundException("Inviting institution not found.")

        return invitation, institution

    async def accept_invitation(
        self, raw_token: str, payload: AcceptInvitationRequest
    ) -> Tuple[Company, User, str]:
        invitation, institution = await self.validate_invitation(raw_token)
        email = invitation.contact_email.lower().strip()

        # Check if user email already exists
        existing_user_res = await self.db.execute(select(User).where(User.email == email))
        if existing_user_res.scalar_one_or_none():
            raise ConflictException("A user account with this email address already exists. Please sign in instead.")

        domain_name = self._extract_domain(payload.website)

        # Deduplicate company globally by CIN or PAN or Domain
        company: Optional[Company] = None
        if payload.registration_number:
            c_res = await self.db.execute(
                select(Company).where(Company.registration_number == payload.registration_number.strip().upper())
            )
            company = c_res.scalar_one_or_none()

        if not company and payload.pan:
            c_res = await self.db.execute(
                select(Company).where(Company.pan == payload.pan.strip().upper())
            )
            company = c_res.scalar_one_or_none()

        if not company and domain_name:
            dom_res = await self.db.execute(
                select(CompanyDomain).options(selectinload(CompanyDomain.company)).where(CompanyDomain.domain_name == domain_name)
            )
            found_domain = dom_res.scalar_one_or_none()
            if found_domain:
                company = found_domain.company

        # If still not found, create new company
        if not company:
            company = Company(
                legal_name=payload.legal_name.strip(),
                trade_name=payload.trade_name.strip() if payload.trade_name else None,
                business_type=payload.business_type,
                registration_number=payload.registration_number.strip().upper() if payload.registration_number else None,
                pan=payload.pan.strip().upper() if payload.pan else None,
                gstin=payload.gstin.strip().upper() if payload.gstin else None,
                website=payload.website.strip(),
                industry=payload.industry.strip(),
                description=payload.description,
                global_status="PENDING_VERIFICATION",
            )
            self.db.add(company)
            await self.db.flush()

            # Add domain
            if domain_name:
                company_domain = CompanyDomain(
                    company_id=company.id,
                    domain_name=domain_name,
                    is_primary=True,
                )
                self.db.add(company_domain)
                await self.db.flush()

        # Create Company Admin User
        user = User(
            email=email,
            password_hash=hash_password(payload.password),
            full_name=payload.admin_name.strip(),
            phone_number=payload.phone_number,
            institution_id=invitation.institution_id,
            role=UserRole.COMPANY_ADMIN.value,
            is_active=True,
            is_verified=True,
        )
        self.db.add(user)
        await self.db.flush()

        # Create Company Membership
        membership = CompanyMembership(
            company_id=company.id,
            user_id=user.id,
            company_role="COMPANY_ADMIN",
            is_active=True,
        )
        self.db.add(membership)

        # Create Institution Partnership Relationship
        rel_res = await self.db.execute(
            select(InstitutionCompanyRelationship).where(
                InstitutionCompanyRelationship.institution_id == invitation.institution_id,
                InstitutionCompanyRelationship.company_id == company.id,
            )
        )
        rel = rel_res.scalar_one_or_none()
        if not rel:
            rel = InstitutionCompanyRelationship(
                institution_id=invitation.institution_id,
                company_id=company.id,
                invitation_id=invitation.id,
                partnership_status="APPROVED",
                approved_by_user_id=invitation.invited_by_user_id,
                partnership_tier="STANDARD",
            )
            self.db.add(rel)

        # Mark invitation as accepted
        invitation.status = "ACCEPTED"
        invitation.accepted_at = datetime.now(timezone.utc)
        await self.db.flush()

        # Create JWT access token
        access_token = create_access_token(
            subject=user.id,
            role=user.role,
            institution_id=user.institution_id,
        )

        return company, user, access_token

    async def submit_verification(
        self, company_id: int, submitted_by_user_id: int, payload: CompanyVerificationSubmit
    ) -> CompanyVerificationRequest:
        company = await self.get_company_by_id(company_id)
        if not company:
            raise NotFoundException("Company not found.")

        # Update company registration & pan
        company.registration_number = payload.registration_number.strip().upper()
        company.pan = payload.pan.strip().upper()
        if payload.gstin:
            company.gstin = payload.gstin.strip().upper()

        verification_req = CompanyVerificationRequest(
            company_id=company.id,
            submitted_by_user_id=submitted_by_user_id,
            status="UNDER_REVIEW",
            review_notes="Automated format checks executed upon submission.",
        )
        self.db.add(verification_req)
        await self.db.flush()

        # Run automated PAN format check (Indian Income Tax pattern: 5 letters, 4 digits, 1 letter)
        pan_valid = bool(re.match(r"^[A-Z]{5}[0-9]{4}[A-Z]$", payload.pan.strip().upper()))
        check_pan = CompanyVerificationCheck(
            verification_request_id=verification_req.id,
            check_type="PAN_FORMAT",
            is_passed=pan_valid,
            details={"pan": payload.pan.strip().upper(), "valid_format": pan_valid},
        )
        self.db.add(check_pan)

        # Run CIN format check (21 alphanumeric characters standard MCA format: U12345MH2020PTC123456)
        cin_valid = bool(re.match(r"^[A-Z][0-9]{5}[A-Z]{2}[0-9]{4}[A-Z]{3}[0-9]{6}$", payload.registration_number.strip().upper()))
        check_cin = CompanyVerificationCheck(
            verification_request_id=verification_req.id,
            check_type="CIN_FORMAT",
            is_passed=cin_valid,
            details={"cin": payload.registration_number.strip().upper(), "valid_format": cin_valid},
        )
        self.db.add(check_cin)

        if pan_valid and cin_valid:
            company.global_status = "VERIFIED"
            verification_req.status = "VERIFIED"
            verification_req.reviewed_at = datetime.now(timezone.utc)
        else:
            company.global_status = "UNDER_REVIEW"

        await self.db.flush()
        return verification_req

    async def approve_partnership(
        self, institution_id: int, company_id: int, approved_by_user_id: int, payload: PartnershipApprovalRequest
    ) -> InstitutionCompanyRelationship:
        rel_res = await self.db.execute(
            select(InstitutionCompanyRelationship).where(
                InstitutionCompanyRelationship.institution_id == institution_id,
                InstitutionCompanyRelationship.company_id == company_id,
            )
        )
        rel = rel_res.scalar_one_or_none()
        if not rel:
            rel = InstitutionCompanyRelationship(
                institution_id=institution_id,
                company_id=company_id,
                partnership_status="APPROVED" if payload.action == "APPROVE" else "REJECTED",
                partnership_tier=payload.partnership_tier,
                approved_by_user_id=approved_by_user_id,
            )
            self.db.add(rel)
        else:
            rel.partnership_status = "APPROVED" if payload.action == "APPROVE" else "REJECTED"
            rel.partnership_tier = payload.partnership_tier
            rel.approved_by_user_id = approved_by_user_id

        await self.db.flush()
        return rel

    async def invite_recruiter(
        self, company_id: int, institution_id: int, inviter_user: User, payload: RecruiterInviteRequest
    ) -> CompanyMembership:
        email = payload.email.strip().lower()

        # Check if user already exists
        user_res = await self.db.execute(select(User).where(User.email == email))
        user = user_res.scalar_one_or_none()
        if not user:
            user = User(
                email=email,
                password_hash=hash_password("TemporaryRecruiterPass123!"),
                full_name=payload.full_name.strip(),
                phone_number=payload.phone_number,
                institution_id=institution_id,
                role=UserRole.RECRUITER.value,
                is_active=True,
                is_verified=True,
            )
            self.db.add(user)
            await self.db.flush()

        # Check if already member
        mem_res = await self.db.execute(
            select(CompanyMembership).where(
                CompanyMembership.company_id == company_id,
                CompanyMembership.user_id == user.id,
            )
        )
        membership = mem_res.scalar_one_or_none()
        if membership:
            raise ConflictException("User is already a member of this company.")

        membership = CompanyMembership(
            company_id=company_id,
            user_id=user.id,
            company_role=payload.company_role,
            is_active=True,
        )
        self.db.add(membership)
        await self.db.flush()
        return membership

    async def create_direct_company(
        self, institution_id: int, creator_user: User, payload: CompanyDirectCreate
    ) -> Company:
        domain_name = self._extract_domain(payload.website)

        # Check existing company by domain or legal name
        company: Optional[Company] = None
        if domain_name:
            dom_res = await self.db.execute(
                select(CompanyDomain).options(selectinload(CompanyDomain.company)).where(CompanyDomain.domain_name == domain_name)
            )
            found_domain = dom_res.scalar_one_or_none()
            if found_domain:
                company = found_domain.company

        if not company:
            name_res = await self.db.execute(
                select(Company).where(Company.legal_name.ilike(payload.legal_name.strip()))
            )
            company = name_res.scalar_one_or_none()

        if not company:
            company = Company(
                legal_name=payload.legal_name.strip(),
                trade_name=payload.trade_name.strip() if payload.trade_name else None,
                website=payload.website.strip(),
                industry=payload.industry.strip(),
                description=payload.description,
                global_status="VERIFIED",
            )
            self.db.add(company)
            await self.db.flush()

            if domain_name:
                company_domain = CompanyDomain(
                    company_id=company.id,
                    domain_name=domain_name,
                    is_primary=True,
                )
                self.db.add(company_domain)
                await self.db.flush()

        # Create or update relationship with institution
        rel_res = await self.db.execute(
            select(InstitutionCompanyRelationship).where(
                InstitutionCompanyRelationship.institution_id == institution_id,
                InstitutionCompanyRelationship.company_id == company.id,
            )
        )
        rel = rel_res.scalar_one_or_none()
        if not rel:
            rel = InstitutionCompanyRelationship(
                institution_id=institution_id,
                company_id=company.id,
                partnership_status="APPROVED",
                approved_by_user_id=creator_user.id,
                partnership_tier=payload.partnership_tier,
            )
            self.db.add(rel)
        else:
            rel.partnership_status = "APPROVED"
            rel.partnership_tier = payload.partnership_tier
            rel.approved_by_user_id = creator_user.id

        await self.db.flush()

        # If portal login requested and contact email provided, create company admin user
        if payload.create_portal_login and payload.contact_email and payload.login_password:
            email = payload.contact_email.strip().lower()
            u_res = await self.db.execute(select(User).where(User.email == email))
            existing_user = u_res.scalar_one_or_none()
            if not existing_user:
                recruiter_user = User(
                    email=email,
                    password_hash=hash_password(payload.login_password),
                    full_name=payload.contact_person.strip() if payload.contact_person else f"{company.legal_name} Recruiter",
                    phone_number=payload.contact_phone,
                    institution_id=institution_id,
                    role=UserRole.COMPANY_ADMIN.value,
                    is_active=True,
                    is_verified=True,
                )
                self.db.add(recruiter_user)
                await self.db.flush()

                membership = CompanyMembership(
                    company_id=company.id,
                    user_id=recruiter_user.id,
                    company_role="COMPANY_ADMIN",
                    is_active=True,
                )
                self.db.add(membership)
                await self.db.flush()

        await self.db.refresh(company)
        return company

    async def grant_portal_access(
        self, institution_id: int, company_id: int, inviter_user: User, payload: CompanyGrantAccessRequest
    ) -> Dict[str, Any]:
        company = await self.get_company_by_id(company_id)
        if not company:
            raise NotFoundException("Company not found.")

        email = payload.contact_email.strip().lower()

        if payload.password and not payload.send_invite_only:
            # Create or update user directly
            u_res = await self.db.execute(select(User).where(User.email == email))
            user = u_res.scalar_one_or_none()
            if not user:
                user = User(
                    email=email,
                    password_hash=hash_password(payload.password),
                    full_name=payload.contact_person.strip(),
                    institution_id=institution_id,
                    role=UserRole.COMPANY_ADMIN.value,
                    is_active=True,
                    is_verified=True,
                )
                self.db.add(user)
                await self.db.flush()
            else:
                user.role = UserRole.COMPANY_ADMIN.value
                user.password_hash = hash_password(payload.password)
                user.is_active = True
                await self.db.flush()

            # Membership
            mem_res = await self.db.execute(
                select(CompanyMembership).where(
                    CompanyMembership.company_id == company_id,
                    CompanyMembership.user_id == user.id,
                )
            )
            if not mem_res.scalar_one_or_none():
                membership = CompanyMembership(
                    company_id=company_id,
                    user_id=user.id,
                    company_role="COMPANY_ADMIN",
                    is_active=True,
                )
                self.db.add(membership)
                await self.db.flush()

            return {
                "success": True,
                "mode": "SELF_SERVE",
                "message": f"Portal access credentials granted to {email}.",
                "email": email,
            }
        else:
            # Generate single-use invitation token
            raw_token = secrets.token_urlsafe(32)
            token_hash = self._hash_token(raw_token)
            expires_at = datetime.now(timezone.utc) + timedelta(days=7)

            invitation = CompanyInvitation(
                institution_id=institution_id,
                company_name=company.legal_name,
                contact_email=email,
                contact_person=payload.contact_person,
                invitation_token_hash=token_hash,
                status="PENDING",
                invited_by_user_id=inviter_user.id,
                expires_at=expires_at,
            )
            self.db.add(invitation)
            await self.db.flush()

            return {
                "success": True,
                "mode": "INVITED",
                "invitation_token": raw_token,
                "invite_url": f"/invite/{raw_token}",
                "message": f"Invitation link generated for {email}.",
            }

    async def list_companies(
        self, institution_id: int, status_filter: Optional[str] = None
    ) -> List[Tuple[Company, InstitutionCompanyRelationship]]:
        query = (
            select(Company, InstitutionCompanyRelationship)
            .join(InstitutionCompanyRelationship, InstitutionCompanyRelationship.company_id == Company.id)
            .where(InstitutionCompanyRelationship.institution_id == institution_id)
        )
        if status_filter:
            query = query.where(InstitutionCompanyRelationship.partnership_status == status_filter)

        query = query.order_by(Company.legal_name.asc())
        res = await self.db.execute(query)
        return list(res.all())

    async def get_company_by_id(self, company_id: int) -> Optional[Company]:
        res = await self.db.execute(select(Company).where(Company.id == company_id))
        return res.scalar_one_or_none()

    async def get_company_extra_info(self, company_id: int, institution_id: int) -> Dict[str, Any]:
        from app.modules.drives.models import PlacementDrive

        # Check active recruiter membership
        mem_res = await self.db.execute(
            select(User)
            .join(CompanyMembership, CompanyMembership.user_id == User.id)
            .where(CompanyMembership.company_id == company_id, CompanyMembership.is_active == True)
        )
        recruiter_user = mem_res.scalars().first()

        # Check pending invitation if no user
        inv_email = None
        inv_person = None
        if not recruiter_user:
            inv_res = await self.db.execute(
                select(CompanyInvitation)
                .where(CompanyInvitation.institution_id == institution_id)
                .order_by(CompanyInvitation.id.desc())
            )
            inv = inv_res.scalars().first()
            if inv:
                inv_email = inv.contact_email
                inv_person = inv.contact_person

        # Count drives
        drive_res = await self.db.execute(
            select(func.count(PlacementDrive.id))
            .where(PlacementDrive.company_id == company_id, PlacementDrive.institution_id == institution_id)
        )
        drives_count = drive_res.scalar() or 0

        has_active_recruiter = recruiter_user is not None
        mode = "SELF_SERVE" if has_active_recruiter else "MANAGED"
        contact_person = recruiter_user.full_name if recruiter_user else inv_person
        contact_email = recruiter_user.email if recruiter_user else inv_email
        contact_phone = recruiter_user.phone_number if recruiter_user else None

        return {
            "has_active_recruiter": has_active_recruiter,
            "mode": mode,
            "contact_person": contact_person,
            "contact_email": contact_email,
            "contact_phone": contact_phone,
            "active_drives_count": drives_count,
        }

    async def log_candidate_access(
        self,
        recruiter_user_id: int,
        student_profile_id: int,
        access_type: str,
        drive_id: Optional[int] = None,
        ip_address: Optional[str] = None,
    ) -> CandidateDataAccessLog:
        log_entry = CandidateDataAccessLog(
            recruiter_user_id=recruiter_user_id,
            student_profile_id=student_profile_id,
            drive_id=drive_id,
            access_type=access_type,
            ip_address=ip_address,
        )
        self.db.add(log_entry)
        await self.db.flush()
        return log_entry

    async def get_access_logs(
        self, company_id: int, drive_id: Optional[int] = None
    ) -> List[CandidateDataAccessLog]:
        query = (
            select(CandidateDataAccessLog)
            .options(
                selectinload(CandidateDataAccessLog.recruiter),
                selectinload(CandidateDataAccessLog.student),
            )
            .join(CompanyMembership, CompanyMembership.user_id == CandidateDataAccessLog.recruiter_user_id)
            .where(CompanyMembership.company_id == company_id)
        )
        if drive_id:
            query = query.where(CandidateDataAccessLog.drive_id == drive_id)

        query = query.order_by(CandidateDataAccessLog.created_at.desc()).limit(100)
        res = await self.db.execute(query)
        return list(res.scalars().all())