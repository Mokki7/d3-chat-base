from __future__ import annotations
import json
from typing import List, Dict, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.models.chat import Message

HISTORY_TURNS = 5
_EXCLUDE_PREFIXES = ("[RAG CONTEXT]", "[CONVERSATION SUMMARY]")

def _is_visible(m: Message) -> bool:
    if (m.role or "").lower() not in {"user", "assistant"}:
        return False
    text = (m.content or "").strip()
    if not text:
        return False
    return not any(text.startswith(p) for p in _EXCLUDE_PREFIXES)

async def _fetch_last_visible_messages(
    session: AsyncSession,
    chat_id: str,
    n: int = HISTORY_TURNS,
) -> List[Message]:

    raw_limit = max(n * 4, 20)

    q = (
        select(Message)
        .where(Message.chat_id == chat_id)
        .order_by(Message.created_at.desc())
        .limit(raw_limit)
    )
    res = await session.execute(q)
    candidates = list(res.scalars().all())

    visible = [m for m in candidates if _is_visible(m)]
    tail = list(reversed(visible[:n]))
    return tail

def _to_chat_format(msgs: List[Message]) -> List[Dict[str, str]]:
    return [{"role": (m.role or "").lower(), "content": (m.content or "").strip()} for m in msgs]

async def build_agent_messages(
    session: AsyncSession,
    *,
    chat_id: Optional[str],
    system_prompt: str,
    last_user_question: str,
    rag_context: Optional[str] = None,
    rag_struct=None,
    n: int = HISTORY_TURNS,
) -> List[Dict[str, str]]:
    msgs: List[Dict[str, str]] = [{"role": "system", "content": system_prompt.strip()}]

    if rag_context and rag_context.strip():
        msgs.append({"role": "system", "content": f"[RAG CONTEXT]\n{rag_context.strip()}"})
    if rag_struct:
        payload = json.dumps(rag_struct, ensure_ascii=False)
        msgs.append({"role": "system", "content": "[RAG HITS JSON]\n" + payload})

    tail: List[Dict[str, str]] = []
    if chat_id:
        last_msgs = await _fetch_last_visible_messages(session, chat_id, n=n)
        tail = _to_chat_format(last_msgs)

    msgs.extend(tail)

    need_append_user = True
    if tail:
        last = tail[-1]
        if last.get("role") == "user" and (last.get("content") or "").strip() == (last_user_question or "").strip():
            need_append_user = False

    if need_append_user:
        msgs.append({"role": "user", "content": last_user_question})

    return msgs

async def build_dialog_tail_for_router(
    session: AsyncSession,
    *,
    chat_id: Optional[str],
    current_question: Optional[str] = None,
    n: int = HISTORY_TURNS,
) -> Optional[List[Dict[str, str]]]:
    if not chat_id:
        return None

    last_msgs = await _fetch_last_visible_messages(session, chat_id, n=n + 2)
    tail = _to_chat_format(last_msgs)

    if tail and current_question:
        if tail[-1]["role"] == "user" and tail[-1]["content"].strip() == current_question.strip():
            tail = tail[:-1]

    return tail[-n:] if tail else None