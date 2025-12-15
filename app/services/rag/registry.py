import os
import time
import uuid
import threading
import httpx
import torch
from FlagEmbedding import BGEM3FlagModel
from sentence_transformers import CrossEncoder
from app.core.config import settings
from app.core.logging import get_logger, init_logging

init_logging()
log = get_logger("rag.registry")

_EMBED_LOCAL_MODEL = settings.RAG_EMBEDDING_MODEL
_RERANK_LOCAL_MODEL = settings.RERANK_EMBEDDING_MODEL
_RERANK_MAX_LEN = int(str(settings.RERANK_MAX_LEN).strip())

_USE_REMOTE_EMB = str(settings.USE_REMOTE_EMBEDDINGS or "").strip().lower() in ("1", "true", "yes", "on")
_EMB_BASE_URL = settings.REMOTE_EMBED_BASE_URL
_EMB_MODEL = settings.REMOTE_EMBED_MODEL
_EMB_API_KEY = settings.REMOTE_EMBED_API_KEY or settings.LITE_LLM_API_KEY_DEVELOPMENT

_USE_REMOTE_RR = str(settings.USE_REMOTE_RERANK or "").strip().lower() in ("1", "true", "yes", "on")
_RR_BASE_URL = settings.RERANK_REMOTE_BASE_URL
_RR_MODEL = settings.RERANK_REMOTE_MODEL
_RR_API_KEY = settings.RERANK_REMOTE_API_KEY

_DEBUG = str(os.getenv("RAG_DEBUG") or settings.CHAT_DEBUG or "").strip().lower() in ("1", "true", "yes", "on")
_PREVIEW_LEN = int(os.getenv("RAG_DEBUG_PREVIEW_LEN") or "120")
_TOPK_PRINT = int(os.getenv("RAG_DEBUG_TOPK_PRINT") or "5")

_DEVICE = "cuda" if torch.cuda.is_available() else ("mps" if getattr(torch.backends, "mps", None) and torch.backends.mps.is_available() else "cpu")

_BGE = None
_BGE_LOCK = threading.Lock()

_CE = None
_CE_LOCK = threading.Lock()

_REMB = None
_REMB_LOCK = threading.Lock()

_RR = None
_RR_LOCK = threading.Lock()


def _now():
    return time.perf_counter()

def _mk_trace():
    return uuid.uuid4().hex[:8]

def _preview_list(items, limit=None):
    out = []
    lim = limit or _PREVIEW_LEN
    for i, s in enumerate(items):
        ss = (s or "")
        if len(ss) > lim:
            ss = ss[:lim] + "…"
        out.append(f"[{i}] {ss.replace(chr(10),' ')}")
    return out

def _log_line(msg, trace_id=None):
    if trace_id:
        log.info("[trace=%s] %s", trace_id, msg)
    else:
        log.info("%s", msg)

def _log_dbg(msg, trace_id=None):
    if _DEBUG:
        _log_line(msg, trace_id=trace_id)


class RemoteEmbedder:
    def __init__(self, base_url, model, api_key=None, timeout=30.0):
        self.base_url = (base_url or "").rstrip("/")
        self.model = model
        self.headers = {"Content-Type": "application/json"}
        if api_key:
            self.headers["Authorization"] = f"Bearer {api_key}"
        self.client = httpx.Client(timeout=timeout)
        _log_line(f"Embeddings: remote | base={self.base_url} | model={self.model}", None)

    def encode(self, texts, batch_size=16, max_length=2048, trace_id=None, **kwargs):
        texts = list(texts or [])
        if not texts:
            return {"dense_vecs": []}

        payload = {"model": self.model, "input": texts}
        url = f"{self.base_url}/embeddings"

        t0 = _now()
        if _DEBUG:
            _log_dbg(f"EMB ▶ remote request | url={url} | items={len(texts)}", trace_id)
            for line in _preview_list(texts):
                _log_dbg(f"EMB · text {line}", trace_id)

        r = self.client.post(url, headers=self.headers, json=payload)
        dt = _now() - t0

        r.raise_for_status()
        data = r.json()
        items = data.get("data") or []
        emb = []
        for it in items:
            v = it.get("embedding")
            if isinstance(v, list):
                emb.append(v)

        if _DEBUG:
            dim = len(emb[0]) if emb else 0
            _log_dbg(f"EMB ◀ remote ok | vectors={len(emb)} | dim={dim} | {dt*1000:.1f} ms", trace_id)
        return {"dense_vecs": emb}


