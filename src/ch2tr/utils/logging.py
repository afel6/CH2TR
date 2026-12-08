"""Fail-loudly CLI error helper and structured logging."""

from __future__ import annotations

import logging
import sys
from typing import NoReturn


def get_logger(name: str) -> logging.Logger:
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(logging.Formatter("[%(levelname)s] %(message)s"))
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
    return logger


def die(message: str, exit_code: int = 2) -> NoReturn:
    """Print one clean error line to stderr and exit without a traceback."""
    print(f"ERROR: {message}", file=sys.stderr)
    raise SystemExit(exit_code)
