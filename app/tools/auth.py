from __future__ import annotations
from typing import Optional, Tuple
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from app.core.security import decode_token
from app.models.user import User

async def resolve_user_from_token(session: AsyncSession, token: Optional[str]) -> Tuple[Optional[User], bool]:
    if not token:
        return None, False
    try:
        user_id = decode_token(token).get("sub")
        if not user_id:
            return None, False
        q = await session.execute(
            select(User).options(selectinload(User.role_obj)).where(User.id == user_id)
        )
        user = q.scalars().first()
        is_admin = bool(user and user.role_obj and user.role_obj.name == "admin")
        return user, is_admin
    except Exception:
        return None, False
