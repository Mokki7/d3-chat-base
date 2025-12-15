import json
from app.tools import rag_api
from app.core.logging import get_logger, init_logging
from app.services.router_classifier.code_inferer import route_from_texts

init_logging()
log = get_logger("app.services.search.strategy")

def _get(intent, key, default=None):
    if isinstance(intent, dict):
        return intent.get(key, default)
    return getattr(intent, key, default)

def _ensure_codes_for_role(intent, role_name, queries3, user_question):
    if role_name != "npa":
        return []

    codes = _get(intent, "code", []) or []
    if codes:
        try:
            flat = []
            for c in codes:
                flat.append(c[0] if isinstance(c, (list, tuple)) else c)
            flat = [str(s).strip() for s in flat if str(s).strip()]
        except Exception:
            flat = []
        if flat:
            log.info("route.codes existing %s", json.dumps({"codes": flat}, ensure_ascii=False))
            return flat

    texts = queries3 if queries3 else [user_question]
    try:
        ranked = route_from_texts(texts, topk=3) or []
        codes = [lbl for (lbl, _s) in ranked]
        log.info("route.codes inferred %s", json.dumps({"texts": texts, "codes": codes}, ensure_ascii=False))
        return codes
    except Exception as e:
        log.warning("route.codes inference failed: %s", e)
        return []

def _snapshot_intent(intent, role_name, collection, user_question):
    arts = [str(x).strip() for x in (_get(intent, "article_numbers", []) or []) if str(x).strip()]
    apps = [str(x).strip() for x in (_get(intent, "application_numbers", []) or []) if str(x).strip()]
    queries3 = [s for s in (_get(intent, "queries", []) or []) if isinstance(s, str) and s.strip()][:3]

    codes = _ensure_codes_for_role(intent, role_name, queries3, user_question)

    snap = {
        "role": role_name,
        "collection": collection,
        "articles": arts,
        "applications": apps,
        "queries3": queries3,
        "codes": codes,
    }
    log.info("route.snapshot %s", json.dumps(snap, ensure_ascii=False))
    return arts, queries3, codes

def retrieve_best(collection, intent, user_question, role_name, topk=10):
    arts, queries3, codes = _snapshot_intent(intent, role_name, collection, user_question)

    if arts:
        log.info("route.choose by_article%s", "+code" if codes else "")
        hits = rag_api.by_article(collection, arts, codes=codes, topk=topk) or []
        if hits:
            return hits, "by_article" + ("+code" if codes else "")

    if queries3:
        log.info("route.choose by_queries%s", "+code" if codes else "")
        hits = rag_api.by_texts(collection, queries3, codes=codes, topk=topk) or []
        if hits:
            return hits, "by_queries" + ("+code" if codes else "")

    log.info("route.choose by_question%s", "+code" if codes else "")
    hits = rag_api.by_texts(collection, [user_question], codes=codes, topk=topk) or []
    return hits, "by_question" + ("+code" if codes else "")
