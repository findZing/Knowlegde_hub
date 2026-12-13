"""Structured logging configuration with request ID correlation."""

import logging
import sys
from contextvars import ContextVar

request_id_ctx: ContextVar[str] = ContextVar("request_id", default="-")


class RequestIdFilter(logging.Filter):
    """Logging filter that injects the current `request_id` into log records."""

    def filter(self, record: logging.LogRecord) -> bool:
        """Attach `request_id` attribute to the record.

        Args:
            record: Log record to enrich.

        Returns:
            bool: Always True so the record is emitted.
        """
        record.request_id = request_id_ctx.get()
        return True


def configure_logging(level: int | str) -> None:
    """Configure application-wide structured logging format.

    Args:
        level: Root logging level integer or standard level name from `Settings.LOG_LEVEL`.
    """
    resolved_level = getattr(logging, level.upper()) if isinstance(level, str) else level
    handler = logging.StreamHandler(sys.stdout)
    handler.addFilter(RequestIdFilter())
    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)s | req=%(request_id)s | %(name)s | %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%SZ",
    )
    handler.setFormatter(formatter)

    root_logger = logging.getLogger()
    root_logger.handlers.clear()
    root_logger.setLevel(resolved_level)
    root_logger.addHandler(handler)
