"""Stderr/file logging configuration. Never log to stdout — it corrupts the stdio JSON-RPC stream."""

from __future__ import annotations

import logging
import sys


def configure_logging(level: int = logging.INFO) -> None:
    logging.basicConfig(level=level, stream=sys.stderr, format="%(asctime)s %(name)s %(message)s")
    # httpx (used by the ollama/mcp clients) logs every request at INFO - too noisy for
    # normal operation, but still visible at DEBUG if someone needs to diagnose it.
    logging.getLogger("httpx").setLevel(logging.WARNING)
