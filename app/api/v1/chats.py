from typing import List
import uuid
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import delete, desc, func, select
from app.core.deps import get_current_user
from app.db.session import get_session
from app.models.chat import Chat, Message
from app.schemas.chat import ChatCreateIn, ChatOut, MessageOut, ChatListItem

router = APIRouter(prefix="/chats", tags=["chats"])

@router.post("/", response_model=ChatOut)
async def create_chat(
    body: ChatCreateIn,
    user=Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    chat = Chat(id=str(uuid.uuid4()), owner_id=user.id, title=body.title or "Новый чат")
    session.add(chat)
    await session.commit()
    return ChatOut(id=chat.id, title=chat.title)

@router.get("/{chat_id}/messages", response_model=list[MessageOut])
async def list_messages(
    chat_id: str,
    user=Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    q = await session.execute(select(Chat).where(Chat.id == chat_id, Chat.owner_id == user.id))
    chat = q.scalars().first()
    if not chat:
        raise HTTPException(404, "Chat not found")

    q = await session.execute(select(Message).where(Message.chat_id == chat_id).order_by(Message.created_at))
    msgs = q.scalars().all()
    out: list[MessageOut] = []
    for m in msgs:
        meta = m.meta or {}
        out.append(
            MessageOut(
                id=m.id,
                role=m.role,
                content=m.content,
                created_at=m.created_at,
                collection_name=m.collection_name,
                meta=meta or None,
                think=meta.get("think") if m.role == "assistant" else None,
            )
        )
    return out


@router.get("/", response_model=List[ChatListItem]) 
async def list_chats(
    user = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
):
    msg_with_rank = (
        select(
            Message.chat_id,
            Message.content.label("last_content"),
            Message.created_at.label("last_created_at"),
            func.row_number().over(
                partition_by=Message.chat_id,
                order_by=Message.created_at.desc()
            ).label("rnk")
        ).subquery()
    )

    last_msg_subq = (
        select(
            msg_with_rank.c.chat_id,
            msg_with_rank.c.last_content,
            msg_with_rank.c.last_created_at,
        )
        .where(msg_with_rank.c.rnk == 1)
        .subquery()
    )

    q = (
        select(
            Chat.id,
            Chat.title,
            Chat.created_at,
            Chat.updated_at,
            last_msg_subq.c.last_content,
            last_msg_subq.c.last_created_at,
        )
        .outerjoin(last_msg_subq, last_msg_subq.c.chat_id == Chat.id)
        .where(Chat.owner_id == user.id)
        .order_by(desc(func.coalesce(last_msg_subq.c.last_created_at, Chat.updated_at)))
        .limit(limit)
        .offset(offset)
    )

    res = await session.execute(q)
    rows = res.all()

    return [
        ChatListItem(
            id=r.id,
            title=r.title,
            created_at=r.created_at,
            updated_at=r.updated_at,
            last_message=r.last_content,
            last_message_at=r.last_created_at,
        )
        for r in rows
    ]


@router.delete("/{chat_id}", status_code=204)
async def delete_chat(
    chat_id: str,
    user = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    q = await session.execute(select(Chat).where(Chat.id == chat_id, Chat.owner_id == user.id))
    chat = q.scalars().first()
    if not chat:
        raise HTTPException(404, "Chat not found")

    await session.execute(delete(Chat).where(Chat.id == chat_id))
    await session.commit()
    return

