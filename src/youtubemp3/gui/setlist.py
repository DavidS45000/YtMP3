"""La setlist : la file d'attente dessinée comme une feuille de scène."""

import random
from typing import Literal

from PySide6.QtCore import (
    QAbstractListModel,
    QEasingCurve,
    QEvent,
    QModelIndex,
    QPersistentModelIndex,
    QPointF,
    QRect,
    QRectF,
    QSize,
    Qt,
    QTimer,
    QVariantAnimation,
    Signal,
)
from PySide6.QtGui import (
    QFont,
    QFontMetrics,
    QKeyEvent,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPaintEvent,
    QPen,
)
from PySide6.QtWidgets import (
    QAbstractItemView,
    QListView,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QToolTip,
    QWidget,
)

from youtubemp3.core.queue import ConversionQueue, QueueItem, describe_item_status
from youtubemp3.gui import theme

type RowAction = Literal["remove", "cancel", "reveal", "retry"]

ITEM_ROLE = Qt.ItemDataRole.UserRole + 1
ROW_HEIGHT = 52
BADGE_SIZE = QSize(34, 28)
STATUS_WIDTH = 240
ACTION_SIZE = 28
STRIKE_DURATION_MS = 420
INDETERMINATE_FRAME_MS = 33

ACTION_BY_STATUS: dict[str, tuple[RowAction, str, str]] = {
    "pending": ("remove", "close", "Retirer de la setlist"),
    "active": ("cancel", "stop", "Annuler la conversion"),
    "done": ("reveal", "reveal", "Afficher le fichier dans l'Explorateur"),
    "failed": ("retry", "retry", "Relancer"),
    "cancelled": ("retry", "retry", "Relancer"),
}


class SetlistModel(QAbstractListModel):
    """Expose une `ConversionQueue` à la vue Qt, une ligne par élément."""

    def __init__(self, conversion_queue: ConversionQueue) -> None:
        """Associe le modèle à la file qu'il expose.

        Args:
            conversion_queue: File d'attente, source de vérité des éléments.
        """
        super().__init__()
        self._queue = conversion_queue

    def rowCount(self, parent: QModelIndex | QPersistentModelIndex = QModelIndex()) -> int:  # noqa: B008, N802 — signature imposée par Qt
        """Compte les lignes de la setlist.

        Args:
            parent: Index parent, toujours invalide pour une liste.

        Returns:
            Nombre d'éléments de la file.
        """
        return 0 if parent.isValid() else len(self._queue.items)

    def data(
        self,
        index: QModelIndex | QPersistentModelIndex,
        role: int = Qt.ItemDataRole.DisplayRole,
    ) -> object:
        """Donne la valeur d'une ligne pour un rôle Qt.

        Args:
            index: Ligne demandée.
            role: Rôle Qt ; `ITEM_ROLE` renvoie le `QueueItem` complet.

        Returns:
            Le titre pour l'affichage, l'élément pour `ITEM_ROLE`, `None` sinon.
        """
        if not index.isValid() or index.row() >= len(self._queue.items):
            return None
        item = self._queue.items[index.row()]
        if role == ITEM_ROLE:
            return item
        if role in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.AccessibleTextRole):
            return f"{item.display_title} — {describe_item_status(item)}"
        return None

    def item_at(self, row: int) -> QueueItem:
        """Donne l'élément d'une ligne.

        Args:
            row: Numéro de ligne, à partir de 0.

        Returns:
            L'élément de file.

        Raises:
            IndexError: Si la ligne n'existe pas.
        """
        return self._queue.items[row]

    def refresh_item(self, item_id: int) -> None:
        """Signale à la vue qu'un élément a changé d'état ou d'avancement.

        Args:
            item_id: Identifiant de l'élément modifié.
        """
        for row, item in enumerate(self._queue.items):
            if item.item_id == item_id:
                model_index = self.index(row)
                self.dataChanged.emit(model_index, model_index)
                return

    def reload(self) -> None:
        """Recharge toute la liste après un ajout, un retrait ou un réordonnancement."""
        self.beginResetModel()
        self.endResetModel()


