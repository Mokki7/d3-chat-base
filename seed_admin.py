import asyncio
import uuid

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.db.session import AsyncSessionLocal, engine
from app.models.user import User
from app.models.role import Role
from app.core.security import hash_password


async def seed():
    async with AsyncSessionLocal() as session:
        q = await session.execute(select(Role).where(Role.name == "admin"))
        role = q.scalars().first()
        if not role:
            role = Role(
                id=str(uuid.uuid4()),
                name="admin",
                collection_name="admin",
                description="Администратор системы",
            )
            session.add(role)
            await session.commit()
            print("Создана роль admin:", role.id)
        else:
            print("Роль admin уже существует:", role.id)

        q = await session.execute(select(User).where(User.email == "admin@kmg.kz"))
        user = q.scalars().first()
        if not user:
            user = User(
                id=str(uuid.uuid4()),
                email="admin@kmg.kz",
                hashed_password=hash_password("adminpass1"),
                full_name="Super Admin",
                role_id=role.id,
                is_active=True,
            )
            session.add(user)
            await session.commit()
            print("Создан пользователь admin@kmg.kz с паролем adminpass1")
        else:
            print("Пользователь admin@kmg.kz уже существует")

    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(seed())
