from __future__ import annotations
import time
from typing import Any, Dict
from fastapi import WebSocket
from fastapi.websockets import WebSocketState
from app.core.logging import get_logger

log = get_logger("app.tools.events")

def make_event(type_: str, turn_id: str, data: Dict[str, Any]) -> Dict[str, Any]:
    return {"type": type_, "turn_id": turn_id, "ts": int(time.time()), "data": data}

async def send(ws: WebSocket, payload: Dict[str, Any]) -> bool:
    if ws.application_state == WebSocketState.DISCONNECTED:
        log.warning("socket disconnected; skip send"); return False
    try:
        await ws.send_json(payload); return True
    except Exception:
        log.exception("ws send error"); return False
