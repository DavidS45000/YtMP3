"""Tests du relais entre `logging` et le journal affiché."""

import logging

import pytest

from youtubemp3.gui.log_bridge import LogBridge, LogEntry, QtLogHandler, to_log_entry


def make_record(logger_name: str, level: int, message: str = "message") -> logging.LogRecord:
    """Fabrique un enregistrement `logging` minimal.

    Args:
        logger_name: Nom du logger émetteur.
        level: Niveau de l'enregistrement.
        message: Texte du message.

    Returns:
        Enregistrement prêt à convertir.
    """
    return logging.LogRecord(logger_name, level, __file__, 1, message, None, None)


@pytest.mark.parametrize(
    ("logger_name", "level", "expected_technical"),
    [
        ("youtubemp3.io.downloader", logging.DEBUG, True),
        ("youtubemp3.io.downloader", logging.INFO, True),
        ("youtubemp3.io.metadata", logging.DEBUG, True),
        ("youtubemp3.io.downloader", logging.WARNING, False),
        ("youtubemp3.gui.main_window", logging.INFO, False),
    ],
)
def test_to_log_entry_flags_raw_ytdlp_output_as_technical(
    logger_name: str,
    level: int,
    expected_technical: bool,
) -> None:
    """Vérifie que seule la sortie brute de yt-dlp sous WARNING est classée technique."""
    entry = to_log_entry(make_record(logger_name, level))

    assert entry.technical is expected_technical


def test_log_entry_is_problem_from_warning() -> None:
    """Vérifie que les avertissements et erreurs sont signalés comme problèmes."""
    warning_entry = to_log_entry(make_record("x", logging.WARNING))
    info_entry = to_log_entry(make_record("x", logging.INFO))

    assert (warning_entry.is_problem, info_entry.is_problem) == (True, False)


def test_qt_log_handler_publishes_entries() -> None:
    """Vérifie que le gestionnaire publie chaque message sur le signal du relais."""
    bridge = LogBridge()
    received_entries: list[LogEntry] = []
    bridge.entry_logged.connect(received_entries.append)
    test_logger = logging.getLogger("youtubemp3.tests.bridge")
    handler = QtLogHandler(bridge)
    test_logger.addHandler(handler)
    test_logger.setLevel(logging.INFO)

    test_logger.info("Conversion de %s", "Teardrop")

    test_logger.removeHandler(handler)
    assert [entry.message for entry in received_entries] == ["Conversion de Teardrop"]
