from __future__ import annotations
import os
import logging
import traceback
from pathlib import Path
from typing import Any, Optional, Mapping

from logging.handlers import RotatingFileHandler

log_dir = Path(os.getenv("LOG_DIR", "/app/logs"))

if not log_dir.exists():
    repo_root = Path(__file__).resolve().parents[2]
    log_dir = repo_root / "logs"

log_dir.mkdir(parents=True, exist_ok=True)
_LOG_PATH = log_dir / "bot_errors.log"

_MAX_BYTES = 5_000_000
_BACKUPS   = 5          

def _ensure_logger(path: str = _LOG_PATH) -> logging.Logger:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    logger = logging.getLogger("bot.errors")
    logger.setLevel(logging.INFO)
    logger.propagate = False

    if not logger.handlers:
        fh = RotatingFileHandler(path, maxBytes=_MAX_BYTES, backupCount=_BACKUPS, encoding="utf-8")
        fmt = logging.Formatter(
            fmt="%(asctime)s | %(levelname)s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        fh.setFormatter(fmt)
        logger.addHandler(fh)
    return logger

_logger = _ensure_logger()

def _extract_where_from_exc(exc: BaseException) -> tuple[str, str, int]:
    tb_list = traceback.extract_tb(exc.__traceback__) if exc.__traceback__ else []
    if not tb_list:
        return "<unknown>", "<unknown>", -1
    last = tb_list[-1]
    return Path(last.filename).name, last.name or "<unknown>", last.lineno or -1


async def log_exception(exc: Exception,
                        message_id: int,
                        chat_id: int,
                        note: str = "",
                        extra: Optional[Mapping[str, Any]] = None) -> None:
    file_name, func_name, line_no = _extract_where_from_exc(exc)

    extra_str = f" | extra={dict(extra)}" if extra else ""
    note_str  = f" | note={note}" if note else ""

    summary = (
        f"[{file_name}:{func_name}:{line_no}] "
        f"chat_id={chat_id} msg_id={message_id} "
        f"| {type(exc).__name__}: {exc}{note_str}{extra_str}"
    )

    tb = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))
    _logger.error(summary + "\n" + tb)
