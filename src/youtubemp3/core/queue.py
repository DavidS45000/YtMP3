"""File d'attente des conversions : un lien après l'autre, chacun avec son état."""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

from youtubemp3.core.options import ConversionRequest
from youtubemp3.core.progress import ProgressUpdate, describe_progress

type ItemStatus = Literal["pending", "active", "done", "failed", "cancelled"]

FINISHED_STATUSES: frozenset[ItemStatus] = frozenset({"done", "failed", "cancelled"})


@dataclass(slots=True)
class QueueItem:
    """Un lien de la file et tout ce qu'on sait de lui.

    Attributes:
        item_id: Identifiant stable dans la file, attribué à l'ajout.
        request: Demande de conversion, figée à l'ajout (dossier, débit, playlist).
        status: État courant.
        title: Titre connu de la vidéo ou de la playlist, `None` tant qu'il est inconnu.
        detail: Information secondaire déjà connue (durée, nombre de titres).
        progress: Dernier avancement reçu pendant la conversion.
        produced_files: MP3 produits, une fois la conversion terminée.
        error_message: Raison de l'échec, pour un élément en échec.
    """

    item_id: int
    request: ConversionRequest
    status: ItemStatus = "pending"
    title: str | None = None
    detail: str | None = None
    progress: ProgressUpdate | None = None
    produced_files: list[Path] = field(default_factory=list)
    error_message: str | None = None

    @property
    def download_url(self) -> str:
        """Donne l'URL réellement convertie, qui sert aussi à repérer les doublons.

        Returns:
            URL canonique de la vidéo ou de la playlist visée.
        """
        return self.request.link.build_download_url(self.request.include_playlist)

    @property
    def display_title(self) -> str:
        """Donne le titre à afficher, ou un repli lisible tant qu'il est inconnu.

        Returns:
            Le titre, sinon l'identifiant de la vidéo ou de la playlist.
        """
        if self.title:
            return self.title
        link = self.request.link
        if self.request.targets_playlist:
            return f"Playlist {link.playlist_id}"
        return f"youtu.be/{link.video_id}"


@dataclass(frozen=True, slots=True)
class QueueSummary:
    """Décompte des éléments de la file par état.

    Attributes:
        pending: Éléments en attente.
        active: Élément en cours (0 ou 1).
        done: Éléments convertis.
        failed: Éléments en échec.
        cancelled: Éléments annulés.
    """

    pending: int
    active: int
    done: int
    failed: int
    cancelled: int

    @property
    def total(self) -> int:
        """Compte tous les éléments de la file.

        Returns:
            Nombre total d'éléments.
        """
        return self.pending + self.active + self.done + self.failed + self.cancelled


class DuplicateItemError(ValueError):
    """Levée quand un lien est déjà en attente ou en cours dans la file."""


