from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, delete
from app.core.deps import get_current_user
from app.db.session import get_session
from app.models.user import User
from app.schemas.user import MeOut, UserUpdateIn, PasswordChangeIn
from app.core.security import verify_password, hash_password
from sqlalchemy.orm import selectinload

router = APIRouter(prefix="/users", tags=["users"])

@router.get("/me", response_model=MeOut)
async def me(user = Depends(get_current_user), session: AsyncSession = Depends(get_session)):
    from sqlalchemy.orm import selectinload

    q = await session.execute(
        select(User).options(selectinload(User.role_obj)).where(User.id == user.id)
    )
    u = q.scalars().first()

    return MeOut(
        id=u.id,
        email=u.email,
        full_name=u.full_name,
        role_id=u.role_id,
        role=u.role_obj.name if u.role_obj else None,
    )

@router.patch("/me", response_model=MeOut)
async def update_me(
    body: UserUpdateIn,
    user = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    if body.email and body.email != user.email:
        q = await session.execute(select(User.id).where(User.email == body.email))
        if q.scalar_one_or_none():
            raise HTTPException(400, "Email already in use")

    values = {}
    if body.email is not None:
        values["email"] = body.email
    if body.full_name is not None:
        values["full_name"] = body.full_name

    if values:
        await session.execute(update(User).where(User.id == user.id).values(**values))
        await session.commit()

    q = await session.execute(
        select(User)
        .options(selectinload(User.role_obj))
        .where(User.id == user.id)
    )
    u = q.scalars().first()

    return MeOut(
        id=u.id,
        email=u.email,
        full_name=u.full_name,
        role_id=u.role_id,
        role=u.role_obj.name if u.role_obj else None,
    )

@router.patch("/me/password", status_code=204)
async def change_password(
    body: PasswordChangeIn,
    user = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    if not verify_password(body.old_password, user.hashed_password):
        raise HTTPException(400, "Old password is incorrect")
    new_hash = hash_password(body.new_password)
    await session.execute(update(User).where(User.id == user.id).values(hashed_password=new_hash))
    await session.commit()
    return

@router.delete("/me", status_code=204)
async def delete_me(
    user = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    from app.models.chat import Chat
    await session.execute(delete(Chat).where(Chat.owner_id == user.id))
    await session.execute(delete(User).where(User.id == user.id))
    await session.commit()
    return

