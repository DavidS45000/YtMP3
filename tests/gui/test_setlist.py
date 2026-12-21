"""Tests de la setlist : modèle, tracé du marqueur, dessin et actions des lignes."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from PySide6.QtCore import QModelIndex, QPoint, Qt
from PySide6.QtGui import QPainter, QPixmap
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QStyle, QStyleOptionViewItem

from youtubemp3.core.options import ConversionRequest
from youtubemp3.core.progress import ProgressUpdate
from youtubemp3.core.queue import ConversionQueue
from youtubemp3.core.urls import YoutubeLink
from youtubemp3.gui.setlist import (
    ITEM_ROLE,
    STRIKE_DURATION_MS,
    SetlistDelegate,
    SetlistModel,
    SetlistView,
    build_strike_path,
    partial_path,
)


def make_request(video_id: str) -> ConversionRequest:
    """Construit une demande de conversion minimale.

    Args:
        video_id: Identifiant de vidéo sur 11 caractères.

    Returns:
        Demande vers un dossier fictif, à 192 kbit/s.
    """
    return ConversionRequest(YoutubeLink(video_id, None), Path("musique"), 192, False)


@pytest.fixture
def conversion_queue() -> ConversionQueue:
    """Fournit une file d'un élément par état : prêt, en cours, en échec, annulé, en attente.

    Returns:
        File dont les identifiants 1 à 5 suivent cet ordre d'états.
    """
    queue = ConversionQueue()
    for video_id in ("aaaaaaaaaaa", "bbbbbbbbbbb", "ccccccccccc", "ddddddddddd", "eeeeeeeeeee"):
        queue.add(make_request(video_id))
    queue.start(1)
    queue.complete(1, [Path("musique/a.mp3")])
    queue.start(3)
    queue.fail(3, "Vidéo indisponible")
    queue.cancel(4)
    queue.start(2)
    queue.update_progress(2, ProgressUpdate("downloading", "Titre", 0.5, None, None, 2_000_000))
    return queue


@pytest.fixture
def view(application: QApplication, conversion_queue: ConversionQueue) -> Iterator[SetlistView]:
    """Fournit une vue affichée hors écran, branchée sur la file d'exemple.

    Args:
        application: Application Qt, requise avant tout widget.
        conversion_queue: File d'exemple.

    Yields:
        Vue de 800 sur 400 pixels, affichée.
    """
    setlist_view = SetlistView()
    setlist_view.setModel(SetlistModel(conversion_queue))
    setlist_view.resize(800, 400)
    setlist_view.show()
    QApplication.processEvents()
    yield setlist_view
    setlist_view.close()


def record_actions(view: SetlistView) -> list[tuple[int, str]]:
    """Enregistre les actions demandées par la vue.

    Args:
        view: Vue observée.

    Returns:
        Liste remplie au fil des émissions de `actionRequested`.
    """
    actions: list[tuple[int, str]] = []
    view.actionRequested.connect(lambda item_id, action: actions.append((item_id, action)))
    return actions


def test_model_exposes_items_in_queue_order(conversion_queue: ConversionQueue) -> None:
    """Vérifie le nombre de lignes, l'élément exposé et le texte accessible."""
    model = SetlistModel(conversion_queue)

    assert model.rowCount() == 5
    assert model.data(model.index(0), ITEM_ROLE).item_id == 1
    assert model.data(model.index(2)) == "youtu.be/ccccccccccc — Vidéo indisponible"
    assert model.item_at(4).status == "pending"


def test_model_returns_nothing_outside_rows(conversion_queue: ConversionQueue) -> None:
    """Vérifie qu'un index invalide ou un rôle inconnu ne donne rien."""
    model = SetlistModel(conversion_queue)

    assert model.data(QModelIndex(), ITEM_ROLE) is None
    assert model.data(model.index(0), Qt.ItemDataRole.DecorationRole) is None
    assert model.rowCount(model.index(0)) == 0


def test_refresh_item_signals_only_its_row(conversion_queue: ConversionQueue) -> None:
    """Vérifie qu'un rafraîchissement ne redessine que la ligne concernée."""
    model = SetlistModel(conversion_queue)
    changed_rows: list[int] = []
    model.dataChanged.connect(lambda top_left, _bottom_right: changed_rows.append(top_left.row()))

    model.refresh_item(3)
    model.refresh_item(99)

    assert changed_rows == [2]