class RemoteReranker:
    def __init__(self, base_url, model, api_key=None, max_len=256, timeout=20.0):
        self.base = (base_url or "").rstrip("/")
        self.model = model
        self.api_key = (api_key or "").strip() or None
        self.max_len = max_len
        self.timeout = timeout
        self.path = "/v1/rerank"
        _log_line(f"Rerank: remote | base={self.base} | model={self.model}", None)

    def _headers(self):
        h = {"Content-Type": "application/json"}
        if self.api_key:
            h["Authorization"] = f"Bearer {self.api_key}"
        return h

    def _clip_docs(self, docs):
        if not self.max_len:
            return docs
        out = []
        for d in docs:
            s = d or ""
            out.append(s if len(s) <= self.max_len else s[: self.max_len])
        return out

    def predict(self, data, batch_size=None, **kwargs):
        if isinstance(data, dict) and "query" in data and "documents" in data:
            query = (data["query"] or "").strip()
            docs = [(d or "").strip() for d in (data["documents"] or [])]
        else:
            pairs = list(data or [])
            if not pairs:
                return []
            q0, _ = pairs[0]
            query = (q0 or "").strip()
            docs = [(t or "").strip() for (_, t) in pairs]

        docs = self._clip_docs(docs)

        if _DEBUG:
            _log_dbg(f"RR ▶ remote request | url={self.base+self.path} | model={self.model} | docs={len(docs)} | max_len={self.max_len}", None)
            _log_dbg(f"RR · query: {(query[:_PREVIEW_LEN] + '…') if len(query)>_PREVIEW_LEN else query}", None)
            for line in _preview_list(docs):
                _log_dbg(f"RR · doc {line}", None)

        payload = {"model": self.model, "query": query, "documents": docs, "top_n": len(docs)}
        t0 = _now()
        r = httpx.post(self.base + self.path, json=payload, headers=self._headers(), timeout=self.timeout)
        dt = _now() - t0
        r.raise_for_status()

        obj = r.json()
        scores = [0.0] * len(docs)

        if isinstance(obj, dict) and "results" in obj and isinstance(obj["results"], list):
            for it in obj["results"]:
                i = it.get("index")
                sc = it.get("relevance_score") or it.get("score")
                if i is not None and 0 <= i < len(docs) and sc is not None:
                    scores[i] = float(sc)
        elif isinstance(obj, dict) and "data" in obj and isinstance(obj["data"], list):
            for it in obj["data"]:
                i = it.get("index")
                sc = it.get("relevance_score") or it.get("score")
                if i is not None and 0 <= i < len(docs) and sc is not None:
                    scores[i] = float(sc)
        elif isinstance(obj, list) and all(isinstance(x, (int, float)) for x in obj):
            arr = [float(x) for x in obj]
            for i in range(min(len(arr), len(docs))):
                scores[i] = arr[i]

        if _DEBUG:
            order = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)
            topn = order[:_TOPK_PRINT]
            _log_dbg(f"RR ◀ remote ok | {dt*1000:.1f} ms | top{len(topn)}:", None)
            for i in topn:
                s = docs[i]
                prev = (s[:_PREVIEW_LEN] + "…") if len(s) > _PREVIEW_LEN else s
                _log_dbg(f"  • idx={i} score={scores[i]:.4f} | {prev}", None)
        return scores

