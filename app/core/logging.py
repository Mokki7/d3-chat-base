# app/core/logging.py
from __future__ import annotations
import logging
import sys

try:
    from colorlog import ColoredFormatter
    from colorlog.escape_codes import escape_codes
    _HAS_COLOR = True
except Exception:
    _HAS_COLOR = False

_DEF_FMT = "%(log_color)s[%(asctime)s] %(levelname)-8s%(reset)s %(name_color)s%(name)s%(reset)s: %(message_color)s%(message)s%(reset)s"
_DEF_DATEFMT = "%Y-%m-%d %H:%M:%S"

_NAME_COLOR_MAP: dict[str, str] = {
    "app.api.v1.ws": "blue",
    "app.services.new_rag_service": "green", #black, red, green, yellow, blue, magenta, cyan, white, reset
    "app.services.llm_client": "yellow",
    "app.repositories.message_repo": "cyan",
}

class _NameColorFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        if _HAS_COLOR:
            name_color = ""
            if record.name in _NAME_COLOR_MAP:
                name_color = _NAME_COLOR_MAP[record.name]
            else:
                for prefix, c in _NAME_COLOR_MAP.items():
                    if record.name.startswith(prefix + "."):
                        name_color = c
                        break
            record.name_color = escape_codes.get(name_color, "")

            msg_color = ""
            if record.name in _NAME_COLOR_MAP:
                msg_color = _NAME_COLOR_MAP[record.name]
            else:
                for prefix, c in _NAME_COLOR_MAP.items():
                    if record.name.startswith(prefix + "."):
                        msg_color = c
                        break
            record.message_color = escape_codes['bold'] + escape_codes.get(msg_color, "")
        else:
            record.name_color = ""
            record.message_color = ""
        return True

def init_logging(level: int = logging.INFO) -> None:
    if getattr(init_logging, "_initialized", False):
        return

    root = logging.getLogger()
    root.setLevel(level)

    handler = logging.StreamHandler(sys.stdout)

    if _HAS_COLOR:
        formatter = ColoredFormatter(
            _DEF_FMT,
            datefmt=_DEF_DATEFMT,
            log_colors={
                "DEBUG":    "cyan",
                "INFO":     "green",
                "WARNING":  "yellow",
                "ERROR":    "red",
                "CRITICAL": "red,bg_white",
            },
            reset=True,
            secondary_log_colors={},
            style="%",
        )
    else:
        formatter = logging.Formatter(
            fmt="[%(asctime)s] %(levelname)-8s %(name)s: %(message)s",
            datefmt=_DEF_DATEFMT,
        )

    handler.setFormatter(formatter)
    handler.addFilter(_NameColorFilter())

    root.handlers.clear()
    root.addHandler(handler)

    init_logging._initialized = True

def get_logger(name: str | None = None) -> logging.Logger:
    init_logging()
    return logging.getLogger(name or "app")