class ConversionQueue:
    """File ordonnée des conversions, traitée un élément à la fois.

    Aucun élément ne disparaît de lui-même : un élément terminé, en échec ou annulé garde
    sa place jusqu'à `clear_finished` ou `remove`.
    """

    def __init__(self) -> None:
        """Crée une file vide."""
        self._items: list[QueueItem] = []
        self._next_item_id = 1

    @property
    def items(self) -> tuple[QueueItem, ...]:
        """Donne les éléments dans l'ordre d'ajout.

        Returns:
            Copie immuable de la liste des éléments.
        """
        return tuple(self._items)

    def add(self, request: ConversionRequest) -> QueueItem:
        """Ajoute une demande en fin de file.

        Args:
            request: Demande de conversion.

        Returns:
            L'élément créé, en attente.

        Raises:
            DuplicateItemError: Si la même URL est déjà en attente ou en cours.
        """
        candidate = QueueItem(item_id=self._next_item_id, request=request)
        for item in self._items:
            if item.status not in FINISHED_STATUSES and item.download_url == candidate.download_url:
                raise DuplicateItemError(f"Déjà dans la file : {item.display_title}")
        self._items.append(candidate)
        self._next_item_id += 1
        return candidate

    def get(self, item_id: int) -> QueueItem:
        """Retrouve un élément par son identifiant.

        Args:
            item_id: Identifiant de l'élément.

        Returns:
            L'élément.

        Raises:
            KeyError: Si aucun élément ne porte cet identifiant.
        """
        for item in self._items:
            if item.item_id == item_id:
                return item
        raise KeyError(item_id)

    def next_pending(self) -> QueueItem | None:
        """Donne le prochain élément à traiter.

        Returns:
            Le plus ancien élément en attente, ou `None` s'il n'y en a plus.
        """
        return next((item for item in self._items if item.status == "pending"), None)

    def start(self, item_id: int) -> QueueItem:
        """Passe un élément en attente à l'état « en cours ».

        Args:
            item_id: Identifiant de l'élément.

        Returns:
            L'élément démarré.

        Raises:
            KeyError: Si l'élément n'existe pas.
            ValueError: Si l'élément n'est pas en attente, ou si un autre est déjà en cours.
        """
        item = self._require_status(item_id, {"pending"})
        if any(other.status == "active" for other in self._items):
            raise ValueError("Une conversion est déjà en cours.")
        item.status = "active"
        item.error_message = None
        return item

    def update_progress(self, item_id: int, update: ProgressUpdate) -> QueueItem:
        """Enregistre l'avancement d'un élément en cours et son titre réel.

        Args:
            item_id: Identifiant de l'élément.
            update: Avancement reçu de la conversion.

        Returns:
            L'élément mis à jour.

        Raises:
            KeyError: Si l'élément n'existe pas.
            ValueError: Si l'élément n'est pas en cours.
        """
        item = self._require_status(item_id, {"active"})
        item.progress = update
        if update.track_index is None:
            item.title = update.title
        return item

    def complete(self, item_id: int, produced_files: list[Path]) -> QueueItem:
        """Marque un élément en cours comme converti.

        Args:
            item_id: Identifiant de l'élément.
            produced_files: MP3 produits.

        Returns:
            L'élément terminé.

        Raises:
            KeyError: Si l'élément n'existe pas.
            ValueError: Si l'élément n'est pas en cours.
        """
        item = self._require_status(item_id, {"active"})
        item.status = "done"
        item.produced_files = list(produced_files)
        item.progress = None
        return item

    def fail(self, item_id: int, error_message: str) -> QueueItem:
        """Marque un élément en cours comme en échec.

        Args:
            item_id: Identifiant de l'élément.
            error_message: Raison lisible de l'échec.

        Returns:
            L'élément en échec.

        Raises:
            KeyError: Si l'élément n'existe pas.
            ValueError: Si l'élément n'est pas en cours.
        """
        item = self._require_status(item_id, {"active"})
        item.status = "failed"
        item.error_message = error_message
        item.progress = None
        return item

    def cancel(self, item_id: int) -> QueueItem:
        """Annule un élément en attente ou en cours.

        Args:
            item_id: Identifiant de l'élément.

        Returns:
            L'élément annulé.

        Raises:
            KeyError: Si l'élément n'existe pas.
            ValueError: Si l'élément est déjà terminé.
        """
        item = self._require_status(item_id, {"pending", "active"})
        item.status = "cancelled"
        item.progress = None
        return item

    def retry(self, item_id: int) -> QueueItem:
        """Remet en attente un élément en échec ou annulé, en fin de file.

        Args:
            item_id: Identifiant de l'élément.

        Returns:
            L'élément remis en attente.

        Raises:
            KeyError: Si l'élément n'existe pas.
            ValueError: Si l'élément n'est ni en échec ni annulé.
        """
        item = self._require_status(item_id, {"failed", "cancelled"})
        self._items.remove(item)
        self._items.append(item)
        item.status = "pending"
        item.error_message = None
        return item

    def remove(self, item_id: int) -> None:
        """Retire un élément qui n'est pas en cours.

        Args:
            item_id: Identifiant de l'élément.

        Raises:
            KeyError: Si l'élément n'existe pas.
            ValueError: Si l'élément est en cours : il faut l'annuler d'abord.
        """
        item = self._require_status(item_id, {"pending", "done", "failed", "cancelled"})
        self._items.remove(item)

    def clear_finished(self) -> int:
        """Retire les éléments convertis et annulés ; les échecs restent pour être relancés.

        Returns:
            Nombre d'éléments retirés.
        """
        kept_items = [item for item in self._items if item.status not in {"done", "cancelled"}]
        removed_count = len(self._items) - len(kept_items)
        self._items = kept_items
        return removed_count

    def summary(self) -> QueueSummary:
        """Compte les éléments par état.

        Returns:
            Le décompte.
        """
        statuses = [item.status for item in self._items]
        return QueueSummary(
            pending=statuses.count("pending"),
            active=statuses.count("active"),
            done=statuses.count("done"),
            failed=statuses.count("failed"),
            cancelled=statuses.count("cancelled"),
        )

    def _require_status(self, item_id: int, allowed: set[ItemStatus]) -> QueueItem:
        """Retrouve un élément en vérifiant que son état permet l'opération.

        Args:
            item_id: Identifiant de l'élément.
            allowed: États compatibles avec l'opération demandée.

        Returns:
            L'élément.

        Raises:
            KeyError: Si l'élément n'existe pas.
            ValueError: Si l'état de l'élément n'est pas dans `allowed`.
        """
        item = self.get(item_id)
        if item.status not in allowed:
            raise ValueError(f"Opération impossible sur un élément « {item.status} ».")
        return item


