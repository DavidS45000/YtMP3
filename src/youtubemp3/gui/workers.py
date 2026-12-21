"""Fils d'exécution qui sortent les traitements longs du fil de l'interface."""

import logging
import queue
import threading

from PySide6.QtCore import QThread, Signal

from youtubemp3.core.options import ConversionRequest
from youtubemp3.core.progress import ProgressUpdate
from youtubemp3.io.dependencies import MissingDependencyError
from youtubemp3.io.downloader import ConversionCancelledError, ConversionError, convert_to_mp3
from youtubemp3.io.metadata import MetadataError, fetch_link_metadata
from youtubemp3.io.updater import UpdateError, update_ytdlp

logger = logging.getLogger(__name__)


class ConversionThread(QThread):
    """Convertit un élément de la file en arrière-plan et en publie l'avancement.

    Attributes:
        progressed: Émis avec l'identifiant de l'élément et un `ProgressUpdate`.
        succeeded: Émis avec l'identifiant de l'élément et la liste des MP3 produits.
        failed: Émis avec l'identifiant de l'élément et un message d'erreur lisible.
        cancelled: Émis avec l'identifiant de l'élément arrêté sur demande.
    """

    progressed = Signal(int, object)
    succeeded = Signal(int, list)
    failed = Signal(int, str)
    cancelled = Signal(int)

    def __init__(self, item_id: int, request: ConversionRequest) -> None:
        """Prépare la conversion sans la lancer.

        Args:
            item_id: Identifiant de l'élément de file converti.
            request: Demande de conversion à exécuter.
        """
        super().__init__()
        self.item_id = item_id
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
            self.cancelled.emit(self.item_id)
        except (ConversionError, MissingDependencyError) as error:
            self.failed.emit(self.item_id, str(error))
        except Exception as error:
            # Filet de sécurité : une exception imprévue ne doit pas tuer le fil en silence.
            logger.exception("Erreur inattendue pendant la conversion")
            self.failed.emit(self.item_id, f"Erreur inattendue : {error}")
        else:
            self.succeeded.emit(self.item_id, produced_files)

    def _publish_progress(self, update: ProgressUpdate) -> None:
        """Transmet un état d'avancement au fil de l'interface.

        Args:
            update: État d'avancement reçu de la conversion.
        """
        self.progressed.emit(self.item_id, update)


class MetadataThread(QThread):
    """Lit en arrière-plan le titre des liens ajoutés, un à la fois.

    Le fil vit tant que l'application tourne et attend les demandes dans une file interne.

    Attributes:
        resolved: Émis avec l'identifiant de l'élément et ses `LinkMetadata`.
        unresolved: Émis avec l'identifiant de l'élément quand YouTube n'a rien livré.
    """

    resolved = Signal(int, object)
    unresolved = Signal(int, str)

    def __init__(self) -> None:
        """Prépare le fil avec une file de demandes vide."""
        super().__init__()
        self._pending_requests: queue.SimpleQueue[tuple[int, ConversionRequest] | None] = (
            queue.SimpleQueue()
        )

    def enqueue(self, item_id: int, request: ConversionRequest) -> None:
        """Demande la lecture du titre d'un élément.

        Args:
            item_id: Identifiant de l'élément de file.
            request: Demande de conversion dont on veut le titre.
        """
        self._pending_requests.put((item_id, request))

    def stop(self) -> None:
        """Demande l'arrêt du fil après la lecture en cours."""
        self._pending_requests.put(None)

    def run(self) -> None:
        """Traite les demandes jusqu'à l'arrêt."""
        while (pending := self._pending_requests.get()) is not None:
            item_id, request = pending
            try:
                metadata = fetch_link_metadata(request)
            except MetadataError as error:
                self.unresolved.emit(item_id, str(error))
            except Exception as error:
                logger.exception("Erreur inattendue pendant la lecture d'un titre")
                self.unresolved.emit(item_id, str(error))
            else:
                self.resolved.emit(item_id, metadata)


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
