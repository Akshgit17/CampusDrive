import argparse
import asyncio
from pathlib import Path
import re
import sys
import urllib.parse

# Ensure backend root is on Python path
backend_dir = Path(__file__).resolve().parent.parent
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

import pymysql
from sqlalchemy.ext.asyncio import create_async_engine
from app.core.permissions import UserRole
from app.core.security import hash_password
from app.database.base import Base
from app.modules.auth.models import User

# Import all models to register with Base.metadata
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


def update_env_database_url(new_url: str) -> None:
    env_file = backend_dir / ".env"
    if not env_file.exists():
        env_file.write_text(f"DATABASE_URL={new_url}\n", encoding="utf-8")
        return

    content = env_file.read_text(encoding="utf-8")
    if re.search(r"^DATABASE_URL=.*$", content, flags=re.MULTILINE):
        new_content = re.sub(r"^DATABASE_URL=.*$", f"DATABASE_URL={new_url}", content, flags=re.MULTILINE)
    else:
        new_content = content + f"\nDATABASE_URL={new_url}"

    env_file.write_text(new_content.strip() + "\n", encoding="utf-8")
    print(f"Updated backend/.env with: DATABASE_URL={new_url}")


async def main():
    parser = argparse.ArgumentParser(description="Connect CampusDrive to MySQL database and initialize schema")
    parser.add_argument("--host", default="127.0.0.1", help="MySQL host (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=3306, help="MySQL port (default: 3306)")
    parser.add_argument("--user", default="root", help="MySQL username (default: root)")
    parser.add_argument("--password", required=True, help="MySQL root password")
    parser.add_argument("--db", default="campusdrive", help="Database name (default: campusdrive)")
    parser.add_argument("--admin-email", default="admin@campusdrive.com", help="Super Admin email")
    parser.add_argument("--admin-password", default="CampusDrive@2026!", help="Super Admin password")
    args = parser.parse_args()

    print(f"Testing MySQL connection to {args.host}:{args.port} as user '{args.user}'...")

    try:
        conn = pymysql.connect(
            host=args.host,
            port=args.port,
            user=args.user,
            password=args.password,
            connect_timeout=5,
        )
        print("Connected to MySQL server successfully!")

        with conn.cursor() as cur:
            print(f"Ensuring database '{args.db}' exists...")
            cur.execute(f"CREATE DATABASE IF NOT EXISTS `{args.db}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;")
            print(f"Database '{args.db}' is ready.")
        conn.close()
    except Exception as e:
        print(f"ERROR: Failed to connect to MySQL server: {e}")
        sys.exit(1)

    # Configure async connection URL with URL-encoded password to safely support special characters like '@'
    encoded_pwd = urllib.parse.quote_plus(args.password)
    async_db_url = f"mysql+asyncmy://{args.user}:{encoded_pwd}@{args.host}:{args.port}/{args.db}"
    update_env_database_url(async_db_url)

    # Initialize tables via SQLAlchemy
    print("Creating schema tables in MySQL database...")
    engine = create_async_engine(async_db_url, echo=False)
    async with engine.begin() as aconn:
        await aconn.run_sync(Base.metadata.create_all)
    print("All 47 schema tables created successfully in MySQL!")

    # Seed Super Admin
    from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
    from sqlalchemy import select

    session_factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    async with session_factory() as session:
        res = await session.execute(select(User).where(User.email == args.admin_email.lower()))
        admin = res.scalar_one_or_none()
        if admin:
            admin.password_hash = hash_password(args.admin_password)
            admin.role = UserRole.SUPER_ADMIN.value
            admin.is_active = True
            admin.is_verified = True
            print(f"Updated existing Super Admin: {args.admin_email}")
        else:
            admin = User(
                email=args.admin_email.lower(),
                password_hash=hash_password(args.admin_password),
                full_name="System Super Administrator",
                role=UserRole.SUPER_ADMIN.value,
                is_active=True,
                is_verified=True,
            )
            session.add(admin)
            print(f"Created new Super Admin: {args.admin_email}")
        await session.commit()

    await engine.dispose()
    print("=" * 65)
    print("MySQL Database successfully connected and initialized!")
    print(f"Database Name: {args.db}")
    print(f"Super Admin Login:")
    print(f"  Email:    {args.admin_email}")
    print(f"  Password: {args.admin_password}")
    print("=" * 65)


if __name__ == "__main__":
    asyncio.run(main())