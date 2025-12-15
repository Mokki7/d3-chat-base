from __future__ import annotations
import json
import httpx
from typing import AsyncIterator, Optional
from app.core.config import settings
from app.core.logging import get_logger, init_logging

init_logging()
logger = get_logger("app.services.llm_client")

LITE_LLM_BASE_URL = getattr(settings, "LITE_LLM_BASE_URL", "").rstrip("/")
LITE_LLM_API_KEY = getattr(settings, "LITE_LLM_API_KEY_DEVELOPMENT", "")

LITE_LLM_DEFAULT_MODEL = getattr(settings, "LITE_LLM_DEFAULT_MODEL", "Qwen3-Next-80B-A3B-Instruct")
LITE_LLM_THINK_MODEL = getattr(settings, "LITE_LLM_THINK_MODEL", "Qwen3-Next-80B-A3B-Thinking")

def _pick_model_id(model_id: Optional[str], mode: Optional[str]) -> str:
    if model_id:
        return model_id
    if mode == "think" and LITE_LLM_THINK_MODEL:
        return LITE_LLM_THINK_MODEL
    return LITE_LLM_DEFAULT_MODEL

def _headers() -> dict:
    return {"Authorization": f"Bearer {LITE_LLM_API_KEY}"}

def _payload(messages: list[dict], temperature: float, stream: bool, max_tokens: int | None = None):
    p = {
        "model": _pick_model_id(None, None),
        "messages": messages,
        "temperature": temperature,
        "stream": stream,
    }
    if max_tokens is not None:
        p["max_tokens"] = max_tokens
    return p

logger.info(f"LiteLLM BASE_URL: {LITE_LLM_BASE_URL}")
logger.info(f"LiteLLM DEFAULT_MODEL: {LITE_LLM_DEFAULT_MODEL}")
if LITE_LLM_THINK_MODEL:
    logger.info(f"LiteLLM THINK_MODEL: {LITE_LLM_THINK_MODEL}")

async def hf_healthcheck() -> bool:
    try:
        payload = {
            "model": _pick_model_id(None, None),
            "messages": [{"role": "user", "content": "ping"}],
            "max_tokens": 1,
            "stream": False,
        }
        async with httpx.AsyncClient(timeout=8) as http:
            r = await http.post(f"{LITE_LLM_BASE_URL}/chat/completions", headers=_headers(), json=payload)
            return r.status_code == 200
    except Exception:
        return False

async def hf_generate(system: str, user: str, max_tokens: int = 50, temperature: float = 0.25,
                      *, model_id: Optional[str] = None, mode: Optional[str] = None) -> str:
    messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    payload = _payload(messages, temperature, stream=False, max_tokens=max_tokens)
    payload["model"] = _pick_model_id(model_id, mode)
    async with httpx.AsyncClient(timeout=120) as http:
        r = await http.post(f"{LITE_LLM_BASE_URL}/chat/completions", headers=_headers(), json=payload)
        r.raise_for_status()
        data = r.json()
        return (data["choices"][0]["message"]["content"] or "").strip()

async def hf_stream(system: str, user: str, temperature: float = 0.25,
                    *, model_id: Optional[str] = None, mode: Optional[str] = None) -> AsyncIterator[str]:
    messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    payload = _payload(messages, temperature, stream=True)
    payload["model"] = _pick_model_id(model_id, mode)
    async with httpx.AsyncClient(timeout=None) as http:
        async with http.stream(
            "POST",
            f"{LITE_LLM_BASE_URL}/chat/completions",
            headers=_headers(),
            json=payload
        ) as r:
            r.raise_for_status()
            async for line in r.aiter_lines():
                if not line or not line.startswith("data: "):
                    continue
                data = line[6:].strip()
                if data == "[DONE]":
                    break
                try:
                    chunk = json.loads(data)
                    delta = chunk["choices"][0].get("delta") or {}
                    piece = delta.get("content")
                    if piece:
                        yield piece
                except Exception:
                    continue

async def hf_generate_chat(messages: list[dict], max_tokens: int = 50, temperature: float = 0.25,
                           *, model_id: Optional[str] = None, mode: Optional[str] = None) -> str:
    payload = _payload(messages, temperature, stream=False, max_tokens=max_tokens)
    payload["model"] = _pick_model_id(model_id, mode)
    async with httpx.AsyncClient(timeout=120) as http:
        r = await http.post(f"{LITE_LLM_BASE_URL}/chat/completions", headers=_headers(), json=payload)
        r.raise_for_status()
        data = r.json()
        return (data["choices"][0]["message"]["content"] or "").strip()

async def hf_stream_chat(messages: list[dict], temperature: float = 0.25,
                         *, model_id: Optional[str] = None, mode: Optional[str] = None) -> AsyncIterator[str]:
    payload = _payload(messages, temperature, stream=True)
    payload["model"] = _pick_model_id(model_id, mode)
    async with httpx.AsyncClient(timeout=None) as http:
        async with http.stream(
            "POST",
            f"{LITE_LLM_BASE_URL}/chat/completions",
            headers=_headers(),
            json=payload
        ) as r:
            r.raise_for_status()
            async for line in r.aiter_lines():
                if not line or not line.startswith("data: "):
                    continue
                data = line[6:].strip()
                if data == "[DONE]":
                    break
                try:
                    chunk = json.loads(data)
                    delta = chunk["choices"][0].get("delta") or {}
                    piece = delta.get("content")
                    if piece:
                        yield piece
                except Exception:
                    continue
