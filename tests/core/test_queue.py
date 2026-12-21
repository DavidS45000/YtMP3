"""Tests de la file d'attente des conversions."""

from pathlib import Path

import pytest

from youtubemp3.core.options import ConversionRequest
from youtubemp3.core.progress import ProgressUpdate
from youtubemp3.core.queue import (
    ConversionQueue,
    DuplicateItemError,
    QueueSummary,
    describe_add_result,
    describe_item_status,
    describe_summary,
)
from youtubemp3.core.urls import YoutubeLink


def make_request(
    video_id: str = "aaaaaaaaaaa", playlist_id: str | None = None
) -> ConversionRequest:
    """Construit une demande de conversion minimale.

    Args:
        video_id: Identifiant de vidéo sur 11 caractères.
        playlist_id: Identifiant de playlist, facultatif.

    Returns:
        Demande vers un dossier fictif, à 192 kbit/s, vidéo seule.
    """
    return ConversionRequest(
        link=YoutubeLink(video_id, playlist_id),
        output_directory=Path("C:/Musique"),
        bitrate_kbps=192,
        include_playlist=False,
    )


@pytest.fixture
def queue() -> ConversionQueue:
    """Fournit une file contenant trois vidéos en attente.

    Returns:
        File aux éléments 1, 2 et 3.
    """
    conversion_queue = ConversionQueue()
    for video_id in ("aaaaaaaaaaa", "bbbbbbbbbbb", "ccccccccccc"):
        conversion_queue.add(make_request(video_id))
    return conversion_queue


def test_add_assigns_increasing_ids_and_pending_status(queue: ConversionQueue) -> None:
    """Vérifie que les éléments ajoutés sont numérotés et en attente."""
    assert [(item.item_id, item.status) for item in queue.items] == [
        (1, "pending"),
        (2, "pending"),
        (3, "pending"),
    ]


def test_add_rejects_link_already_waiting(queue: ConversionQueue) -> None:
    """Vérifie qu'un lien déjà en attente n'est pas ajouté deux fois."""
    with pytest.raises(DuplicateItemError, match="Déjà dans la file"):
        queue.add(make_request("aaaaaaaaaaa"))


def test_add_accepts_link_already_finished(queue: ConversionQueue) -> None:
    """Vérifie qu'un lien déjà converti peut être remis dans la file."""
    queue.start(1)
    queue.complete(1, [Path("a.mp3")])

    item = queue.add(make_request("aaaaaaaaaaa"))

    assert item.item_id == 4


def test_lifecycle_runs_items_in_order(queue: ConversionQueue) -> None:
    """Vérifie le traitement dans l'ordre d'ajout et le décompte qui en résulte."""
    first = queue.next_pending()
    queue.start(first.item_id)
    queue.complete(first.item_id, [Path("a.mp3")])
    second = queue.next_pending()
    queue.start(second.item_id)
    queue.fail(second.item_id, "Vidéo indisponible")

    assert (first.item_id, second.item_id) == (1, 2)
    assert queue.summary() == QueueSummary(pending=1, active=0, done=1, failed=1, cancelled=0)


def test_start_refuses_second_active_item(queue: ConversionQueue) -> None:
    """Vérifie qu'une seule conversion tourne à la fois."""
    queue.start(1)

    with pytest.raises(ValueError, match="déjà en cours"):
        queue.start(2)


@pytest.mark.parametrize("operation", ["complete", "fail", "update_progress"])
def test_operations_on_active_item_refuse_pending_item(
    queue: ConversionQueue,
    operation: str,
) -> None:
    """Vérifie que terminer ou faire avancer un élément exige qu'il soit en cours."""
    arguments = {
        "complete": ([],),
        "fail": ("erreur",),
        "update_progress": (ProgressUpdate("downloading", "t", 0.5, None, None),),
    }[operation]

    with pytest.raises(ValueError, match="Opération impossible"):
        getattr(queue, operation)(1, *arguments)


def test_update_progress_records_real_title(queue: ConversionQueue) -> None:
    """Vérifie que le titre réel remplace l'identifiant dès le premier avancement."""
    queue.start(1)

    item = queue.update_progress(1, ProgressUpdate("downloading", "Teardrop", 0.2, None, None))

    assert item.display_title == "Teardrop"


def test_update_progress_keeps_playlist_title_for_tracks(queue: ConversionQueue) -> None:
    """Vérifie que le titre d'une piste de playlist n'écrase pas le titre de l'élément."""
    queue.start(1)

    item = queue.update_progress(1, ProgressUpdate("downloading", "Piste 3", 0.2, 3, 17))

    assert item.title is None


def test_cancel_then_retry_moves_item_to_end(queue: ConversionQueue) -> None:
    """Vérifie qu'un élément annulé puis relancé repart en fin de file."""
    queue.cancel(1)

    queue.retry(1)

    assert [item.item_id for item in queue.items] == [2, 3, 1]
    assert queue.get(1).status == "pending"


def test_retry_refuses_pending_item(queue: ConversionQueue) -> None:
    """Vérifie qu'on ne relance pas un élément qui n'a pas échoué."""
    with pytest.raises(ValueError, match="Opération impossible"):
        queue.retry(1)


