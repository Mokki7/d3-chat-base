from __future__ import annotations
from typing import Dict, Any, List, Optional, Tuple
from sentence_transformers import SentenceTransformer
from app.services.qdrant_client import qdrant
from app.core.config import settings

EMBED_MODEL = settings.RAG_EMBEDDING_MODEL
_enc = SentenceTransformer(EMBED_MODEL)
_enc.max_seq_length = 512

PRIMARY = {"tickets", "tickets_main"}

def _qvec(text: str) -> List[float]:
    return _enc.encode([f"query: {text}"], normalize_embeddings=True)[0].tolist()

def _fmt_source(m: dict) -> str:
    pred = m.get("Предложение") or ""
    usl  = m.get("Услуга") or ""
    grp  = m.get("Группа экспертов") or ""
    parts = [p for p in [grp, usl, pred] if p]
    return " — ".join(parts) if parts else (m.get("title") or m.get("doc_title") or "")

def _search_once(text: str, k: int, collection: str) -> Tuple[List[dict], List[float], List[str]]:
    vec = _qvec(text)
    hits = qdrant().search(
        collection_name=collection,
        query_vector=vec,
        limit=k,
        with_payload=True,
        with_vectors=False,
    )
    metas, sims, docs = [], [], []
    for p in hits:
        pl = p.payload or {}
        metas.append(pl)
        sims.append(float(p.score))
        docs.append(pl.get("content") or "")
    return metas, sims, docs

def search_tickets(
    text: str,
    k: int = 20,
    collection: str = "tickets_main",
    expert_group: Optional[str] = None,
    fallback_to_other: bool = True,
) -> Dict[str, Any]:
    metas, sims, docs = _search_once(text, k, collection)

    if not metas and fallback_to_other and collection in PRIMARY:
        other = "tickets" if collection == "tickets_main" else "tickets_main"
        metas, sims, docs = _search_once(text, k, other)
        if metas:
            collection = other

    if expert_group:
        metas, sims, docs = zip(*[
            (m, s, d) for m, s, d in zip(metas, sims, docs)
            if (m.get("Группа экспертов") or "") == expert_group
        ]) if metas else ([], [], [])

    metas = list(metas); sims = list(sims); docs = list(docs)

    grp_scores: Dict[str, float] = {}
    for m, s in zip(metas, sims):
        g = (m or {}).get("Группа экспертов") or ""
        grp_scores[g] = grp_scores.get(g, 0.0) + max(s, 0.0)

    if grp_scores:
        best_group = max(grp_scores.items(), key=lambda kv: kv[1])[0]
        tot = sum(grp_scores.values()) + 1e-9
        conf = grp_scores[best_group] / tot
        alt  = sorted(grp_scores.items(), key=lambda kv: -kv[1])[:3]
    else:
        best_group, conf, alt = "", 0.0, []

    items: List[dict] = []
    for m, s, d in zip(metas, sims, docs):
        if (m or {}).get("Группа экспертов") == best_group:
            items.append({
                "Предложение": m.get("Предложение", ""),
                "Услуга": m.get("Услуга", ""),
                "Группа экспертов": m.get("Группа экспертов", ""),
                "content_snippet": (d or "")[:240],
                "sim": float(s),
            })
    items.sort(key=lambda x: -x["sim"])

    seen, proposals = set(), []
    for it in items:
        key = (it.get("Услуга"), it.get("Предложение"))
        if it.get("Предложение") and key not in seen:
            seen.add(key)
            proposals.append(it)
        if len(proposals) >= 1:
            break

    sources = [_fmt_source(m) for m in metas[:5]]

    return {
        "query": text,
        "collection": collection,
        "predicted_expert_group": best_group,
        "confidence_like": round(float(conf), 4),
        "proposal_suggestions": proposals,
        "alternatives": [{"group": g or "—", "score": round(float(s), 4)} for g, s in alt],
        "sources": sources,
        "total_matched": len(metas),
    }

def build_ticket_reply(
    text: str,
    k: int = 20,
    collection: str = "tickets_main",
    expert_group: Optional[str] = None,
    fallback_to_other: bool = True,
) -> tuple[str, List[str], List[dict]]:
    data = search_tickets(
        text, k=k, collection=collection,
        expert_group=expert_group, fallback_to_other=fallback_to_other
    )
    grp  = data.get("predicted_expert_group") or "—"
    conf = float(data.get("confidence_like") or 0.0)
    coll = data.get("collection") or collection

    reply = [
        f"**Коллекция:** {coll}",
        f"**Группа экспертов:** {grp}",
        f"**Точность:** {conf:.2%}",
    ]
    props = data.get("proposal_suggestions") or []
    if props:
        reply.append("**Подходящие предложения:**")
        for p in props:
            reply.append(f"- {p.get('Предложение','')}  _(услуга: {p.get('Услуга','')})_")

    return "\n".join(reply), (data.get("sources") or []), (data.get("proposal_suggestions") or [])