def build_strike_path(item_id: int, start_x: float, end_x: float, center_y: float) -> QPainterPath:
    """Trace le trait de marqueur qui raye une piste, irrégulier mais stable.

    La forme dépend de l'identifiant de l'élément : la même piste garde le même trait d'un
    rafraîchissement à l'autre.

    Args:
        item_id: Identifiant de l'élément, graine de l'irrégularité.
        start_x: Abscisse de départ du trait.
        end_x: Abscisse d'arrivée du trait.
        center_y: Ordonnée moyenne du trait.

    Returns:
        Le tracé, de gauche à droite.
    """
    wobble = random.Random(item_id)
    width = end_x - start_x
    path = QPainterPath(QPointF(start_x, center_y + wobble.uniform(-1.5, 2.0)))
    path.cubicTo(
        QPointF(start_x + width * 0.3, center_y + wobble.uniform(-3.0, 2.0)),
        QPointF(start_x + width * 0.65, center_y + wobble.uniform(-1.0, 3.0)),
        QPointF(end_x, center_y + wobble.uniform(-2.5, 1.0)),
    )
    return path


def partial_path(path: QPainterPath, fraction: float, steps: int = 48) -> QPainterPath:
    """Réduit un tracé à sa première portion, pour le dessiner progressivement.

    Args:
        path: Tracé complet.
        fraction: Part à conserver, entre 0 et 1.
        steps: Nombre de segments de l'approximation.

    Returns:
        Le début du tracé, en ligne brisée.
    """
    clamped_fraction = min(max(fraction, 0.0), 1.0)
    partial = QPainterPath(path.pointAtPercent(0.0))
    segment_count = max(1, round(steps * clamped_fraction))
    for step in range(1, segment_count + 1):
        partial.lineTo(path.pointAtPercent(clamped_fraction * step / segment_count))
    return partial