def test_cancel_refuses_finished_item(queue: ConversionQueue) -> None:
    """Vérifie qu'un élément terminé ne peut plus être annulé."""
    queue.start(1)
    queue.complete(1, [])

    with pytest.raises(ValueError, match="Opération impossible"):
        queue.cancel(1)


def test_remove_refuses_active_item(queue: ConversionQueue) -> None:
    """Vérifie qu'un élément en cours doit être annulé avant d'être retiré."""
    queue.start(1)

    with pytest.raises(ValueError, match="Opération impossible"):
        queue.remove(1)


def test_remove_drops_pending_item(queue: ConversionQueue) -> None:
    """Vérifie le retrait d'un élément en attente."""
    queue.remove(2)

    assert [item.item_id for item in queue.items] == [1, 3]


def test_get_raises_for_unknown_id(queue: ConversionQueue) -> None:
    """Vérifie l'erreur sur un identifiant inconnu."""
    with pytest.raises(KeyError):
        queue.get(99)


def test_clear_finished_keeps_failures_for_retry(queue: ConversionQueue) -> None:
    """Vérifie que le nettoyage retire convertis et annulés, mais garde les échecs."""
    queue.start(1)
    queue.complete(1, [])
    queue.start(2)
    queue.fail(2, "erreur")
    queue.cancel(3)

    removed_count = queue.clear_finished()

    assert removed_count == 2
    assert [item.item_id for item in queue.items] == [2]


def test_next_pending_is_none_when_all_finished() -> None:
    """Vérifie qu'une file vide n'a plus rien à traiter."""
    assert ConversionQueue().next_pending() is None


@pytest.mark.parametrize(
    ("summary", "expected_text"),
    [
        (QueueSummary(0, 0, 0, 0, 0), "File vide"),
        (QueueSummary(2, 1, 3, 0, 0), "3 prêts · 1 en cours · 2 en attente"),
        (QueueSummary(1, 0, 1, 2, 1), "1 prêt · 1 en attente · 2 échecs · 1 annulé"),
    ],
)
def test_describe_summary_skips_empty_states(summary: QueueSummary, expected_text: str) -> None:
    """Vérifie le décompte affiché, accordé et sans état vide."""
    assert describe_summary(summary) == expected_text


def test_summary_total_counts_every_state() -> None:
    """Vérifie que le total additionne tous les états."""
    assert QueueSummary(1, 1, 1, 1, 1).total == 5


def test_display_title_falls_back_to_identifiers() -> None:
    """Vérifie le titre de repli d'une vidéo et d'une playlist encore inconnues."""
    conversion_queue = ConversionQueue()
    video_item = conversion_queue.add(make_request("aaaaaaaaaaa"))
    playlist_item = conversion_queue.add(
        ConversionRequest(YoutubeLink(None, "PL123"), Path("C:/Musique"), 192, False)
    )

    assert video_item.display_title == "youtu.be/aaaaaaaaaaa"
    assert playlist_item.display_title == "Playlist PL123"


def test_describe_item_status_covers_every_state(queue: ConversionQueue) -> None:
    """Vérifie la ligne d'état de chaque élément selon son état."""
    queue.start(1)
    analysing = describe_item_status(queue.get(1))
    queue.update_progress(1, ProgressUpdate("downloading", "Teardrop", 0.42, None, None))
    downloading = describe_item_status(queue.get(1))
    queue.complete(1, [Path("C:/Musique/Teardrop.mp3")])
    queue.start(2)
    queue.complete(2, [Path("a.mp3"), Path("b.mp3")])
    queue.cancel(3)
    queue.add(make_request("ddddddddddd"))
    queue.start(4)
    queue.fail(4, "Vidéo indisponible")

    statuses = [describe_item_status(item) for item in queue.items]

    assert analysing == "Analyse du lien…"
    assert downloading == "Téléchargement (42 %)"
    assert statuses == ["Prêt · Teardrop.mp3", "Prêt · 2 MP3", "Annulé", "Vidéo indisponible"]


def test_describe_item_status_pending(queue: ConversionQueue) -> None:
    """Vérifie l'état affiché d'un élément en attente."""
    assert describe_item_status(queue.get(1)) == "En attente"


@pytest.mark.parametrize(
    ("counts", "expected_text"),
    [
        ((1, 0, 0), "1 lien ajouté"),
        ((3, 1, 0), "3 liens ajoutés · 1 déjà dans la setlist"),
        ((0, 2, 0), "2 déjà dans la setlist"),
        ((2, 0, 1), "2 liens ajoutés · 1 ignoré (pas un lien YouTube exploitable)"),
        ((0, 0, 2), "2 ignorés (pas un lien YouTube exploitable)"),
        ((0, 0, 0), "Aucun lien YouTube reconnu."),
    ],
)
def test_describe_add_result(counts: tuple[int, int, int], expected_text: str) -> None:
    """Vérifie le retour d'ajout : accords, combinaisons et cas où rien n'est trouvé.

    Args:
        counts: Liens ajoutés, doublons et fragments rejetés.
        expected_text: Phrase attendue.
    """
    assert describe_add_result(*counts) == expected_text
