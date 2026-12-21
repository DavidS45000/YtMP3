"""Acheminement des messages de `logging` vers le journal affiché dans l'application."""

import logging
from dataclasses import dataclass
from datetime import datetime

from PySide6.QtCore import QObject, Signal

TECHNICAL_LOGGER_PREFIXES = ("youtubemp3.io.downloader", "youtubemp3.io.metadata")


@dataclass(frozen=True, slots=True)
class LogEntry:
    """Une ligne du journal affiché.

    Attributes:
        timestamp: Heure d'émission.
        level: Niveau `logging` (INFO, WARNING…).
        message: Texte du message.
        technical: `True` pour la sortie brute de yt-dlp et ffmpeg, masquée par défaut.
    """

    timestamp: datetime
    level: int
    message: str
    technical: bool

    @property
    def is_problem(self) -> bool:
        """Indique si la ligne signale un avertissement ou une erreur.

        Returns:
            `True` à partir du niveau WARNING.
        """
        return self.level >= logging.WARNING


def to_log_entry(record: logging.LogRecord) -> LogEntry:
    """Convertit un enregistrement `logging` en ligne de journal.

    Une ligne est technique quand elle vient de yt-dlp (relayé par le téléchargeur ou la
    lecture des titres) sous le niveau WARNING : utile au diagnostic, bruyante au quotidien.

    Args:
        record: Enregistrement émis par un logger.

    Returns:
        La ligne correspondante.
    """
    from_ytdlp = record.name.startswith(TECHNICAL_LOGGER_PREFIXES)
    return LogEntry(
        timestamp=datetime.fromtimestamp(record.created),
        level=record.levelno,
        message=record.getMessage(),
        technical=from_ytdlp and record.levelno < logging.WARNING,
    )


class LogBridge(QObject):
    """Relaie les lignes de journal vers le fil de l'interface.

    Le signal traverse les fils en file d'attente Qt : un message émis pendant une
    conversion, hors du fil de l'interface, est affiché sans risque.

    Attributes:
        entry_logged: Émis avec chaque `LogEntry`.
    """

    entry_logged = Signal(object)


class QtLogHandler(logging.Handler):
    """Gestionnaire `logging` qui publie chaque message sur un `LogBridge`."""

    def __init__(self, bridge: LogBridge) -> None:
        """Associe le gestionnaire à son relais Qt.

        Args:
            bridge: Relais dont le signal transportera les lignes.
        """
        super().__init__(level=logging.DEBUG)
        self._bridge = bridge

    def emit(self, record: logging.LogRecord) -> None:
        """Publie un enregistrement sur le signal du relais.

        Args:
            record: Enregistrement à publier.
        """
        try:
            self._bridge.entry_logged.emit(to_log_entry(record))
        except Exception:
            # Un journal qui plante ne doit jamais faire planter la conversion qu'il décrit.
            self.handleError(record)
