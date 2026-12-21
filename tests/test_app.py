"""Tests du démarrage de l'application : journalisation."""

import logging
from collections.abc import Iterator
from pathlib import Path

import pytest

from youtubemp3.app import LOG_FILE_NAME, configure_logging
from youtubemp3.gui.log_bridge import LogBridge, LogEntry


@pytest.fixture
def isolated_logging() -> Iterator[None]:
    """Rétablit la journalisation globale après le test, qui la reconfigure.

    Yields:
        Rien : le test s'exécute avec la journalisation qu'il configure.
    """
    root_logger = logging.getLogger()
    app_logger = logging.getLogger("youtubemp3")
    saved_handlers, saved_level = root_logger.handlers[:], root_logger.level
    saved_app_level = app_logger.level
    yield
    for handler in root_logger.handlers:
        if handler not in saved_handlers:
            handler.close()
    root_logger.handlers[:] = saved_handlers
    root_logger.setLevel(saved_level)
    app_logger.setLevel(saved_app_level)


@pytest.mark.usefixtures("isolated_logging")
def test_configure_logging_writes_file_and_feeds_interface(tmp_path: Path) -> None:
    """Vérifie que le journal va dans le fichier et dans l'interface, détail yt-dlp compris."""
    log_bridge = LogBridge()
    received: list[LogEntry] = []
    log_bridge.entry_logged.connect(received.append)

    log_file = configure_logging(tmp_path / "logs", log_bridge)
    logging.getLogger("youtubemp3.io.downloader").debug("[download] 10.0%")
    logging.getLogger("autre.bibliotheque").debug("bruit ignoré")
    for handler in logging.getLogger().handlers:
        handler.flush()

    assert log_file == tmp_path / "logs" / LOG_FILE_NAME
    assert "[download] 10.0%" in log_file.read_text(encoding="utf-8")
    assert [entry.message for entry in received] == ["[download] 10.0%"]
    assert received[0].technical
