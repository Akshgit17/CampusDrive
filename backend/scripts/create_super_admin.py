import argparse
import asyncio
from pathlib import Path
import sys

# Ensure backend root is on Python path
backend_dir = Path(__file__).resolve().parent.parent
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

from sqlalchemy import select
from app.core.config import get_settings
from app.core.permissions import UserRole
from app.core.security import hash_password
from app.database.base import Base
from app.database.session import AsyncSessionLocal, engine
from app.modules.auth.models import User

# Ensure all models are imported so Base.metadata is complete
import app.modules.institutions.models
import app.modules.students.models
import app.modules.companies.models
import app.modules.drives.models
import app.modules.policies.models
import app.modules.applications.models
import app.modules.rounds.models
import app.modules.interviews.models
import app.modules.offers.models
import app.modules.notifications.models
import app.modules.audit.models


async def create_super_admin(email: str, password: str, full_name: str) -> None:
    settings = get_settings()
    print(f"Connecting to database: {settings.database_url.split('@')[-1] if '@' in settings.database_url else settings.database_url}")

    # Ensure tables exist
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with AsyncSessionLocal() as session:
        result = await session.execute(select(User).where(User.email == email.lower()))
        existing_user = result.scalar_one_or_none()

        if existing_user:
            print(f"Super Admin user '{email}' already exists. Updating credentials and active status...")
            existing_user.password_hash = hash_password(password)
            existing_user.full_name = full_name
            existing_user.role = UserRole.SUPER_ADMIN.value
            existing_user.is_active = True
            existing_user.is_verified = True
            await session.commit()
            print(f"Super Admin user '{email}' successfully updated.")
        else:
            print(f"Creating new Super Admin user: {email}")
            user = User(
                email=email.lower(),
                password_hash=hash_password(password),
                full_name=full_name,
                role=UserRole.SUPER_ADMIN.value,
                is_active=True,
                is_verified=True,
            )
            session.add(user)
            await session.commit()
            print(f"Super Admin user '{email}' successfully created with ID: {user.id}")

    await engine.dispose()
    print("=" * 60)
    print("Super Admin Credentials:")
    print(f"  Email:    {email}")
    print(f"  Password: {password}")
    print(f"  Role:     SUPER_ADMIN")
    print("=" * 60)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Create or update the Super Admin user in CampusDrive")
    parser.add_argument("--email", default="admin@campusdrive.com", help="Super Admin email (default: admin@campusdrive.com)")
    parser.add_argument("--password", default="CampusDrive@2026!", help="Super Admin password (default: CampusDrive@2026!)")
    parser.add_argument("--name", default="System Super Administrator", help="Super Admin full name")
    args = parser.parse_args()

    asyncio.run(create_super_admin(args.email, args.password, args.name))