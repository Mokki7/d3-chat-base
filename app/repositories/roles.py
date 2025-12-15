from sqlalchemy import select
from app.models.role import Role

async def get_default_role_id(session):
    q = await session.execute(select(Role.id).where(Role.name == "user"))
    rid = q.scalar_one_or_none()
    if not rid:
        raise RuntimeError("Role 'user' not seeded")
    return rid

async def get_role_name(session, user):
    if not user or not getattr(user, "role_id", None):
        return None
    q = await session.execute(select(Role.name).where(Role.id == user.role_id))
    return q.scalar_one_or_none()
