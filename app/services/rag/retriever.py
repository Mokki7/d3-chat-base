import json
from itertools import islice
from qdrant_client.http.models import Filter, FieldCondition, MatchAny
from app.core.logging import get_logger, init_logging
from app.services.qdrant_client import qdrant
from app.services.rag.registry import embedder, device
import numpy as np
import torch

init_logging()
log = get_logger("rag.retriever")

def _build_qdrant_filter(codes, articles):
    must = []
    if codes:
        vals = [str(c).strip() for c in codes if str(c).strip()]
        if vals:
            must.append(FieldCondition(key="code", match=MatchAny(any=vals)))

    flt = None
    if articles:
        sv, iv = [], []
        for a in articles:
            s = str(a).strip()
            if not s:
                continue
            sv.append(s)
            if s.isdigit():
                try:
                    iv.append(int(s))
                except Exception:
                    pass
        should = []
        if sv:
            should.append(FieldCondition(key="article_number", match=MatchAny(any=sv)))
        if iv:
            should.append(FieldCondition(key="article_number", match=MatchAny(any=iv)))
            should.append(FieldCondition(key="article", match=MatchAny(any=iv)))

        if must and should:
            flt = Filter(must=must, should=should)
        elif should:
            flt = Filter(should=should)
    if flt is None and must:
        flt = Filter(must=must)

    try:
        snap = {
            "codes": codes,
            "articles": articles,
            "filter": flt.model_dump() if hasattr(flt, "model_dump") else (flt.dict() if flt else None)
        }
        log.info("qdrant.filter %s", json.dumps(snap, ensure_ascii=False))
    except Exception:
        pass
    return flt

def _normalize_vector(vec):
    if vec is None:
        return []
    if isinstance(vec, list):
        return [float(v) for v in vec]
    if isinstance(vec, np.ndarray):
        return vec.astype(float).tolist()
    if isinstance(vec, torch.Tensor):
        return vec.detach().cpu().float().tolist()
    try:
        return [float(v) for v in list(vec)]
    except Exception:
        return []

def _embed_queries(texts):
    arr = list(texts or [])
    if not arr:
        return []
    bge = embedder()
    out = bge.encode(
        arr,
        batch_size=16 if device() == "cuda" else 8,
        max_length=2048,
        return_dense=True,
        return_sparse=False,
        return_colbert_vecs=False,
    )
    if isinstance(out, dict) and "dense_vecs" in out:
        return [_normalize_vector(v) for v in out["dense_vecs"]]
    if isinstance(out, dict) and "data" in out:
        vecs = []
        for it in out["data"]:
            vecs.append(_normalize_vector(it.get("embedding")))
        return vecs
    try:
        return [ _normalize_vector(v) for v in out ]
    except Exception:
        return []

def _embed_query(text):
    vecs = _embed_queries([text])
    return vecs[0] if vecs else []

def _search_one_vec(collection, qvec, limit, flt):
    res = qdrant().search(
        collection_name=collection,
        query_vector=qvec,
        limit=limit,
        with_payload=True,
        with_vectors=False,
        query_filter=flt,
    )
    out = []
    for p in res:
        pl = p.payload or {}
        content = pl.get("content")
        meta = {k: v for k, v in pl.items() if k != "content"}
        out.append({
            "id": str(p.id),
            "content": content,
            "meta": meta,
            "score": float(p.score)
        })
    return out

def vector_search(collection, query, limit, codes=None, articles=None, trace_id=None):
    qvec = _embed_query(query)
    flt = _build_qdrant_filter(codes, articles)
    return _search_one_vec(collection, qvec, limit, flt)

def vector_search_many(collection, queries, limit, codes=None, articles=None, trace_id=None):
    qs = [ (q or "").strip() for q in (queries or []) if (q or "").strip() ]
    if not qs:
        return []
    vecs = _embed_queries(qs)
    flt = _build_qdrant_filter(codes, articles)
    all_lists = []
    for v in vecs:
        all_lists.append(_search_one_vec(collection, v, limit, flt))
    return all_lists

def scroll_by_article(collection, article, codes, limit, trace_id=None):
    must = []
    if codes:
        vals = [str(c).strip() for c in codes if str(c).strip()]
        if vals:
            must.append(FieldCondition(key="code", match=MatchAny(any=vals)))

    val = str(article).strip()
    sv = [val]
    iv = []
    try:
        iv.append(int(val))
    except Exception:
        pass

    should = [FieldCondition(key="article_number", match=MatchAny(any=sv))]
    if iv:
        should.append(FieldCondition(key="article_number", match=MatchAny(any=iv)))
        should.append(FieldCondition(key="article", match=MatchAny(any=iv)))

    flt = Filter(must=must, should=should) if must else Filter(should=should)
    pts, _ = qdrant().scroll(
        collection_name=collection,
        with_payload=True,
        with_vectors=False,
        limit=limit,
        scroll_filter=flt,
    )
    out = []
    for p in pts:
        pl = p.payload or {}
        content = pl.get("content")
        meta = {k: v for k, v in pl.items() if k != "content"}
        out.append({
            "id": str(p.id),
            "content": content,
            "meta": meta,
            "score": None
        })
    return out

def fallback_scroll_for_articles(collection, articles, codes, limit_per_article=20, trace_id=None):
    seen = set()
    out = []
    for a in islice(articles or [], 50):
        rows = scroll_by_article(collection, str(a), codes, limit_per_article, trace_id=trace_id)
        for r in rows:
            if r["id"] in seen:
                continue
            seen.add(r["id"])
            r["score"] = None
            r["rerank_score"] = 0.0
            out.append(r)
    return out

def merge_by_id(lists_of_items):
    by_id = {}
    for lst in lists_of_items:
        for it in lst:
            iid = it.get("id")
            if not iid:
                continue
            prev = by_id.get(iid)
            if prev is None:
                by_id[iid] = it
            else:
                v_prev = prev.get("score")
                v_it = it.get("score")
                a = float(v_prev) if v_prev is not None else float("-inf")
                b = float(v_it) if v_it is not None else float("-inf")
                if b > a:
                    by_id[iid] = it
    return list(by_id.values())
