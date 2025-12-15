from __future__ import annotations
import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import insert, select
from app.models.chat import Chat

async def create_chat(session: AsyncSession, owner_id: str, title: str = "Новый чат") -> str:
    cid = str(uuid.uuid4())
    stmt = insert(Chat).values(
        id=cid, owner_id=owner_id, title=title,
        created_at=datetime.utcnow(), updated_at=datetime.utcnow()
    )
    await session.execute(stmt)
    await session.commit()
    return cid

async def get_chat_owned(session: AsyncSession, chat_id: str, owner_id: str) -> Optional[Chat]:
    q = await session.execute(
        select(Chat).where(Chat.id == chat_id, Chat.owner_id == owner_id)
    )
    return q.scalars().first()

