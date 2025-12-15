from __future__ import annotations
from typing import Optional, List, Dict
from sqlalchemy.ext.asyncio import AsyncSession
from app.services.prompts import get_prompt_for_role
from app.services.history import build_agent_messages

async def build_messages(
    session,
    role_name,
    model,
    chat_id,
    rag_ctx,
    user_question,
    n_last=5,
    rag_struct=None,
):
    sys_prompt = get_prompt_for_role(role_name, model=model)
    return await build_agent_messages(
        session=session,
        chat_id=chat_id,
        system_prompt=sys_prompt,
        rag_context=rag_ctx,
        rag_struct=rag_struct,
        last_user_question=user_question,
        n=n_last,
    )
