import argparse
import asyncio
from pathlib import Path
import sys

backend_dir = Path(__file__).resolve().parent.parent
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

from sqlalchemy import select
from app.core.permissions import UserRole
from app.core.security import hash_password
from app.database.session import AsyncSessionLocal
from app.modules.auth.models import User
from app.modules.institutions.models import Institution


async def main():
    parser = argparse.ArgumentParser(description="Create or assign Head TPO (Institution Admin) for an institution")
    parser.add_argument("--institution-id", type=int, help="Institution ID (e.g. 7)")
    parser.add_argument("--institution-name", type=str, help="Institution name or partial search")
    parser.add_argument("--email", required=True, help="TPO Officer email address")
    parser.add_argument("--password", required=True, help="TPO Officer login password")
    parser.add_argument("--name", default="Head Placement Officer", help="TPO Officer full name")
    args = parser.parse_args()

    async with AsyncSessionLocal() as session:
        # Find institution
        inst = None
        if args.institution_id:
            res = await session.execute(select(Institution).where(Institution.id == args.institution_id))
            inst = res.scalar_one_or_none()
        elif args.institution_name:
            res = await session.execute(select(Institution).where(Institution.name.ilike(f"%{args.institution_name}%")))
            inst = res.scalars().first()
        else:
            # Show list of available institutions
            res = await session.execute(select(Institution).order_by(Institution.id.asc()))
            institutions = res.scalars().all()
            print("\nPlease specify --institution-id or --institution-name. Available institutions:")
            for i in institutions:
                print(f"  ID: {i.id} | Name: {i.name} | Code: {i.code}")
            return

        if not inst:
            print(f"Error: Institution not found.")
            return

        # Check existing user
        res = await session.execute(select(User).where(User.email == args.email.lower()))
        existing = res.scalar_one_or_none()

        if existing:
            existing.institution_id = inst.id
            existing.role = UserRole.INSTITUTION_ADMIN.value
            existing.password_hash = hash_password(args.password)
            existing.full_name = args.name
            existing.is_active = True
            existing.is_verified = True
            print(f"Successfully updated existing user '{args.email}' as Head TPO for {inst.name} (ID: {inst.id})")
        else:
            tpo_user = User(
                email=args.email.lower(),
                password_hash=hash_password(args.password),
                full_name=args.name,
                role=UserRole.INSTITUTION_ADMIN.value,
                institution_id=inst.id,
                is_active=True,
                is_verified=True,
            )
            session.add(tpo_user)
            print(f"Successfully created new Head TPO user '{args.email}' for {inst.name} (ID: {inst.id})")

        await session.commit()
        print("\n=======================================================")
        print("TPO Account Ready!")
        print(f"  Institution: {inst.name} (ID: {inst.id})")
        print(f"  Role:        INSTITUTION_ADMIN (Full Portal Responsibility)")
        print(f"  Login Email: {args.email}")
        print("=======================================================")


if __name__ == "__main__":
    asyncio.run(main())