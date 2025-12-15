from __future__ import annotations
from enum import Enum
from typing import List, Tuple, Optional
from pydantic import BaseModel, Field

class RouterType(str, Enum):
    LEGAL_QUERY = "LEGAL_QUERY"
    CHIT_CHAT = "CHIT_CHAT"
    CLARIFICATION_NEEDED = "CLARIFICATION_NEEDED"
    PROMPT_INJECTION = "PROMPT_INJECTION"
    IRRELEVANT_QUERY = "IRRELEVANT_QUERY"

class RouteDecision(BaseModel):
    query: str
    questions: List[str] = []
    keywords: List[str] = []
    user_intent: Optional[str] = None
    article_numbers: List[str] = []
    language: Optional[str] = None
    router_type: RouterType
    code: List[Tuple[str, float]] = Field(default_factory=list)
    rag_query: Optional[str] = None
