from __future__ import annotations
import uuid
from datetime import datetime
from typing import Any, Dict, Optional, Iterable, Sequence, Literal
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import insert, select, desc, update
from app.models.chat import Message
from app.core.logging import get_logger, init_logging

init_logging()
logger = get_logger("app.repositories.message_repo")

async def save_user_message(
    session: AsyncSession,
    chat_id: str,
    author_id: str,
    text: str,
    collection_name: Optional[str] = None,
    meta: Optional[dict] = None,
) -> str:

    logger.info(f"chat_id: {chat_id}")
    logger.info(f"author_id: {chat_id}")
    logger.info(f"text: {chat_id}")
    mid = str(uuid.uuid4())
    stmt = insert(Message).values(
        id=mid,
        chat_id=chat_id,
        author_id=author_id,
        role="user",
        content=text,
        collection_name=collection_name,
        meta=meta,
        created_at=datetime.utcnow(),
    )
    await session.execute(stmt)
    await session.commit()
    return mid

async def save_assistant_message(
    session: AsyncSession,
    chat_id: str,
    text: str,
    collection_name: Optional[str] = None,
    sources: Optional[Iterable[str]] = None,
    extra_meta: Optional[Dict[str, Any]] = None,
) -> str:
    mid = str(uuid.uuid4())
    meta: Dict[str, Any] = {}
    src_list = list(sources or [])
    if src_list:
        meta["sources"] = src_list
    if extra_meta:
        for k, v in extra_meta.items():
            if v is None:
                continue
            meta[k] = v
    meta_value: Optional[Dict[str, Any]] = meta or None
    stmt = insert(Message).values(
        id=mid,
        chat_id=chat_id,
        author_id=None,
        role="assistant",
        content=text,
        collection_name=collection_name,
        meta=meta_value,
        created_at=datetime.utcnow(),
    )
    await session.execute(stmt)
    await session.commit()
    return mid

async def list_messages(session: AsyncSession, chat_id: str):
    q = await session.execute(
        select(Message).where(Message.chat_id == chat_id).order_by(Message.created_at.asc())
    )
    res = list(q.scalars().all())
    return res

async def list_last_messages_by_role(
    session: AsyncSession,
    chat_id: str,
    role: Literal["assistant", "user"],
    limit: int,
    offset: int = 0,
    collection_name: str | None = None,
) -> Sequence[Message]:
    q = (
        select(Message)
        .where(Message.chat_id == chat_id, Message.role == role)
        .order_by(desc(Message.created_at))
        .limit(limit)
        .offset(offset)
    )
    if collection_name:
        q = q.where(Message.collection_name == collection_name)
    res = await session.execute(q)
    result = list(res.scalars().all())
    return result

async def list_last_messages(
    session: AsyncSession,
    chat_id: str,
    limit: int = 10
) -> Sequence[Message]:
    q = (
        select(Message)
        .where(Message.chat_id == chat_id)
        .order_by(desc(Message.created_at))
        .limit(limit)
    )
    res = await session.execute(q)
    result = list(res.scalars().all())
    return result

async def update_message_collection(
    session: AsyncSession,
    message_id: str,
    collection_name: str,
):
    stmt = (
        update(Message)
        .where(Message.id == message_id)
        .values(collection_name=collection_name)
    )
    await session.execute(stmt)
    await session.commit()