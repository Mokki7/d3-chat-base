from typing import List
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, update, delete, insert, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from app.db.session import get_session
from app.core.deps import admin_required
from app.core.security import hash_password
from app.models.user import User
from app.models.role import Role
from app.schemas.admin import AdminUserCreateIn, AdminUserUpdateIn, AdminUserOut, AdminUserPageOut

router = APIRouter(prefix="/admin/users", tags=["admin:users"])


def _to_user_out(u: User) -> AdminUserOut:
    return AdminUserOut(
        id=u.id,
        email=u.email,
        full_name=u.full_name,
        is_active=u.is_active,
        role_id=u.role_id,
        role=u.role_obj.name if getattr(u, "role_obj", None) else None,
    )


@router.post("/", response_model=AdminUserOut)
async def create_user(
    body: AdminUserCreateIn,
    _=Depends(admin_required),
    session: AsyncSession = Depends(get_session),
):
    q = await session.execute(select(User.id).where(User.email == body.email))
    if q.scalar_one_or_none():
        raise HTTPException(400, "Email already exists")

    role_id = body.role_id
    if role_id:
        qr = await session.execute(select(Role.id).where(Role.id == role_id))
        if qr.scalar_one_or_none() is None:
            raise HTTPException(400, "Role not found")

    stmt = (
        insert(User)
        .values(
            email=body.email,
            hashed_password=hash_password(body.password),
            full_name=body.full_name or "",
            role_id=role_id,
            is_active=True,
        )
        .returning(User.id)
    )
    res = await session.execute(stmt)
    new_id = res.scalar_one()
    await session.commit()

    ures = await session.execute(
        select(User)
        .options(selectinload(User.role_obj))
        .where(User.id == new_id)
    )
    u = ures.scalars().first()
    return _to_user_out(u)


@router.get("/", response_model=AdminUserPageOut)
async def list_users(
    _=Depends(admin_required),
    session: AsyncSession = Depends(get_session),
    limit: int = Query(25, ge=1, le=200),
    offset: int = Query(0, ge=0),
    search: str | None = Query(None),
    q: str | None = Query(None),
    role: str | None = Query(None),
):
    needle = search or q
    base = select(User).options(selectinload(User.role_obj))
    if needle:
        ilike = f"%{needle}%"
        base = base.where((User.email.ilike(ilike)) | (User.full_name.ilike(ilike)))
    if role:
        qr = await session.execute(select(Role.id).where(Role.name == role))
        role_id = qr.scalar_one_or_none() or role
        base = base.where(User.role_id == role_id)
    total_stmt = select(func.count()).select_from(base.subquery())
    total = (await session.execute(total_stmt)).scalar_one()
    stmt = base.order_by(User.created_at.desc()).limit(limit).offset(offset)
    rows = (await session.execute(stmt)).scalars().all()
    return AdminUserPageOut(
        total=total,
        limit=limit,
        offset=offset,
        items=[AdminUserOut(
            id=u.id,
            email=u.email,
            full_name=u.full_name,
            is_active=u.is_active,
            role_id=u.role_id,
            role=(u.role_obj.name if u.role_obj else None),
        ) for u in rows]
    )


@router.get("/{user_id}", response_model=AdminUserOut)
async def get_user(
    user_id: str,
    _=Depends(admin_required),
    session: AsyncSession = Depends(get_session),
):
    q = await session.execute(
        select(User)
        .options(selectinload(User.role_obj))
        .where(User.id == user_id)
    )
    u = q.scalars().first()
    if not u:
        raise HTTPException(404, "User not found")
    return _to_user_out(u)


@router.patch("/{user_id}", response_model=AdminUserOut)
async def update_user(
    user_id: str,
    body: AdminUserUpdateIn,
    _=Depends(admin_required),
    session: AsyncSession = Depends(get_session),
):
    values = {}
    if body.email is not None:
        q = await session.execute(select(User.id).where(User.email == body.email, User.id != user_id))
        if q.scalar_one_or_none():
            raise HTTPException(400, "Email already in use")
        values["email"] = body.email

    if body.full_name is not None:
        values["full_name"] = body.full_name

    if body.is_active is not None:
        values["is_active"] = body.is_active

    if body.role_id is not None:
        if body.role_id == "":
            values["role_id"] = None
        else:
            qr = await session.execute(select(Role.id).where(Role.id == body.role_id))
            if qr.scalar_one_or_none() is None:
                raise HTTPException(400, "Role not found")
            values["role_id"] = body.role_id

    if not values:
        raise HTTPException(400, "Nothing to update")

    await session.execute(update(User).where(User.id == user_id).values(**values))
    await session.commit()

    q = await session.execute(
        select(User)
        .options(selectinload(User.role_obj))
        .where(User.id == user_id)
    )
    u = q.scalars().first()
    if not u:
        raise HTTPException(404, "User not found")
    return _to_user_out(u)


@router.delete("/{user_id}", status_code=204)
async def delete_user(
    user_id: str,
    _=Depends(admin_required),
    session: AsyncSession = Depends(get_session),
):
    await session.execute(delete(User).where(User.id == user_id))
    await session.commit()
    return

