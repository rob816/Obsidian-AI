import logging
from pathlib import Path

from obsidian_ai.logging_setup import configure_logging


def _reset_logging() -> None:
    root = logging.getLogger()
    for handler in list(root.handlers):
        root.removeHandler(handler)
        handler.close()


def test_configure_logging_writes_to_file(tmp_path: Path):
    _reset_logging()
    log_file = tmp_path / "server.log"
    try:
        configure_logging(log_file=log_file)
        logging.getLogger("obsidian_ai.test").info("hello from test")
        for handler in logging.getLogger().handlers:
            handler.flush()

        assert log_file.exists()
        assert "hello from test" in log_file.read_text()
    finally:
        _reset_logging()


def test_configure_logging_creates_missing_parent_directories(tmp_path: Path):
    _reset_logging()
    log_file = tmp_path / "nested" / "logs" / "server.log"
    try:
        configure_logging(log_file=log_file)
        assert log_file.parent.is_dir()
    finally:
        _reset_logging()


def test_configure_logging_without_file_only_logs_to_stream():
    _reset_logging()
    try:
        configure_logging(log_file=None)
        handlers = logging.getLogger().handlers
        assert len(handlers) == 1
        assert isinstance(handlers[0], logging.StreamHandler)
    finally:
        _reset_logging()
