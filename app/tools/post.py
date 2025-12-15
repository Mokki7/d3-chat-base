from __future__ import annotations
import re
from typing import List

_STRIP_RE = re.compile(r'(?is)(?:^|\n)\s*(?:источники|sources)\s*:\s*.*\Z')
_HDR_RE   = re.compile(r'(?is)(?:^|\n)#{1,3}\s*(источники|sources)\s*\n.*\Z')

def clean_embedded_sources(text: str) -> str:
    if _STRIP_RE.search(text):
        return _HDR_RE.sub('', text).rstrip()
    return text

def attach_sources(final_text: str, sources: List[str]) -> str:
    return f"{final_text.strip()}\n\nИсточники: " + "; ".join(sources)
