import asyncio
from getpass import getpass
from sqlalchemy import select

from app.database import async_session_maker
from app.auth import hash_password
from app.models.users import User as UserModel


class UserAlreadyExistsError(Exception):
    pass


async def create_admin():
    """Create a new admin user.

    Run from the project root:
        uv run python -m app.cli
    """
    email = input("Enter email: ")
    password = getpass("Enter password: ")
    async with async_session_maker() as db:
        stmt = select(UserModel).where(UserModel.email == email)
        user = await db.scalar(stmt)
        if user:
            raise UserAlreadyExistsError(f"User with email {email} already exists")
        new_admin = UserModel(
            email=email,
            hashed_password=hash_password(password),
            role="admin"
        )
        db.add(new_admin)
        await db.commit()
        print(f"New admin successfully created")


if __name__ == '__main__':
    asyncio.run(create_admin())