def embedder():
    global _BGE, _REMB
    if _USE_REMOTE_EMB:
        if _REMB is not None:
            return _REMB
        with _REMB_LOCK:
            if _REMB is None:
                if not _EMB_BASE_URL or not _EMB_MODEL:
                    raise RuntimeError("Remote embeddings enabled, but REMOTE_EMBED_BASE_URL or REMOTE_EMBED_MODEL is not set")
                _REMB = RemoteEmbedder(_EMB_BASE_URL, _EMB_MODEL, api_key=_EMB_API_KEY)
    else:
        if _BGE is not None:
            return _BGE
        with _BGE_LOCK:
            if _BGE is None:
                _BGE = BGEM3FlagModel(
                    _EMBED_LOCAL_MODEL,
                    use_fp16=bool(_DEVICE == "cuda"),
                    devices=[_DEVICE],
                    normalize_embeddings=True,
                )
                _log_line(f"Embeddings: local BGE ready | device={_DEVICE} | model={_EMBED_LOCAL_MODEL}", None)
    return _REMB if _USE_REMOTE_EMB else _BGE


def reranker():
    global _CE, _RR
    if _USE_REMOTE_RR:
        if _RR is not None:
            return _RR
        with _RR_LOCK:
            if _RR is None:
                if not _RR_BASE_URL or not _RR_MODEL:
                    raise RuntimeError("Remote rerank enabled, but RERANK_REMOTE_BASE_URL or RERANK_REMOTE_MODEL is not set")
                _RR = RemoteReranker(_RR_BASE_URL, _RR_MODEL, api_key=_RR_API_KEY, max_len=_RERANK_MAX_LEN)
    else:
        if _CE is not None:
            return _CE
        with _CE_LOCK:
            if _CE is None:
                kw = {"model_kwargs": {"torch_dtype": torch.float16}} if _DEVICE == "cuda" else {}
                _CE = CrossEncoder(_RERANK_LOCAL_MODEL, device=_DEVICE, max_length=_RERANK_MAX_LEN, **kw)
                _CE.model.eval()
                _log_line(f"Rerank: local CrossEncoder ready | device={_DEVICE} | model={_RERANK_LOCAL_MODEL}", None)
    return _RR if _USE_REMOTE_RR else _CE


def device():
    return _DEVICE


def debug_embed(texts, trace_id=None):
    e = embedder()
    tid = trace_id or _mk_trace()
    t0 = _now()
    if _DEBUG:
        _log_dbg(f"EMB ▶ start | mode={'remote' if _USE_REMOTE_EMB else 'local'} | items={len(texts or [])}", tid)
    res = e.encode(list(texts or []), trace_id=tid) if hasattr(e, "encode") else e.encode(list(texts or []))
    dt = _now() - t0
    if _DEBUG:
        vecs = res.get("dense_vecs") or []
        dim = len(vecs[0]) if vecs else 0
        _log_dbg(f"EMB ◀ done | vectors={len(vecs)} | dim={dim} | {dt*1000:.1f} ms", tid)
    return res, tid

def debug_rerank(query, docs, trace_id=None):
    rr = reranker()
    tid = trace_id or _mk_trace()
    t0 = _now()
    if _DEBUG:
        _log_dbg(f"RR ▶ start | mode={'remote' if _USE_REMOTE_RR else 'local'} | docs={len(docs or [])}", tid)
    if hasattr(rr, "predict"):
        scores = rr.predict({"query": query, "documents": list(docs or [])}, trace_id=tid)
    else:
        scores = []
    dt = _now() - t0
    if _DEBUG:
        order = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)
        topn = order[:_TOPK_PRINT]
        _log_dbg(f"RR ◀ done | {dt*1000:.1f} ms | top{len(topn)}:", tid)
        for i in topn:
            s = (docs[i] or "")
            prev = (s[:_PREVIEW_LEN] + "…") if len(s) > _PREVIEW_LEN else s
            _log_dbg(f"  • idx={i} score={scores[i]:.4f} | {prev}", tid)
    return scores, tid


_log_line(
    f"RAG Debug={'ON' if _DEBUG else 'OFF'} | Embeddings={'remote' if _USE_REMOTE_EMB else 'local'} | "
    f"Rerank={'remote' if _USE_REMOTE_RR else 'local'} | Device={_DEVICE} | "
    f"EmbModel={_EMBED_LOCAL_MODEL if not _USE_REMOTE_EMB else _EMB_MODEL} | "
    f"RrModel={_RERANK_LOCAL_MODEL if not _USE_REMOTE_RR else _RR_MODEL}",
    None
)