class SetlistDelegate(QStyledItemDelegate):
    """Dessine une ligne de setlist : numéro scotché, titre, état, action au survol."""

    def __init__(self, view: "SetlistView") -> None:
        """Associe le délégué à sa vue, qui porte les animations.

        Args:
            view: Vue de la setlist.
        """
        super().__init__(view)
        self._view = view
        self._number_font = theme.display_font(14)
        self._title_font = theme.display_font(14, QFont.Weight.DemiBold)
        self._meta_font = theme.ui_font(9)
        self._status_font = theme.ui_font(9.5)
        self._status_strong_font = theme.ui_font(9.5, QFont.Weight.DemiBold)

    def sizeHint(  # noqa: N802 — surcharge d'une méthode Qt
        self,
        option: QStyleOptionViewItem,
        index: QModelIndex | QPersistentModelIndex,
    ) -> QSize:
        """Donne la hauteur fixe d'une ligne.

        Args:
            option: Options de style de Qt.
            index: Ligne concernée.

        Returns:
            Taille de la ligne.
        """
        return QSize(option.rect.width(), ROW_HEIGHT)

    def action_rect(self, row_rect: QRect) -> QRect:
        """Calcule la zone du bouton d'action d'une ligne.

        Args:
            row_rect: Rectangle de la ligne.

        Returns:
            Rectangle du bouton, à droite de la ligne.
        """
        return QRect(
            row_rect.right() - ACTION_SIZE - 12,
            row_rect.center().y() - ACTION_SIZE // 2,
            ACTION_SIZE,
            ACTION_SIZE,
        )

    def paint(
        self,
        painter: QPainter,
        option: QStyleOptionViewItem,
        index: QModelIndex | QPersistentModelIndex,
    ) -> None:
        """Dessine une ligne complète.

        Args:
            painter: Peintre Qt.
            option: Options de style (rectangle, survol, sélection).
            index: Ligne à dessiner.
        """
        item: QueueItem = index.data(ITEM_ROLE)
        rect = option.rect
        hovered = bool(option.state & QStyle.StateFlag.State_MouseOver)
        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        if selected or hovered:
            painter.fillRect(rect, theme.qcolor("#EAE8E1" if selected else theme.SHEET_HOVER))
        painter.setPen(QPen(theme.qcolor(theme.SHEET_RULE), 1))
        painter.drawLine(rect.left() + 8, rect.bottom(), rect.right() - 8, rect.bottom())

        self._paint_badge(painter, rect, index.row() + 1, item)
        title_end_x = self._paint_texts(painter, rect, item, hovered)
        self._paint_marks(painter, rect, item, title_end_x)
        if hovered or item.status == "failed":
            self._paint_action(painter, rect, item)
        painter.restore()

    def _paint_badge(self, painter: QPainter, rect: QRect, number: int, item: QueueItem) -> None:
        """Dessine le numéro de la piste, sur scotch jaune ou rose selon l'état.

        Args:
            painter: Peintre Qt.
            rect: Rectangle de la ligne.
            number: Rang de la piste dans la setlist.
            item: Élément de la ligne.
        """
        badge = QRectF(14, rect.center().y() - BADGE_SIZE.height() / 2, *BADGE_SIZE.toTuple())
        badge.moveLeft(rect.left() + 14)
        tape_color = {"active": theme.TAPE_YELLOW, "failed": theme.TAPE_PINK}.get(item.status)
        if tape_color:
            painter.save()
            painter.translate(badge.center())
            painter.rotate(-2.5 if item.status == "active" else 2.0)
            painter.fillRect(badge.translated(-badge.center()), theme.qcolor(tape_color))
            painter.restore()
        if item.status == "failed":
            # L'échec se lit aussi sans couleur : le numéro est barré d'une croix.
            painter.setPen(theme.marker_pen(theme.INK, 2.4))
            inset = badge.adjusted(11, 8, -11, -8)
            painter.drawLine(inset.topLeft(), inset.bottomRight())
            painter.drawLine(inset.topRight(), inset.bottomLeft())
            return
        muted = item.status in {"done", "cancelled"}
        painter.setPen(theme.qcolor(theme.INK_MUTED if muted else theme.INK))
        painter.setFont(self._number_font)
        painter.drawText(badge, Qt.AlignmentFlag.AlignCenter, str(number))

    def _paint_texts(self, painter: QPainter, rect: QRect, item: QueueItem, hovered: bool) -> float:
        """Dessine le titre, la ligne d'informations et l'état.

        Args:
            painter: Peintre Qt.
            rect: Rectangle de la ligne.
            item: Élément de la ligne.
            hovered: Si la ligne est survolée (place réservée au bouton d'action).

        Returns:
            Abscisse de fin du titre dessiné, pour y arrêter le trait de marqueur.
        """
        text_left = rect.left() + 62
        reserved_right = ACTION_SIZE + 20 if hovered or item.status == "failed" else 16
        status_rect = QRect(
            rect.right() - STATUS_WIDTH - reserved_right, rect.top(), STATUS_WIDTH, rect.height()
        )
        title_width = max(40, status_rect.left() - text_left - 16)
        muted = item.status in {"done", "cancelled"}

        painter.setFont(self._title_font)
        title_metrics = QFontMetrics(self._title_font)
        title = title_metrics.elidedText(
            item.display_title.upper(), Qt.TextElideMode.ElideRight, title_width
        )
        painter.setPen(theme.qcolor(theme.INK_MUTED if muted else theme.INK))
        title_baseline = rect.top() + 23
        painter.drawText(QPointF(text_left, title_baseline), title)
        title_end_x = text_left + title_metrics.horizontalAdvance(title)

        painter.setFont(self._meta_font)
        meta_metrics = QFontMetrics(self._meta_font)
        if item.status == "failed":
            # L'erreur dit quoi faire : elle prend la ligne d'informations, en entier.
            painter.setPen(theme.qcolor(theme.INK))
            meta_text = item.error_message or "Échec"
            meta_width = rect.right() - reserved_right - text_left - 8
        else:
            painter.setPen(theme.qcolor(theme.INK_MUTED))
            meta_text = self._describe_meta(item)
            meta_width = title_width
        meta_text = meta_metrics.elidedText(meta_text, Qt.TextElideMode.ElideRight, meta_width)
        painter.drawText(QPointF(text_left, rect.top() + 41), meta_text)

        status_text = "Échec" if item.status == "failed" else describe_item_status(item)
        strong = item.status in {"active", "done", "failed"}
        painter.setFont(self._status_strong_font if strong else self._status_font)
        painter.setPen(theme.qcolor(theme.INK if strong else theme.INK_MUTED))
        status_metrics = QFontMetrics(painter.font())
        status_text = status_metrics.elidedText(
            status_text, Qt.TextElideMode.ElideRight, STATUS_WIDTH
        )
        if item.status == "active":
            text_rect = status_rect.adjusted(0, 8, 0, -22)
            painter.drawText(
                text_rect, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, status_text
            )
            self._paint_progress(painter, status_rect, item)
        else:
            painter.drawText(
                status_rect,
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                status_text,
            )
        return title_end_x

    @staticmethod
    def _describe_meta(item: QueueItem) -> str:
        """Rédige la ligne d'informations sous le titre.

        Args:
            item: Élément de la ligne.

        Returns:
            Durée ou taille de playlist, piste en cours et débit, séparés par des points.
        """
        parts = [item.detail] if item.detail else []
        if item.progress and item.progress.track_index and item.progress.track_count:
            parts.append(
                f"piste {item.progress.track_index}/{item.progress.track_count} : "
                f"{item.progress.title}"
            )
        if not item.detail and item.request.targets_playlist:
            parts.insert(0, "Playlist")
        parts.append(f"{item.request.bitrate_kbps} kbit/s")
        return " · ".join(parts)

    def _paint_progress(self, painter: QPainter, status_rect: QRect, item: QueueItem) -> None:
        """Dessine la barre d'avancement sous l'état d'un élément en cours.

        Args:
            painter: Peintre Qt.
            status_rect: Zone d'état de la ligne.
            item: Élément en cours.
        """
        track = QRectF(status_rect.left() + 60, status_rect.bottom() - 16, STATUS_WIDTH - 60, 4)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(theme.qcolor("#E1DFD8"))
        painter.drawRoundedRect(track, 2, 2)
        painter.setBrush(theme.qcolor(theme.INK))
        progress = item.progress
        fraction = progress.fraction if progress and progress.phase == "downloading" else None
        if fraction is None:
            # Durée inconnue (analyse, conversion) : un segment parcourt la barre.
            phase = self._view.indeterminate_phase
            segment_width = track.width() * 0.28
            left = track.left() + (track.width() + segment_width) * phase - segment_width
            segment = QRectF(left, track.top(), segment_width, track.height()).intersected(track)
            painter.drawRoundedRect(segment, 2, 2)
        else:
            painter.drawRoundedRect(
                QRectF(track.left(), track.top(), track.width() * fraction, 4), 2, 2
            )

    def _paint_marks(
        self, painter: QPainter, rect: QRect, item: QueueItem, title_end_x: float
    ) -> None:
        """Raye une piste prête au marqueur, et en pointillés une piste annulée.

        Args:
            painter: Peintre Qt.
            rect: Rectangle de la ligne.
            item: Élément de la ligne.
            title_end_x: Abscisse de fin du titre.
        """
        if item.status not in {"done", "cancelled"}:
            return
        path = build_strike_path(item.item_id, rect.left() + 56, title_end_x + 10, rect.top() + 17)
        pen = theme.marker_pen(theme.INK, 2.8)
        if item.status == "cancelled":
            pen.setWidthF(1.8)
            pen.setStyle(Qt.PenStyle.DashLine)
            painter.setPen(pen)
            painter.drawPath(path)
            return
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(partial_path(path, self._view.strike_progress(item.item_id)))

    def _paint_action(self, painter: QPainter, rect: QRect, item: QueueItem) -> None:
        """Dessine le bouton d'action de la ligne.

        Args:
            painter: Peintre Qt.
            rect: Rectangle de la ligne.
            item: Élément de la ligne.
        """
        _, icon_name, _ = ACTION_BY_STATUS[item.status]
        button = self.action_rect(rect)
        painter.setPen(QPen(theme.qcolor("#CFCDC6"), 1))
        painter.setBrush(theme.qcolor(theme.SHEET))
        painter.drawRoundedRect(QRectF(button).adjusted(0.5, 0.5, -0.5, -0.5), 5, 5)
        theme.icon(icon_name, theme.INK, 16).paint(painter, button.adjusted(6, 6, -6, -6))

    def editorEvent(  # noqa: N802 — surcharge d'une méthode Qt
        self,
        event: QEvent,
        model: QAbstractListModel,
        option: QStyleOptionViewItem,
        index: QModelIndex | QPersistentModelIndex,
    ) -> bool:
        """Déclenche l'action d'une ligne quand on clique sur son bouton.

        Args:
            event: Événement souris.
            model: Modèle de la vue.
            option: Options de style de la ligne.
            index: Ligne concernée.

        Returns:
            `True` si le clic a déclenché l'action.
        """
        clicked_action = (
            event.type() == QEvent.Type.MouseButtonRelease
            and isinstance(event, QMouseEvent)
            and self.action_rect(option.rect).contains(event.position().toPoint())
        )
        if clicked_action:
            item: QueueItem = index.data(ITEM_ROLE)
            self._view.actionRequested.emit(item.item_id, ACTION_BY_STATUS[item.status][0])
            return True
        return super().editorEvent(event, model, option, index)

    def helpEvent(  # noqa: N802 — surcharge d'une méthode Qt
        self,
        event: QEvent,
        view: QAbstractItemView,
        option: QStyleOptionViewItem,
        index: QModelIndex | QPersistentModelIndex,
    ) -> bool:
        """Affiche l'infobulle du bouton d'action, ou l'état complet de la ligne.

        Args:
            event: Événement d'aide (survol prolongé).
            view: Vue concernée.
            option: Options de style de la ligne.
            index: Ligne survolée.

        Returns:
            `True` si une infobulle a été affichée.
        """
        item: QueueItem | None = index.data(ITEM_ROLE)
        if item is None or not hasattr(event, "pos"):
            return super().helpEvent(event, view, option, index)
        if self.action_rect(option.rect).contains(event.pos()):
            text = ACTION_BY_STATUS[item.status][2]
        else:
            text = f"{item.display_title}\n{describe_item_status(item)}"
        QToolTip.showText(event.globalPos(), text, view)
        return True


