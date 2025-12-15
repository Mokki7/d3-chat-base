from __future__ import annotations
from typing import Dict, Any, List
from app.services.qdrant_client import qdrant 
from sentence_transformers import SentenceTransformer

from app.core.config import settings

EMBED_MODEL = settings.RAG_EMBEDDING_MODEL

_enc = SentenceTransformer(EMBED_MODEL)
_enc.max_seq_length = 512

def _qvec(text: str) -> List[float]:
    return _enc.encode(["query: " + text], normalize_embeddings=True)[0].tolist()

def _format_source(m: dict) -> str:
    svc = m.get("service") or ""
    prop = m.get("proposal") or ""
    grp = m.get("group") or ""
    ttl = m.get("title") or ""
    parts = [p for p in [grp, svc, prop, ttl] if p]
    return " — ".join(parts)

def search_services(text: str, k: int = 20) -> Dict[str, Any]:
    vec = _qvec(text)

    res = qdrant().search(
        collection_name="services",
        query_vector=vec,
        limit=k,
        with_payload=True,
        with_vectors=False,
    )

    metas: List[dict] = []
    sims: List[float] = []

    for p in res:
        pl = p.payload or {}
        metas.append(pl)
        sims.append(float(p.score))

    scores: Dict[str, float] = {}
    for m, s in zip(metas, sims):
        g = (m or {}).get("group") or ""
        scores[g] = scores.get(g, 0.0) + max(s, 0.0)

    if scores:
        best_group = max(scores.items(), key=lambda kv: kv[1])[0]
        tot = sum(scores.values()) + 1e-9
        conf = scores[best_group] / tot
        alt = sorted(scores.items(), key=lambda kv: -kv[1])[:3]
    else:
        best_group, conf, alt = "", 0.0, []

    items: List[dict] = []
    for m, s in zip(metas, sims):
        if (m or {}).get("group") == best_group:
            items.append({
                "service": m.get("service", ""),
                "proposal": m.get("proposal", ""),
                "sim": float(s),
            })
    items.sort(key=lambda x: -x["sim"])

    seen, proposals = set(), []
    for it in items:
        key = (it["service"], it["proposal"])
        if it["proposal"] and key not in seen:
            seen.add(key)
            proposals.append(it)
        if len(proposals) >= 3:
            break

    top_service = proposals[0]["service"] if proposals else ""
    sources = [_format_source(m) for m in metas[:5]]

    return {
        "query": text,
        "predicted_group": best_group,
        "confidence_like": round(float(conf), 4),
        "top_service": top_service,
        "proposal_suggestions": proposals,
        "alternatives": [{"group": g, "score": round(float(s), 4)} for g, s in alt],
        "sources": sources,
    }

def build_service_reply(text: str, k: int = 20) -> tuple[str, List[str], List[dict]]:
    data = search_services(text, k=k)
    grp  = data.get("predicted_group") or "—"
    conf = float(data.get("confidence_like") or 0.0)

    reply = (
        f"**Группа:** {grp}\n"
        f"**Точность:** {conf:.2%}"
    )

    return reply, [], []
