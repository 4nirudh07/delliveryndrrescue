import json
import logging
from datetime import datetime, timezone
from typing import Any
from .config import get_settings
from .pii import scrub_pii_for_logs, scrub_dict_for_logs


class SafeJsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "msg": scrub_pii_for_logs(record.getMessage()),
        }
        extra = getattr(record, "extra_data", None)
        if isinstance(extra, dict):
            payload["data"] = scrub_dict_for_logs(extra)
        if record.exc_info:
            payload["exc"] = scrub_pii_for_logs(self.formatException(record.exc_info))
        return json.dumps(payload, ensure_ascii=False)


def get_logger(name: str) -> logging.Logger:
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(SafeJsonFormatter())
        logger.addHandler(handler)
        settings = get_settings()
        logger.setLevel(getattr(logging, settings.log_level.upper(), logging.INFO))
        logger.propagate = False
    return logger


def log_event(logger: logging.Logger, level: str, message: str, **data: Any) -> None:
    fn = getattr(logger, level.lower(), logger.info)
    fn(message, extra={"extra_data": data})
