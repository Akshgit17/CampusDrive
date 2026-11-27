import asyncio
from pathlib import Path
import sys

# Ensure backend root is on Python path
backend_dir = Path(__file__).resolve().parent.parent
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

from sqlalchemy.ext.asyncio import create_async_engine
from app.core.config import get_settings
from app.database.base import Base

# Import all entity models to register metadata
from app.modules.auth.models import User, UserSession
from app.modules.institutions.models import (
    AcademicBatch,
    DegreeProgram,
    Department,
    FacultyDepartmentMapping,
    Institution,
)
from app.modules.students.models import (
    AcademicRecord,
    ProfileChangeRequest,
    SemesterResult,
    StudentDocument,
    StudentProfile,
)
from app.modules.companies.models import (
    Company,
    CompanyMembership,
    InstitutionCompanyRelationship,
)
from app.modules.drives.models import (
    DriveDocument,
    DriveEligibleBatch,
    DriveRecruiter,
    JobPosition,
    PlacementDrive,
)
from app.modules.imports.models import ImportBatch
from app.modules.eligibility.models import (
    EligibilityEvaluation,
    EligibilityEvaluationCriteriaResult,
    EligibilityOverride,
    EligibilityRule,
    EligibilityRuleVersion,
)
from app.modules.policies.models import (
    PlacementPolicy,
    PolicyTierBand,
    StudentPlacementStatus,
)
from app.modules.applications.models import Application, ApplicationStageHistory
from app.modules.rounds.models import CandidateRoundResult, RecruitmentRound
from app.modules.interviews.models import (
    InterviewCandidate,
    InterviewSession,
    InterviewVenue,
)
from app.modules.offers.models import JoiningRecord, Offer, OfferPackageComponent
from app.modules.notifications.models import Notification
from app.modules.audit.models import AuditLog


async def initialize_schema(database_url: str | None = None) -> None:
    settings = get_settings()
    target_url = database_url or settings.database_url
    print(f"Connecting to database: {target_url.split('@')[-1] if '@' in target_url else target_url}")

    engine = create_async_engine(target_url, echo=False)
    async with engine.begin() as conn:
        print("Creating all schema tables...")
        await conn.run_sync(Base.metadata.create_all)
        print("Schema initialized successfully. Zero dummy data inserted.")
    await engine.dispose()


if __name__ == "__main__":
    db_url = sys.argv[1] if len(sys.argv) > 1 else None
    asyncio.run(initialize_schema(db_url))


    