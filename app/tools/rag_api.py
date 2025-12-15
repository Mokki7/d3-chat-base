from app.services.rag.retriever import (
    fallback_scroll_for_articles,
    merge_by_id,
    vector_search_many,
)
from app.services.rag.reranker import rerank


def by_article(collection, article_numbers, codes=None, topk=10):
    nums = [str(a).strip() for a in (article_numbers or []) if str(a).strip()]
    if not nums:
        return []

    scrolled = fallback_scroll_for_articles(
        collection=collection,
        articles=nums,
        codes=codes or None,
        limit_per_article=20,
        trace_id=None,
    )

    merged = merge_by_id([scrolled]) if scrolled else []
    if not merged:
        return []

    ranked = rerank("статья", merged, batch_size=None, trace_id=None)
    return ranked[:max(1, int(topk))]


def by_texts(collection, texts, codes=None, topk=10):
    qs = [t.strip() for t in (texts or []) if isinstance(t, str) and t.strip()]
    if not qs:
        return []

    limit_each = max(10, int(topk) * 2)
    lists = vector_search_many(
        collection=collection,
        queries=qs,
        limit=limit_each,
        codes=codes or None,
        articles=None,
        trace_id=None,
    )

    merged = merge_by_id(lists) if lists else []
    if not merged:
        return []
    ranked = rerank(qs[0], merged, trace_id=None)
    return ranked[:max(1, int(topk))]


def _format_source(meta, role):
    m = meta or {}
    file_name = m.get("files_name") or "Документ"
    article_title = m.get("article_title")
    article_number = m.get("article_number")
    page = m.get("page")
    parts = [file_name]
    if article_title:
        parts.append("Статья %s. %s" % (article_number, article_title))
    if page:
        parts.append("страница: %s" % page)
    return ", ".join(parts)

def hits_struct(hits, limit=5):
    out = []
    for h in (hits or [])[:int(limit)]:
        m = h.get("meta") or {}
        out.append({
            "file_name": m.get("files_name") or "Документ",
            "version": m.get("version") or m.get("file_version"),
            "page": m.get("page"),
            "chunk": (h.get("content") or "").strip(),
        })
    return out

def make_context(hits, collection, limit=5):
    limit = int(limit)
    parts = []
    for h in (hits or [])[:limit]:
        m = h.get("meta") or {}
        tag = "(Статья %s. %s, страница: %s)" % (
            m.get("article_number"),
            m.get("article"),
            m.get("page"),
        )
        parts.append(tag + "\n" + (h.get("content") or "").strip())
    return "\n\n---\n\n".join(parts)


def sources(hits, collection, role=None, limit=5):
    role = role.strip().lower()
    limit = int(limit)
    out = []
    for h in (hits or [])[:limit]:
        out.append(_format_source(h.get("meta") or {}, role))
    return out
