from __future__ import annotations
import json, re
from typing import Literal, TypedDict, Optional
from app.services.llm_client import hf_generate

class IntakeResult(TypedDict):
    type: Literal["Rag", "answer"]
    issue: str
    message: str

PROMPT = r"""
Ты — первая линия техподдержки. На вход приходит свободный текст заявки.
Твоя задача — извлечь краткую суть проблемы для базы (RAG) или вернуть пользователю просьбу уточнить.

Правила:
 1. Игнорируй и не включай в ответ номера кабинетов, телефонов, ФИО, внутренние номера, ID.
 2. Если текст осмысленный и технический — верни тип "Rag" и краткую суть.
 3. Если текст бессмысленный/слишком общий/приветствие/рандом — верни тип "answer" и фразу: “Пожалуйста, нормально опишите проблему.”
 4. Формат ответа — строго JSON, без лишнего текста, без переносов до/после.
 5. Язык ответа — русский.
 6. Длина сути — одно короткое предложение, деловой стиль.

Критерии «бессмысленно» (любой из пунктов → "answer"):
 • 1–2 слова без техконтекста (например: «привет», «пока», «помогите», «сломалось»).
 • Нет признаков техпроблем: слов типа «не работает», «ошибка», «вызовы», «подключение», «доступ», «печать», «интернет», «почта», «телефон», «принтер», «сервер», «VPN», «заменить картридж», и т.п.
 • Набор несвязанных слов.

Строгий JSON-формат
{
  "type": "Rag | answer",
  "issue": "краткая суть проблемы (если type = Rag) или пустая строка",
  "message": "Пожалуйста, нормально опишите проблему. (только если type = answer)"
}

Примеры

Вход:
«Телефонный аппарат. Требуется проверить, на номер 9620 никто не может дозвониться, вызовы не проходят, каб 1214.»
Выход:
{"type":"Rag","issue":"Проверить телефонный аппарат: не проходят входящие вызовы.","message":""}

Вход:
«привет пока»
Выход:
{"type":"answer","issue":"","message":"Пожалуйста, нормально опишите проблему."}
"""

def _strip_fences(s: str) -> str:
    s = s.strip()
    s = re.sub(r"^```[a-zA-Z]*\s*", "", s)
    s = re.sub(r"\s*```$", "", s)
    return s.strip()

def _safe_parse_json(s: str) -> Optional[dict]:
    try:
        return json.loads(_strip_fences(s))
    except Exception:
        return None

async def analyze_ticket(text: str) -> IntakeResult:
    user_prompt = f"Вход:\n{text}\n\nВыход:"
    raw = await hf_generate(
        system=PROMPT,
        user=user_prompt,
        max_tokens=200,
        temperature=0.1,
    )
    data = _safe_parse_json(raw) or {}
    t = data.get("type") if data.get("type") in ("Rag", "answer") else "answer"
    issue = data.get("issue") if isinstance(data.get("issue"), str) else ""
    message = data.get("message") if isinstance(data.get("message"), str) else ""

    if t == "answer" and not message:
        message = "Пожалуйста, нормально опишите проблему."
    if t == "Rag" and not issue:
        return {"type": "answer", "issue": "", "message": "Пожалуйста, нормально опишите проблему."}
    return {"type": t, "issue": issue, "message": message}