class SetlistView(QListView):
    """Vue de la setlist : lignes dessinées, animations de marqueur, état vide.

    Attributes:
        actionRequested: Émis avec l'identifiant d'un élément et l'action demandée
            (`remove`, `cancel`, `reveal`, `retry`).
    """

    actionRequested = Signal(int, str)  # noqa: N815 — convention de nommage des signaux Qt

    def __init__(self, parent: QWidget | None = None) -> None:
        """Construit la vue et son délégué de dessin.

        Args:
            parent: Widget parent.
        """
        super().__init__(parent)
        self.setObjectName("setlist")
        self.setItemDelegate(SetlistDelegate(self))
        self.setMouseTracking(True)
        self.setUniformItemSizes(True)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self._strike_progress: dict[int, float] = {}
        self._strike_animations: dict[int, QVariantAnimation] = {}
        self.indeterminate_phase = 0.0
        self._indeterminate_timer = QTimer(self)
        self._indeterminate_timer.setInterval(INDETERMINATE_FRAME_MS)
        self._indeterminate_timer.timeout.connect(self._advance_indeterminate_phase)

    def strike_progress(self, item_id: int) -> float:
        """Donne l'avancement du trait de marqueur d'une piste prête.

        Args:
            item_id: Identifiant de l'élément.

        Returns:
            Entre 0 et 1 ; 1 pour une piste dont le trait n'est pas animé.
        """
        return self._strike_progress.get(item_id, 1.0)

    def animate_strike(self, item_id: int) -> None:
        """Dessine progressivement le trait de marqueur sur une piste qui vient d'être prête.

        Args:
            item_id: Identifiant de l'élément devenu prêt.
        """
        animation = QVariantAnimation(self)
        animation.setStartValue(0.0)
        animation.setEndValue(1.0)
        animation.setDuration(STRIKE_DURATION_MS)
        animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        animation.valueChanged.connect(lambda value: self._set_strike(item_id, float(value)))
        animation.finished.connect(lambda: self._strike_animations.pop(item_id, None))
        self._strike_progress[item_id] = 0.0
        self._strike_animations[item_id] = animation
        animation.start()

    def set_busy(self, busy: bool) -> None:
        """Active l'animation des barres d'avancement indéterminées.

        Args:
            busy: `True` tant qu'un élément est en cours.
        """
        if busy and not self._indeterminate_timer.isActive():
            self._indeterminate_timer.start()
        elif not busy:
            self._indeterminate_timer.stop()

    def _set_strike(self, item_id: int, progress: float) -> None:
        """Enregistre l'avancement d'un trait et redessine la vue.

        Args:
            item_id: Identifiant de l'élément.
            progress: Avancement entre 0 et 1.
        """
        if progress >= 1.0:
            self._strike_progress.pop(item_id, None)
        else:
            self._strike_progress[item_id] = progress
        self.viewport().update()

    def _advance_indeterminate_phase(self) -> None:
        """Fait avancer le segment des barres indéterminées."""
        self.indeterminate_phase = (self.indeterminate_phase + 0.018) % 1.0
        self.viewport().update()

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802 — surcharge d'une méthode Qt
        """Déclenche l'action de la ligne sélectionnée au clavier.

        Suppr retire ou annule ; Entrée affiche le fichier ou relance.

        Args:
            event: Événement clavier.
        """
        index = self.currentIndex()
        item: QueueItem | None = index.data(ITEM_ROLE) if index.isValid() else None
        if item is not None and event.key() == Qt.Key.Key_Delete:
            self.actionRequested.emit(
                item.item_id, "cancel" if item.status == "active" else "remove"
            )
            return
        if item is not None and event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            action = ACTION_BY_STATUS[item.status][0]
            if action in {"reveal", "retry"}:
                self.actionRequested.emit(item.item_id, action)
                return
        super().keyPressEvent(event)

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802 — surcharge d'une méthode Qt
        """Dessine la setlist, ou l'invitation à la remplir quand elle est vide.

        Args:
            event: Événement de dessin.
        """
        super().paintEvent(event)
        if self.model() is None or self.model().rowCount() > 0:
            return
        painter = QPainter(self.viewport())
        area = self.viewport().rect().adjusted(40, 0, -40, -30)
        painter.setPen(theme.qcolor(theme.INK))
        painter.setFont(theme.display_font(17))
        painter.drawText(
            area.adjusted(0, 0, 0, -40), Qt.AlignmentFlag.AlignCenter, "La setlist est vide"
        )
        painter.setPen(theme.qcolor(theme.INK_MUTED))
        painter.setFont(theme.ui_font(10.5))
        painter.drawText(
            area.adjusted(0, 40, 0, 0),
            Qt.AlignmentFlag.AlignHCenter
            | Qt.AlignmentFlag.AlignVCenter
            | Qt.TextFlag.TextWordWrap,
            "Colle un lien YouTube au-dessus, dépose-le sur la fenêtre,\n"
            "ou active la surveillance du presse-papiers.",
        )
        painter.end()
