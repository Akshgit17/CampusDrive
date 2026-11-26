from enum import Enum
from typing import Dict, Set


class UserRole(str, Enum):
    SUPER_ADMIN = "SUPER_ADMIN"
    INSTITUTION_ADMIN = "INSTITUTION_ADMIN"
    PLACEMENT_OFFICER = "PLACEMENT_OFFICER"
    FACULTY_COORDINATOR = "FACULTY_COORDINATOR"
    STUDENT = "STUDENT"
    COMPANY_ADMIN = "COMPANY_ADMIN"
    RECRUITER = "RECRUITER"


class Permission(str, Enum):
    # Platform management
    MANAGE_INSTITUTIONS = "manage:institutions"
    VIEW_PLATFORM_AUDIT = "view:platform_audit"

    # College administration
    MANAGE_DEPARTMENTS = "manage:departments"
    MANAGE_BATCHES = "manage:batches"
    MANAGE_COLLEGE_USERS = "manage:college_users"
    CONFIGURE_POLICIES = "configure:policies"

    # Placement operations
    INVITE_COMPANIES = "invite:companies"
    MANAGE_DRIVES = "manage:drives"
    EVALUATE_ELIGIBILITY = "evaluate:eligibility"
    OVERRIDE_ELIGIBILITY = "override:eligibility"
    SCHEDULE_INTERVIEWS = "schedule:interviews"
    MARK_INTERVIEW_ATTENDANCE = "mark:interview_attendance"
    ISSUE_OFFERS = "issue:offers"

    # Academic verification
    VERIFY_STUDENT_MARKS = "verify:student_marks"
    VIEW_DEPT_STUDENTS = "view:dept_students"

    # Student capabilities
    VIEW_OPPORTUNITIES = "view:opportunities"
    APPLY_DRIVE = "apply:drive"
    SIMULATE_POLICY = "simulate:policy"
    RESPOND_OFFER = "respond:offer"

    # Recruiter capabilities
    VIEW_ASSIGNED_CANDIDATES = "view:assigned_candidates"
    SUBMIT_ROUND_FEEDBACK = "submit:round_feedback"


ROLE_PERMISSIONS: Dict[UserRole, Set[Permission]] = {
    UserRole.SUPER_ADMIN: {
        Permission.MANAGE_INSTITUTIONS,
        Permission.VIEW_PLATFORM_AUDIT,
    },
    UserRole.INSTITUTION_ADMIN: {
        Permission.MANAGE_DEPARTMENTS,
        Permission.MANAGE_BATCHES,
        Permission.MANAGE_COLLEGE_USERS,
        Permission.CONFIGURE_POLICIES,
        Permission.INVITE_COMPANIES,
        Permission.MANAGE_DRIVES,
        Permission.ISSUE_OFFERS,
    },
    UserRole.PLACEMENT_OFFICER: {
        Permission.INVITE_COMPANIES,
        Permission.MANAGE_DRIVES,
        Permission.EVALUATE_ELIGIBILITY,
        Permission.OVERRIDE_ELIGIBILITY,
        Permission.SCHEDULE_INTERVIEWS,
        Permission.MARK_INTERVIEW_ATTENDANCE,
        Permission.ISSUE_OFFERS,
        Permission.VERIFY_STUDENT_MARKS,
    },
    UserRole.FACULTY_COORDINATOR: {
        Permission.VIEW_DEPT_STUDENTS,
        Permission.VERIFY_STUDENT_MARKS,
        Permission.MARK_INTERVIEW_ATTENDANCE,
    },
    UserRole.STUDENT: {
        Permission.VIEW_OPPORTUNITIES,
        Permission.APPLY_DRIVE,
        Permission.SIMULATE_POLICY,
        Permission.RESPOND_OFFER,
    },
    UserRole.COMPANY_ADMIN: {
        Permission.VIEW_ASSIGNED_CANDIDATES,
        Permission.SUBMIT_ROUND_FEEDBACK,
    },
    UserRole.RECRUITER: {
        Permission.VIEW_ASSIGNED_CANDIDATES,
        Permission.SUBMIT_ROUND_FEEDBACK,
    },
}