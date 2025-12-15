from __future__ import annotations
from typing import Any, Dict, List, Optional
import json
import time

def _trim(text: str, limit: int = 800) -> str:
    if text is None:
        return ""
    t = str(text)
    return t if len(t) <= limit else (t[:limit] + f"... <+{len(t)-limit} chars>")

def _trim_dict(d: Dict[str, Any], limit: int = 800) -> Dict[str, Any]:
    out = {}
    for k, v in d.items():
        if isinstance(v, str):
            out[k] = _trim(v, limit)
        elif isinstance(v, list):
            out[k] = [(_trim(x, limit) if isinstance(x, str) else x) for x in v]
        else:
            out[k] = v
    return out

def _fmt_messages(msgs: List[Dict[str, str]], limit: int = 400) -> List[Dict[str, str]]:
    out = []
    for m in msgs:
        role = m.get("role")
        content = _trim(m.get("content", ""), limit)
        out.append({"role": role, "content": content})
    return out

class DebugTrace:
    """
    Накапливает шаги одного turn и умеет:
    - печатать в stdout (print) в конце;
    - возвращать как JSON для отправки на фронт.
    """
    def __init__(self, turn_id: str, enabled: bool = True, emit_ws=None):
        self.turn_id = turn_id
        self.enabled = enabled
        self._steps: List[Dict[str, Any]] = []
        self._emit_ws = emit_ws  # async fn(payload: dict) -> None

    def add(self, step: str, data: Optional[Dict[str, Any]] = None):
        if not self.enabled:
            return
        rec = {
            "ts": int(time.time()),
            "step": step,
            "data": data or {},
        }
        self._steps.append(rec)

    def add_router(self, router_obj: Dict[str, Any], stage1: Optional[Dict[str, Any]]):
        if not self.enabled:
            return
        self.add("router.raw", {"router_obj": _trim_dict(router_obj), "stage1_obj": _trim_dict(stage1 or {})})

    def add_retrieval(self, collection: str, count: Any, hits_preview: List[Dict[str, Any]]):
        if not self.enabled:
            return
        prev = []
        for h in hits_preview[:5]:
            m = (h.get("meta") or {})
            prev.append({
                "id": h.get("id"),
                "title": m.get("title") or m.get("doc_title") or m.get("source_path"),
                "article": m.get("article") or m.get("clause"),
                "chapter": m.get("chapter") or m.get("section"),
                "pages": f"{m.get('page_start')}-{m.get('page_end')}",
            })
        self.add("retrieval", {"collection": collection, "col_count": count, "hits": prev})

    def add_memory(self, summary: Optional[str], last_turns: List[Dict[str, str]], rag_ctx: Optional[str]):
        if not self.enabled:
            return
        self.add("memory", {
            "summary": _trim(summary or "", 1200),
            "last_turns": _fmt_messages(last_turns, 300),
            "rag_ctx": _trim(rag_ctx or "", 1200),
        })

    def add_messages(self, messages: List[Dict[str, str]]):
        if not self.enabled:
            return
        self.add("agent.messages", {"messages": _fmt_messages(messages, 400), "count": len(messages)})

    def add_stream_token(self, token: str):
        if not self.enabled:
            return
        self.add("stream.token", {"text": _trim(token, 120)})

    def add_final(self, text: str, sources: List[str], model: str):
        if not self.enabled:
            return
        self.add("final", {"text": _trim(text, 1200), "sources": sources, "model": model})

    def dump_text(self) -> str:
        if not self.enabled:
            return ""
        lines = [f"[DEBUG turn={self.turn_id}] steps={len(self._steps)}"]
        for i, s in enumerate(self._steps, 1):
            lines.append(f"#{i:02d} {s['step']} @ {s['ts']}")
            data = json.dumps(s["data"], ensure_ascii=False, indent=2)
            lines.append(data)
        return "\n".join(lines)

    async def emit_ws(self):
        """Отправить накопленный трейс на фронт одним событием 'debug' (если задан эмиттер)."""
        if not (self.enabled and self._emit_ws):
            return
        payload = {"turn_id": self.turn_id, "steps": self._steps}
        try:
            await self._emit_ws({"type": "debug", "data": payload})
        except Exception:
            pass
