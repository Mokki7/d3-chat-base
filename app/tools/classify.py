from app.services.router_classifier.classifier import classify_request

async def classify(user_query, prev_intent=None, prev_answer=None, dialog_tail=None, temperature=0.1):
    return await classify_request(
        user_query=user_query,
        prev_intent=prev_intent,
        prev_answer=prev_answer,
        temperature=temperature,
        dialog_tail=dialog_tail,
    )

def is_quick_reply(decision):
    t = ((decision or {}).get("type") or "").upper()
    return t in {"PROMPT_INJECTION", "IRRELEVANT_QUERY", "CHIT_CHAT", "CLARIFICATION_NEEDED"}

def quick_reply_text(decision):
    t = ((decision or {}).get("type") or "").upper()
    if t == "PROMPT_INJECTION":
        return "Запрос похож на попытку изменить правила работы ассистента. Я не могу выполнить такие инструкции."
    if t == "IRRELEVANT_QUERY":
        return "Я юридический ассистент по нормативным актам РК. Сформулируйте вопрос по ним."
    if t == "CHIT_CHAT":
        return ("Здравствуйте! 👋 Я помогаю по ТК РК, закупкам Самрук-Қазына и другим законам РК.\n"
                "Задайте ваш вопрос.")
    if t == "CLARIFICATION_NEEDED":
        reply = (decision or {}).get("reply")
        if reply:
            return reply
        qs = (decision or {}).get("questions_needed") or []
        if qs:
            return "Уточните, пожалуйста: " + " ".join(f"{i+1}) {q}" for i, q in enumerate(qs[:2]))
        return "Уточните, пожалуйста, детали (кодекс/статья/контекст)."
    return ""
