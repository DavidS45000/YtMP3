"""Fils d'exécution qui sortent les traitements longs du fil de l'interface."""

import logging
import threading

from PySide6.QtCore import QThread, Signal

from youtubemp3.core.options import ConversionRequest
from youtubemp3.core.progress import ProgressUpdate
from youtubemp3.io.dependencies import MissingDependencyError
from youtubemp3.io.downloader import ConversionCancelledError, ConversionError, convert_to_mp3
from youtubemp3.io.updater import UpdateError, update_ytdlp

logger = logging.getLogger(__name__)


class ConversionThread(QThread):
    """Exécute une conversion en arrière-plan et en publie l'avancement par signaux.

    Attributes:
        progressed: Émis avec un `ProgressUpdate` à chaque étape.
        succeeded: Émis avec la liste des MP3 produits.
        failed: Émis avec un message d'erreur lisible.
        cancelled: Émis quand la conversion s'est arrêtée sur demande.
    """

    progressed = Signal(object)
    succeeded = Signal(list)
    failed = Signal(str)
    cancelled = Signal()

    def __init__(self, request: ConversionRequest) -> None:
        """Prépare la conversion sans la lancer.

        Args:
            request: Demande de conversion à exécuter.
        """
        super().__init__()
        self._request = request
        self._cancel_event = threading.Event()

    def request_cancel(self) -> None:
        """Demande l'arrêt de la conversion, pris en compte au prochain bloc téléchargé."""
        self._cancel_event.set()

    def run(self) -> None:
        """Exécute la conversion et émet le signal correspondant à son issue."""
        try:
            produced_files = convert_to_mp3(
                self._request,
                on_progress=self._publish_progress,
                is_cancel_requested=self._cancel_event.is_set,
            )
        except ConversionCancelledError:
            self.cancelled.emit()
        except (ConversionError, MissingDependencyError) as error:
            self.failed.emit(str(error))
        except Exception as error:
            # Filet de sécurité : une exception imprévue ne doit pas tuer le fil en silence.
            logger.exception("Erreur inattendue pendant la conversion")
            self.failed.emit(f"Erreur inattendue : {error}")
        else:
            self.succeeded.emit(produced_files)

    def _publish_progress(self, update: ProgressUpdate) -> None:
        """Transmet un état d'avancement au fil de l'interface.

        Args:
            update: État d'avancement reçu de la conversion.
        """
        self.progressed.emit(update)


class UpdateThread(QThread):
    """Met à jour yt-dlp en arrière-plan.

    Attributes:
        succeeded: Émis avec le numéro de la version installée.
        failed: Émis avec un message d'erreur lisible.
    """

    succeeded = Signal(str)
    failed = Signal(str)

    def run(self) -> None:
        """Lance la mise à jour et émet le signal correspondant à son issue."""
        try:
            new_version = update_ytdlp()
        except UpdateError as error:
            self.failed.emit(str(error))
        else:
            self.succeeded.emit(new_version)
