"""Structured terminal and file logging for the RAG ingestion pipeline."""

from __future__ import annotations

import logging
import re
import sys
from pathlib import Path
from typing import Any, Optional

SUCCESS_LEVEL = 25
logging.addLevelName(SUCCESS_LEVEL, "SUCCESS")

_SENSITIVE_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"(AIza[0-9A-Za-z\-_]{20,})"), "[REDACTED_GEMINI_KEY]"),
    (re.compile(r"(gsk_[0-9A-Za-z]{20,})"), "[REDACTED_GROQ_KEY]"),
    (re.compile(r"(eyJ[0-9A-Za-z\-_]+\.[0-9A-Za-z\-_]+\.[0-9A-Za-z\-_]+)"), "[REDACTED_JWT]"),
    (re.compile(r"(Bearer\s+)[0-9A-Za-z\-_.]+", re.IGNORECASE), r"\1[REDACTED_TOKEN]"),
    (
        re.compile(
            r"((?:api[_-]?key|password|secret|service[_-]?role[_-]?key|token)\s*[=:]\s*)([^\s,;'\"]+)",
            re.IGNORECASE,
        ),
        r"\1[REDACTED]",
    ),
)


def redact_sensitive(text: str) -> str:
    """Mask potential API keys, JWTs, or secrets in log messages."""
    sanitized = text
    for pattern, replacement in _SENSITIVE_PATTERNS:
        sanitized = pattern.sub(replacement, sanitized)
    return sanitized


class SensitiveDataFilter(logging.Filter):
    """Logging filter that redacts credentials from formatted messages."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = redact_sensitive(record.msg)
        if record.args:
            if isinstance(record.args, tuple):
                record.args = tuple(
                    redact_sensitive(arg) if isinstance(arg, str) else arg
                    for arg in record.args
                )
            elif isinstance(record.args, dict):
                record.args = {
                    k: (redact_sensitive(v) if isinstance(v, str) else v)
                    for k, v in record.args.items()
                }
        return True


class PipelineFormatter(logging.Formatter):
    """Reusable formatter displaying timestamp, level, module/stage tag, and message."""

    def __init__(self) -> None:
        super().__init__(
            fmt="%(asctime)s | [%(levelname)s] | [%(stage)s] %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )

    def format(self, record: logging.LogRecord) -> str:
        if not hasattr(record, "stage"):
            record.stage = record.name.split(".")[-1].upper()
        formatted = super().format(record)
        return redact_sensitive(formatted)


class StageLogger(logging.LoggerAdapter):
    """Logger adapter that binds a stage/module tag and adds a `.success()` helper."""

    def __init__(self, logger: logging.Logger, stage: str) -> None:
        super().__init__(logger, {"stage": stage.upper()})
        self.stage = stage.upper()

    def process(self, msg: Any, kwargs: dict[str, Any]) -> tuple[Any, dict[str, Any]]:
        extra = kwargs.setdefault("extra", {})
        extra.setdefault("stage", self.stage)
        return msg, kwargs

    def success(self, msg: str, *args: Any, **kwargs: Any) -> None:
        """Log a verified milestone at SUCCESS level (25)."""
        if self.isEnabledFor(SUCCESS_LEVEL):
            msg, kwargs = self.process(msg, kwargs)
            self.logger.log(SUCCESS_LEVEL, msg, *args, **kwargs)

    def progress(self, msg: str, *args: Any, **kwargs: Any) -> None:
        """Log batch-level progress under the PROGRESS tag."""
        extra = kwargs.setdefault("extra", {})
        extra["stage"] = "PROGRESS"
        self.logger.info(msg, *args, **kwargs)


def get_logger(
    name: str = "ingestion",
    *,
    level: str = "INFO",
    log_file: Optional[Path] = None,
) -> logging.Logger:
    """Create or retrieve a configured root ingestion logger."""
    logger = logging.getLogger(name)
    resolved_level = getattr(logging, level.upper(), logging.INFO)
    logger.setLevel(resolved_level)

    if logger.handlers:
        return logger

    formatter = PipelineFormatter()
    sensitive_filter = SensitiveDataFilter()

    stream_handler = logging.StreamHandler(sys.stdout)
    stream_handler.setLevel(resolved_level)
    stream_handler.setFormatter(formatter)
    stream_handler.addFilter(sensitive_filter)
    logger.addHandler(stream_handler)

    if log_file is not None:
        log_file.parent.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(log_file, encoding="utf-8")
        file_handler.setLevel(resolved_level)
        file_handler.setFormatter(formatter)
        file_handler.addFilter(sensitive_filter)
        logger.addHandler(file_handler)

    logger.propagate = False
    return logger


def get_stage_logger(
    stage: str,
    base_logger: Optional[logging.Logger] = None,
    *,
    level: str = "INFO",
) -> StageLogger:
    """Return a StageLogger bound to a specific pipeline stage (e.g. DATA, DOCS, CHUNK)."""
    root = base_logger or get_logger("ingestion", level=level)
    return StageLogger(root, stage)
