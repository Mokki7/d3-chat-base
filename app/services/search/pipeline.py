import json
from app.services.search.strategy import retrieve_best
from app.tools import rag_api
from app.core.logging import get_logger, init_logging

init_logging()
log = get_logger("app.services.search.pipeline")

def handle_query(collection, intent, user_question, role_name, topk=10, ctx_limit=5):
    hits, how = retrieve_best(collection, intent, user_question, role_name, topk=topk)

    snapshot = {
        "collection": collection,
        "role": role_name,
        "strategy": how,
        "articles": getattr(intent, "article_numbers", None) or [],
        "applications": getattr(intent, "application_numbers", None) or [],
        "queries": getattr(intent, "queries", None) or [],
        "hits": len(hits or []),
    }
    log.info("pipeline.result %s", json.dumps(snapshot, ensure_ascii=False))

    if not hits:
        return {
            "hits": [],
            "context": "",
            "sources": [],
            "strategy": how,
            "hits_struct": [],
        }

    ctx = rag_api.make_context(hits, collection, limit=ctx_limit)
    src = rag_api.sources(hits, collection, role=role_name, limit=ctx_limit)
    hs = rag_api.hits_struct(hits, limit=ctx_limit)
    return {
        "hits": hits,
        "context": ctx,
        "sources": src,
        "strategy": how,
        "hits_struct": hs,
    }
