"""
seed.py – Database seeding script for Qanoon Agahi.

Creates the database tables and seeds a default admin user.
Run with:  python seed.py
"""

from __future__ import annotations

import asyncio
import uuid
from datetime import datetime, timezone
from pathlib import Path

import bcrypt
from rich.console import Console
from sqlalchemy import select

from database import User, AsyncSessionLocal, init_db

console = Console()


# ── Password Hashing ────────────────────────────────────────────────────────
def get_password_hash(password: str) -> str:
    """Hash a plain password with bcrypt."""
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


async def seed_admin() -> None:
    """Seed the database with a default admin user if one does not already exist."""
    console.print("[bold cyan]Initializing Qanoon Agahi database...[/bold cyan]")
    await init_db()
    console.print("[green]Database tables created.[/green]")

    async with AsyncSessionLocal() as session:
        # Check if the admin user already exists
        result = await session.execute(
            select(User).where(User.email == "admin@qanoonagahi.pk")
        )
        existing_admin = result.scalars().first()

        if existing_admin:
            console.print("[bold yellow]Default admin user already exists. Skipping...[/bold yellow]")
            return

        # Create the default admin user
        admin_user = User(
            id=str(uuid.uuid4()),
            email="admin@qanoonagahi.pk",
            full_name="System Administrator",
            hashed_password=get_password_hash("admin123"),
            role="admin",
            is_active=True,
            is_verified=True,
            created_at=datetime.now(timezone.utc),
        )

        session.add(admin_user)
        await session.commit()
        console.print("[bold green]Default admin user created successfully![/bold green]")
        console.print("[dim]   Email: admin@qanoonagahi.pk[/dim]")
        console.print("[dim]   Password: admin123[/dim]")
        console.print("[dim yellow]   Change this password in production![/dim yellow]")


if __name__ == "__main__":
    asyncio.run(seed_admin())
