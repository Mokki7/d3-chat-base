from sqlalchemy.ext.asyncio import AsyncSession
from app.core.deps import resolve_role_and_collection
from app.core.logging import get_logger

log = get_logger("app.tools.routing")

async def resolve_role_collection(session: AsyncSession, user):
    return await resolve_role_and_collection(user, session)

def infer_codes_for_role(role_name, probe_texts):
    if role_name not in {"admin", "npa"}:
        return []
    try:
        from app.services.router_classifier.code_inferer import route_from_texts

        texts = [t.strip() for t in (probe_texts or []) if isinstance(t, str) and t.strip()]
        if not texts:
            return []
        pairs = route_from_texts(
            texts=texts,
            topk=3,
            min_score=0.35,
            exclude_codes=None,
        )
        codes = [code for code, _score in pairs]
        log.info("routing.codes %s", {"texts": texts, "codes": codes})
        return codes
    except Exception as e:
        log.exception("infer_codes_for_role failed: %s", e)
        return []
