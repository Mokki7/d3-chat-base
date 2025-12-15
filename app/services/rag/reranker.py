import re
import torch
from rapidfuzz import fuzz
from app.services.rag.registry import reranker, device
from app.core.logging import get_logger, init_logging

init_logging()
log = get_logger("rag.reranker")

_WS_RE = re.compile(r"\s+", re.UNICODE)
_TRUNC = 800
_TOPK = 10

def _clean(title, content, max_chars=_TRUNC):
    title = (title or "").strip()
    content = (content or "").strip()
    if max_chars > 0 and len(content) > max_chars:
        head = content[: int(max_chars * 0.75)]
        tail = content[- int(max_chars * 0.25):]
        content = head + "\n...\n" + tail
    text = (title + " — " + content) if title else content
    return _WS_RE.sub(" ", text)

def _rf(query, text):
    if not text:
        return 0
    return fuzz.token_set_ratio(query, text)

def rerank(query, items, batch_size=None, trace_id=None):
    if not items:
        return items

    items = items[:max(1, min(_TOPK, len(items)))]
    ce = reranker()

    if batch_size is None:
        batch_size = 64 if device() == "cuda" else 16

    pairs = []
    texts_cache = []
    for it in items:
        meta = it.get("meta") or {}
        title = meta.get("article_title") or meta.get("title") or ""
        doc = it.get("content") or ""
        text = _clean(title, doc, max_chars=_TRUNC)
        pairs.append((query, text))
        texts_cache.append(text)

    if device() == "cuda":
        torch.cuda.synchronize()

    with torch.inference_mode():
        scores = ce.predict(pairs, batch_size=batch_size)

    for it, s in zip(items, scores):
        it["rerank_score"] = float(s)
        if log.isEnabledFor(10):
            it["rf"] = _rf(query, it.get("content") or "")

    items.sort(key=lambda x: x["rerank_score"], reverse=True)
    return items
