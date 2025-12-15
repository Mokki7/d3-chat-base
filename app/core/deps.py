from __future__ import annotations
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import joinedload
from app.db.session import get_session
from app.models.role import Role
from app.models.user import User
from app.core.security import decode_token

bearer = HTTPBearer(auto_error=False)

async def get_current_user(
    creds: HTTPAuthorizationCredentials = Depends(bearer),
    session: AsyncSession = Depends(get_session),
):
    if not creds:
        raise HTTPException(401, "Not authenticated")
    try:
        payload = decode_token(creds.credentials)
    except Exception:
        raise HTTPException(401, "Invalid token")

    user_id = payload.get("sub")

    res = await session.execute(
        select(User)
        .options(joinedload(User.role_obj))
        .where(User.id == user_id)
    )
    user = res.scalars().first()

    if not user or not user.is_active:
        raise HTTPException(401, "User inactive")
    return user

async def admin_required(user = Depends(get_current_user)):
    if not user.role_obj or (user.role_obj.name or "").strip().lower() != "admin":
        raise HTTPException(403, "Admin only")
    return user

async def resolve_role_and_collection(user, session: AsyncSession | None = None):
    if not user:
        return "guest", "default"

    role_name = "guest"
    collection_name = "default"

    if getattr(user, "role_id", None) and session is not None:
        res = await session.execute(select(Role).where(Role.id == user.role_id))
        role = res.scalars().first()
        if role:
            rn = (role.name or "").strip().lower()
            role_name = rn or "guest"
            collection_name = (role.collection_name or "").strip().lower() or "default"
    return role_name, collection_name
