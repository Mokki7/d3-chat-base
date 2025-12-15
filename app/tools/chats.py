from __future__ import annotations
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.chat import Chat
from app.repositories.chat_repo import get_chat_owned
from app.repositories.message_repo import save_user_message, save_assistant_message

async def get_chat(session: AsyncSession, chat_id: Optional[str], user_id: Optional[str]) -> Optional[Chat]:
    if not (chat_id and user_id): return None
    return await get_chat_owned(session, chat_id, user_id)

async def save_incoming(session: AsyncSession, chat: Optional[Chat], user_id: Optional[str], text: str) -> Optional[str]:
    if not(chat and user_id): return None
    return await save_user_message(session, chat.id, user_id, text)

async def save_outgoing(session: AsyncSession, chat: Optional[Chat], text: str, *, collection: Optional[str], sources: list[str], model: str, think: Optional[str] = None):
    if not chat: return
    meta = {"model": model}
    if think: meta["think"] = think
    await save_assistant_message(session, chat.id, text, collection_name=collection, sources=sources, extra_meta=meta)
