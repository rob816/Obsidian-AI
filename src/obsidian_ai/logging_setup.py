"""Stderr + rotating-file logging configuration. Never log to stdout — it corrupts
the stdio JSON-RPC stream.

A file handler matters here specifically because Claude Desktop owns this process's
stderr - there's no guarantee the user has any easy way to see it. A log file under
the project's own data/ directory is somewhere they can always go look.

force=True matters: FastMCP's own __init__ calls logging.basicConfig() with a
RichHandler before this ever runs (mcp = FastMCP(...) executes at server.py import
time, ahead of our lifespan). Without force=True, our basicConfig call here is a
silent no-op - the root logger already has handlers, so ours never actually attach
and the log file stays empty no matter how much the server actually does.
"""

from __future__ import annotations

import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

_FORMAT = "%(asctime)s %(levelname)s %(name)s %(message)s"


def configure_logging(level: int = logging.INFO, log_file: Path | None = None) -> None:
    formatter = logging.Formatter(_FORMAT)
    handlers: list[logging.Handler] = [logging.StreamHandler(sys.stderr)]

    if log_file is not None:
        log_file.parent.mkdir(parents=True, exist_ok=True)
        handlers.append(RotatingFileHandler(log_file, maxBytes=2_000_000, backupCount=3))

    for handler in handlers:
        handler.setFormatter(formatter)

    logging.basicConfig(level=level, handlers=handlers, force=True)
    # httpx (used by the ollama/mcp clients) logs every request at INFO - too noisy for
    # normal operation, but still visible at DEBUG if someone needs to diagnose it.
    logging.getLogger("httpx").setLevel(logging.WARNING)
    # The SDK's own "Processing request of type CallToolRequest" line doesn't say
    # which tool or with what arguments - our own tools/*.py log that instead, with
    # actual content. Quieted here so it doesn't drown out the useful lines.
    logging.getLogger("mcp.server.lowlevel.server").setLevel(logging.WARNING)
