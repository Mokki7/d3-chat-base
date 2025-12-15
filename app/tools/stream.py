from __future__ import annotations
from typing import AsyncIterator, List, Tuple
from app.services.llm_client import hf_stream_chat

async def stream_instruct(agent_messages, temperature=0.25) -> AsyncIterator[str]:
    async for piece in hf_stream_chat(agent_messages, temperature=temperature, mode="instruct"):
        yield piece

async def stream_think(agent_messages, temperature=0.25) -> Tuple[str, AsyncIterator[str]]:
    return "<think>", hf_stream_chat(agent_messages, temperature=temperature, mode="think")
