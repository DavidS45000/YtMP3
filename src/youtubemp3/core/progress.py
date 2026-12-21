"""Interprétation des notifications de progression émises par yt-dlp."""

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

type ProgressPhase = Literal["downloading", "converting"]


@dataclass(frozen=True, slots=True)
class ProgressUpdate:
    """État d'avancement d'une piste, prêt à afficher.

    Attributes:
        phase: `downloading` pendant le téléchargement, `converting` une fois l'audio reçu et
            la conversion MP3 lancée.
        title: Titre de la vidéo en cours, ou nom de fichier à défaut.
        fraction: Avancement du téléchargement entre 0 et 1, `None` si la taille est inconnue.
        track_index: Rang de la piste dans la playlist (à partir de 1), `None` hors playlist.
        track_count: Nombre de pistes de la playlist, `None` hors playlist.
        speed_bytes_per_second: Débit de téléchargement, `None` s'il est inconnu.
    """

    phase: ProgressPhase
    title: str
    fraction: float | None
    track_index: int | None
    track_count: int | None
    speed_bytes_per_second: float | None = None


def parse_download_progress(payload: dict[str, Any]) -> ProgressUpdate | None:
    """Convertit une notification `progress_hooks` de yt-dlp en état d'avancement.

    Args:
        payload: Dictionnaire transmis par yt-dlp. Clés exploitées : `status`,
            `downloaded_bytes`, `total_bytes`, `total_bytes_estimate`, `filename`, et dans
            `info_dict` : `title`, `playlist_index`, `n_entries`.

    Returns:
        L'état d'avancement, ou `None` pour un statut sans intérêt pour l'affichage
        (`error`, statut inconnu).

    Example:
        >>> parse_download_progress(
        ...     {"status": "downloading", "downloaded_bytes": 50, "total_bytes": 200,
        ...      "info_dict": {"title": "Titre"}}
        ... ).fraction
        0.25
    """
    status = payload.get("status")
    if status == "downloading":
        phase: ProgressPhase = "downloading"
    elif status == "finished":
        phase = "converting"
    else:
        return None

    info = payload.get("info_dict") or {}
    title = info.get("title") or payload.get("filename") or "Piste sans titre"
    fraction = 1.0 if phase == "converting" else _compute_fraction(payload)
    return ProgressUpdate(
        phase=phase,
        title=str(title),
        fraction=fraction,
        track_index=info.get("playlist_index"),
        track_count=info.get("n_entries"),
        speed_bytes_per_second=payload.get("speed") if phase == "downloading" else None,
    )


def overall_fraction(update: ProgressUpdate) -> float | None:
    """Calcule l'avancement global à afficher dans la barre de progression.

    Dans une playlist, l'avancement porte sur l'ensemble des pistes. Hors playlist, il porte
    sur le téléchargement de la piste ; la conversion, dont la durée est inconnue, n'a pas
    d'avancement chiffré.

    Args:
        update: Dernier état d'avancement reçu.

    Returns:
        Fraction entre 0 et 1, ou `None` si l'avancement est indéterminé.

    Example:
        >>> overall_fraction(ProgressUpdate("downloading", "t", 0.5, 2, 4))
        0.375
    """
    if update.track_index is not None and update.track_count:
        track_fraction = update.fraction or 0.0
        return min((update.track_index - 1 + track_fraction) / update.track_count, 1.0)
    if update.phase == "converting":
        return None
    return update.fraction


def describe_progress(update: ProgressUpdate) -> str:
    """Rédige la ligne d'état correspondant à un avancement.

    Args:
        update: Dernier état d'avancement reçu.

    Returns:
        Phrase courte pour la barre d'état, préfixée du rang de la piste dans une playlist.

    Example:
        >>> describe_progress(ProgressUpdate("downloading", "Titre", 0.42, None, None))
        'Téléchargement : Titre (42 %)'
    """
    prefix = ""
    if update.track_index is not None and update.track_count:
        prefix = f"[{update.track_index}/{update.track_count}] "
    if update.phase == "converting":
        return f"{prefix}Conversion en MP3 : {update.title}"
    details = []
    if update.fraction is not None:
        details.append(f"{update.fraction * 100:.0f} %")
    if update.speed_bytes_per_second:
        details.append(format_speed(update.speed_bytes_per_second))
    suffix = f" ({', '.join(details)})" if details else ""
    return f"{prefix}Téléchargement : {update.title}{suffix}"


def format_duration(total_seconds: float) -> str:
    """Écrit une durée de morceau au format minutes:secondes, ou heures au-delà.

    Args:
        total_seconds: Durée en secondes, positive.

    Returns:
        Durée lisible, par exemple `5:29` ou `1:02:03`.

    Example:
        >>> format_duration(329)
        '5:29'
    """
    hours, remainder = divmod(round(total_seconds), 3600)
    minutes, seconds = divmod(remainder, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{seconds:02d}"
    return f"{minutes}:{seconds:02d}"


def format_speed(bytes_per_second: float) -> str:
    """Écrit un débit de téléchargement à la française.

    Args:
        bytes_per_second: Débit en octets par seconde, positif.

    Returns:
        Débit en ko/s sous 1 Mo/s, en Mo/s au-delà, avec une virgule décimale.

    Example:
        >>> format_speed(3_250_000)
        '3,1 Mo/s'
    """
    mebibyte = 1024 * 1024
    if bytes_per_second < mebibyte:
        return f"{bytes_per_second / 1024:.0f} ko/s"
    return f"{bytes_per_second / mebibyte:.1f} Mo/s".replace(".", ",")


def describe_result(produced_files: list[Path]) -> str:
    """Résume le résultat d'une conversion terminée.

    Args:
        produced_files: MP3 produits par la conversion, au moins un.

    Returns:
        Nom du fichier s'il est seul, nombre de fichiers sinon.

    Example:
        >>> describe_result([Path("a.mp3"), Path("b.mp3")])
        'Terminé : 2 MP3 prêts.'
    """
    if len(produced_files) == 1:
        return f"Terminé : {produced_files[0].name}"
    return f"Terminé : {len(produced_files)} MP3 prêts."


def _compute_fraction(payload: dict[str, Any]) -> float | None:
    """Calcule la part téléchargée, bornée entre 0 et 1.

    Args:
        payload: Notification yt-dlp au statut `downloading`.

    Returns:
        La fraction téléchargée, ou `None` si ni la taille exacte ni son estimation ne sont
        connues.
    """
    total_bytes = payload.get("total_bytes") or payload.get("total_bytes_estimate")
    if not total_bytes:
        return None
    downloaded_bytes = payload.get("downloaded_bytes") or 0
    return min(max(downloaded_bytes / total_bytes, 0.0), 1.0)
