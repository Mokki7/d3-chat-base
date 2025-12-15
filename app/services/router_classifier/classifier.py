import json
from app.services.llm_client import hf_generate_chat
from app.services.router_classifier.prompts import COMBINED_ROUTER_PROMPT

_ALLOWED_TYPES = {"LEGAL_QUERY", "CHIT_CHAT", "CLARIFICATION_NEEDED", "PROMPT_INJECTION", "IRRELEVANT_QUERY"}

def _safe_json(s):
    s = (s or "").strip()
    if s.startswith("```"):
        s = s.strip("`").strip()
        if s.lower().startswith("json"):
            s = s[4:].strip()
    return json.loads(s)

def _norm_lang(x):
    x = (x or "ru").strip().lower()
    return x if x in {"ru", "kk"} else "ru"

def _to_str_list(xs, limit=None):
    out = []
    for x in xs or []:
        if isinstance(x, (str, int)):
            v = str(x).strip()
            if v:
                out.append(v)
    return out[:limit] if (limit is not None) else out

async def classify_request(user_query, prev_intent=None, prev_answer=None, temperature=0.2, dialog_tail=None):
    payload = {
        "user_query": user_query,
        "prev_intent": prev_intent or None,
        "prev_answer": prev_answer or None,
        "dialog_tail": dialog_tail or None,
    }

    messages = [
        {"role": "system", "content": COMBINED_ROUTER_PROMPT},
        {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
    ]

    try:
        raw = await hf_generate_chat(messages=messages, max_tokens=400, temperature=temperature, mode="instruct")
        obj = _safe_json(raw)
    except Exception:
        obj = {"type": "IRRELEVANT_QUERY"}

    t = ((obj.get("type") or "").upper())
    if t not in _ALLOWED_TYPES:
        t = "IRRELEVANT_QUERY"

    if t == "LEGAL_QUERY":
        lang = _norm_lang(obj.get("language"))
        qs   = _to_str_list(obj.get("queries"), limit=3)
        arts = _to_str_list(obj.get("article_numbers"))
        apps = _to_str_list(obj.get("application_numbers"))
        print(f"OBJ LEGAL QUERY: {obj}")
        return {
            "type": "LEGAL_QUERY",
            "language": lang,
            "query": user_query,
            "queries": qs,
            "article_numbers": arts,
            "application_numbers": apps,
        }

    reply = obj.get("reply") or ""
    qn    = obj.get("questions_needed") or []

    res = {
        "type": t,
        "language": "ru",
        "query": user_query,
        "queries": [],
        "article_numbers": [],
        "application_numbers": [],
    }

    if t in {"CHIT_CHAT", "PROMPT_INJECTION", "IRRELEVANT_QUERY"}:
        if reply:
            res["reply"] = str(reply)
        return res

    if t == "CLARIFICATION_NEEDED":
        if reply:
            res["reply"] = str(reply)
        res["questions_needed"] = _to_str_list(qn, limit=3)
        return res

    return res
