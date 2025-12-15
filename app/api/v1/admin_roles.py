from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, delete, insert
from typing import List
from app.db.session import get_session
from app.core.deps import admin_required
from app.models.role import Role
from app.schemas.admin import RoleCreateIn, RoleUpdateIn, RoleOut

router = APIRouter(prefix="/admin/roles", tags=["admin:roles"])

@router.post("/", response_model=RoleOut)
async def create_role(
    body: RoleCreateIn,
    _=Depends(admin_required),
    session: AsyncSession = Depends(get_session),
):
    exists = await session.execute(select(Role).where(Role.name == body.name))
    if exists.scalars().first():
        raise HTTPException(400, "Role name already exists")

    stmt = insert(Role).values(
        name=body.name,
        collection_name=body.collection_name,
        description=body.description or "",
    ).returning(Role)
    res = await session.execute(stmt)
    role = res.scalar_one()
    await session.commit()
    return RoleOut(id=role.id, name=role.name, collection_name=role.collection_name, description=role.description)

@router.get("/", response_model=List[RoleOut])
async def list_roles(
    _=Depends(admin_required),
    session: AsyncSession = Depends(get_session),
):
    q = await session.execute(select(Role).order_by(Role.name))
    items = q.scalars().all()
    return [RoleOut(id=r.id, name=r.name, collection_name=r.collection_name, description=r.description) for r in items]

@router.patch("/{role_id}", response_model=RoleOut)
async def update_role(
    role_id: str,
    body: RoleUpdateIn,
    _=Depends(admin_required),
    session: AsyncSession = Depends(get_session),
):
    values = {}
    if body.name is not None:
        values["name"] = body.name
    if body.collection_name is not None:
        values["collection_name"] = body.collection_name
    if body.description is not None:
        values["description"] = body.description

    if not values:
        raise HTTPException(400, "Nothing to update")

    await session.execute(update(Role).where(Role.id == role_id).values(**values))
    await session.commit()

    q = await session.execute(select(Role).where(Role.id == role_id))
    r = q.scalars().first()
    if not r:
        raise HTTPException(404, "Role not found")
    return RoleOut(id=r.id, name=r.name, collection_name=r.collection_name, description=r.description)

@router.delete("/{role_id}", status_code=204)
async def delete_role(
    role_id: str,
    _=Depends(admin_required),
    session: AsyncSession = Depends(get_session),
):
    await session.execute(delete(Role).where(Role.id == role_id))
    await session.commit()
    return