def test_strike_path_is_stable_per_item() -> None:
    """Vérifie que le trait d'une piste est identique d'un dessin à l'autre, et propre à elle."""
    first = build_strike_path(7, 10.0, 210.0, 20.0)
    again = build_strike_path(7, 10.0, 210.0, 20.0)
    other = build_strike_path(8, 10.0, 210.0, 20.0)

    assert first == again
    assert first != other
    assert first.pointAtPercent(0.0).x() == 10.0
    assert first.pointAtPercent(1.0).x() == pytest.approx(210.0)


@pytest.mark.parametrize(("fraction", "expected_end"), [(0.5, 0.5), (2.0, 1.0)])
def test_partial_path_stops_at_fraction(fraction: float, expected_end: float) -> None:
    """Vérifie que le trait partiel s'arrête à la part demandée, bornée à 1.

    Args:
        fraction: Part demandée.
        expected_end: Part effectivement tracée.
    """
    path = build_strike_path(1, 0.0, 100.0, 10.0)

    partial = partial_path(path, fraction)

    end_point = partial.pointAtPercent(1.0)
    assert end_point.x() == pytest.approx(path.pointAtPercent(expected_end).x(), abs=0.01)


def test_delegate_paints_every_state(view: SetlistView) -> None:
    """Vérifie que chaque état se dessine sans erreur, survolé ou non."""
    delegate = view.itemDelegate()
    assert isinstance(delegate, SetlistDelegate)
    pixmap = QPixmap(800, 52)
    painter = QPainter(pixmap)
    try:
        for row in range(view.model().rowCount()):
            for hovered in (False, True):
                option = QStyleOptionViewItem()
                option.rect = pixmap.rect()
                if hovered:
                    option.state |= QStyle.StateFlag.State_MouseOver
                delegate.paint(painter, option, view.model().index(row))
    finally:
        painter.end()


def test_empty_setlist_renders(application: QApplication) -> None:
    """Vérifie que la setlist vide se dessine avec son invitation."""
    empty_view = SetlistView()
    empty_view.setModel(SetlistModel(ConversionQueue()))
    empty_view.resize(600, 300)

    assert not empty_view.grab().isNull()


def test_strike_animates_then_completes(view: SetlistView) -> None:
    """Vérifie que le trait d'une piste devenue prête part de zéro et finit complet."""
    assert view.strike_progress(1) == 1.0

    view.animate_strike(1)
    started_at = view.strike_progress(1)
    QTest.qWait(STRIKE_DURATION_MS + 200)

    assert started_at == 0.0
    assert view.strike_progress(1) == 1.0


def test_busy_view_animates_indeterminate_bars(view: SetlistView) -> None:
    """Vérifie que la barre indéterminée avance tant qu'un élément est en cours."""
    view.set_busy(True)
    QTest.qWait(150)
    phase_while_busy = view.indeterminate_phase
    view.set_busy(False)

    assert phase_while_busy > 0.0


@pytest.mark.parametrize(
    ("row", "key", "expected_action"),
    [
        (4, Qt.Key.Key_Delete, (5, "remove")),
        (1, Qt.Key.Key_Delete, (2, "cancel")),
        (0, Qt.Key.Key_Return, (1, "reveal")),
        (2, Qt.Key.Key_Return, (3, "retry")),
    ],
)
def test_keyboard_triggers_row_action(
    view: SetlistView, row: int, key: Qt.Key, expected_action: tuple[int, str]
) -> None:
    """Vérifie les raccourcis : Suppr retire ou annule, Entrée affiche ou relance.

    Args:
        view: Vue d'exemple.
        row: Ligne sélectionnée.
        key: Touche pressée.
        expected_action: Identifiant et action attendus.
    """
    actions = record_actions(view)
    view.setCurrentIndex(view.model().index(row))

    QTest.keyClick(view, key)

    assert actions == [expected_action]


def test_enter_on_pending_row_does_nothing(view: SetlistView) -> None:
    """Vérifie qu'Entrée sur une piste en attente ne déclenche aucune action."""
    actions = record_actions(view)
    view.setCurrentIndex(view.model().index(4))

    QTest.keyClick(view, Qt.Key.Key_Return)

    assert actions == []


def test_click_on_row_button_triggers_its_action(view: SetlistView) -> None:
    """Vérifie qu'un clic sur le bouton d'une ligne en échec demande sa relance."""
    actions = record_actions(view)
    delegate = view.itemDelegate()
    assert isinstance(delegate, SetlistDelegate)
    button_center = delegate.action_rect(view.visualRect(view.model().index(2))).center()

    QTest.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, pos=button_center)
    QTest.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, pos=QPoint(100, 10))

    assert actions == [(3, "retry")]