def describe_summary(summary: QueueSummary) -> str:
    """Rédige le décompte de la file, sans les états vides.

    Args:
        summary: Décompte de la file.

    Returns:
        Phrase courte, ou « File vide » s'il n'y a rien.

    Example:
        >>> describe_summary(QueueSummary(pending=2, active=1, done=3, failed=0, cancelled=0))
        '3 prêts · 1 en cours · 2 en attente'
    """
    parts = [
        (summary.done, "prêt", "prêts"),
        (summary.active, "en cours", "en cours"),
        (summary.pending, "en attente", "en attente"),
        (summary.failed, "échec", "échecs"),
        (summary.cancelled, "annulé", "annulés"),
    ]
    texts = [
        f"{count} {plural if count > 1 else singular}" for count, singular, plural in parts if count
    ]
    return " · ".join(texts) if texts else "File vide"


def describe_add_result(added_count: int, duplicate_count: int, rejected_count: int) -> str:
    """Rédige le retour affiché après un ajout de liens.

    Args:
        added_count: Liens ajoutés à la file.
        duplicate_count: Liens ignorés car déjà en attente ou en cours.
        rejected_count: Fragments ignorés car ce ne sont pas des liens YouTube exploitables.

    Returns:
        Phrase courte ; « Aucun lien YouTube reconnu » si rien n'a été trouvé.

    Example:
        >>> describe_add_result(2, 1, 0)
        '2 liens ajoutés · 1 déjà dans la setlist'
    """
    if not (added_count or duplicate_count or rejected_count):
        return "Aucun lien YouTube reconnu."
    parts = []
    if added_count:
        parts.append(
            f"{added_count} lien{'s' if added_count > 1 else ''} "
            f"ajouté{'s' if added_count > 1 else ''}"
        )
    if duplicate_count:
        parts.append(f"{duplicate_count} déjà dans la setlist")
    if rejected_count:
        parts.append(
            f"{rejected_count} ignoré{'s' if rejected_count > 1 else ''} "
            "(pas un lien YouTube exploitable)"
        )
    return " · ".join(parts)


def describe_item_status(item: QueueItem) -> str:
    """Rédige l'état d'un élément pour sa ligne dans la file.

    Args:
        item: Élément de la file.

    Returns:
        Phrase courte décrivant l'état, avec l'avancement pour un élément en cours.
    """
    match item.status:
        case "pending":
            return "En attente"
        case "active":
            if item.progress is None:
                return "Analyse du lien…"
            return describe_progress(item.progress).replace(f" : {item.progress.title}", "", 1)
        case "done":
            if len(item.produced_files) == 1:
                return f"Prêt · {item.produced_files[0].name}"
            return f"Prêt · {len(item.produced_files)} MP3"
        case "failed":
            return item.error_message or "Échec"
        case "cancelled":
            return "Annulé"
