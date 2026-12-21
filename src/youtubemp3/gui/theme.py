"""Univers visuel « setlist de scène » : palette, polices, icônes et feuille de style Qt."""

import logging
from importlib import resources
from pathlib import Path

from PySide6.QtCore import QByteArray, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QIcon, QPainter, QPen, QPixmap
from PySide6.QtSvg import QSvgRenderer

logger = logging.getLogger(__name__)

# Scène : la coque sombre autour de la feuille.
STAGE = "#17161A"
STAGE_RAISED = "#232228"
STAGE_LINE = "#34333B"
STAGE_TEXT = "#EDEBE6"
STAGE_MUTED = "#A6A4AD"
STAGE_FOOTER = "#111014"
# Feuille : la setlist elle-même.
SHEET = "#F7F7F4"
SHEET_RULE = "#DEDCD6"
SHEET_HOVER = "#EFEEE9"
INK = "#121212"
INK_MUTED = "#5E5C66"
GAFFER = "#46464C"
# Spike tape : chaque couleur porte un seul état.
TAPE_YELLOW = "#F2E64A"
TAPE_GREEN = "#3DD68C"
TAPE_PINK = "#FF4F8B"

UI_FAMILY = "Barlow"
DISPLAY_FAMILY = "Barlow Condensed"

ASSETS = resources.files("youtubemp3.gui") / "assets"

ICON_PATHS: dict[str, str] = {
    "plus": "M10 4v12M4 10h12",
    "folder": "M3 6.5A1.5 1.5 0 0 1 4.5 5H8l1.5 2h6A1.5 1.5 0 0 1 17 8.5v6a1.5 1.5 0 0 1-1.5 "
    "1.5h-11A1.5 1.5 0 0 1 3 14.5Z",
    "close": "M5.5 5.5l9 9M14.5 5.5l-9 9",
    "retry": "M4.5 10a5.5 5.5 0 1 0 1.7-4M4.5 4v3h3",
    "stop": "M6 6h8v8H6Z",
    "reveal": "M8 5H5v10h10v-3M11 4h5v5M16 4l-7 7",
    "chevron-up": "M5.5 12.5 10 8l4.5 4.5",
    "chevron-down": "M5.5 8 10 12.5 14.5 8",
    "broom": "M12.5 3.5l-4 6M5 11.5h7l1.5 5h-10Z",
    "update": "M10 3.5v9M6 9l4 4 4-4M4.5 16.5h11",
}


def load_fonts() -> None:
    """Enregistre les polices Barlow embarquées auprès de Qt.

    Une police manquante est journalisée sans interrompre le démarrage : Qt retombe alors sur
    la police système.
    """
    for font_file in (ASSETS / "fonts").iterdir():
        if not font_file.name.endswith(".ttf"):
            continue
        font_id = QFontDatabase.addApplicationFont(str(font_file))
        if font_id < 0:
            logger.warning("Police non chargée : %s", font_file.name)


def ui_font(point_size: float, weight: QFont.Weight = QFont.Weight.Normal) -> QFont:
    """Construit une police d'interface Barlow.

    Args:
        point_size: Taille en points.
        weight: Graisse.

    Returns:
        La police.
    """
    font = QFont(UI_FAMILY)
    font.setPointSizeF(point_size)
    font.setWeight(weight)
    return font


def display_font(point_size: float, weight: QFont.Weight = QFont.Weight.Bold) -> QFont:
    """Construit une police de titre Barlow Condensed, en capitales.

    Args:
        point_size: Taille en points.
        weight: Graisse.

    Returns:
        La police, en capitales avec un léger interlettrage.
    """
    font = QFont(DISPLAY_FAMILY)
    font.setPointSizeF(point_size)
    font.setWeight(weight)
    font.setCapitalization(QFont.Capitalization.AllUppercase)
    font.setLetterSpacing(QFont.SpacingType.PercentageSpacing, 102)
    return font


def build_svg_icon(path_data: str, color: str, size: int = 20, stroke_width: float = 1.75) -> str:
    """Rédige une icône SVG à trait, dans le style commun de l'application.

    Args:
        path_data: Tracé SVG dans un repère de 20 sur 20.
        color: Couleur du trait.
        size: Côté de l'icône en pixels.
        stroke_width: Épaisseur du trait dans le repère de 20.

    Returns:
        Le document SVG.
    """
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" '
        f'viewBox="0 0 20 20" fill="none" stroke="{color}" stroke-width="{stroke_width}" '
        f'stroke-linecap="round" stroke-linejoin="round"><path d="{path_data}"/></svg>'
    )


def icon(name: str, color: str = STAGE_TEXT, size: int = 20) -> QIcon:
    """Fabrique une icône de l'application dans la couleur voulue.

    Args:
        name: Nom de l'icône, clé de `ICON_PATHS`.
        color: Couleur du trait.
        size: Côté de rendu en pixels (doublé pour les écrans haute densité).

    Returns:
        L'icône prête à poser sur un bouton.

    Raises:
        KeyError: Si l'icône n'existe pas.
    """
    renderer = QSvgRenderer(QByteArray(build_svg_icon(ICON_PATHS[name], color).encode()))
    pixmap = QPixmap(QSize(size * 2, size * 2))
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    renderer.render(painter, QRectF(0, 0, size * 2, size * 2))
    painter.end()
    pixmap.setDevicePixelRatio(2)
    return QIcon(pixmap)


def application_icon() -> QIcon:
    """Charge l'icône de l'application (fenêtre, barre des tâches, zone de notification).

    Returns:
        L'icône vectorielle de l'application.
    """
    return QIcon(str(ASSETS / "icon.svg"))


def qcolor(hex_color: str, alpha: int = 255) -> QColor:
    """Convertit une couleur de la palette en `QColor`.

    Args:
        hex_color: Couleur `#RRGGBB`.
        alpha: Opacité entre 0 et 255.

    Returns:
        La couleur Qt.
    """
    color = QColor(hex_color)
    color.setAlpha(alpha)
    return color


def marker_pen(hex_color: str, width: float) -> QPen:
    """Construit un stylo à bouts ronds, celui du marqueur et des croix.

    Args:
        hex_color: Couleur `#RRGGBB`.
        width: Épaisseur en pixels.

    Returns:
        Le stylo.
    """
    pen = QPen(qcolor(hex_color), width)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    return pen


def _asset_url(name: str) -> str:
    """Donne le chemin d'un fichier de ressources sous la forme attendue par une QSS.

    Args:
        name: Nom du fichier dans le dossier des ressources.

    Returns:
        Chemin absolu à barres obliques.
    """
    return Path(str(ASSETS / name)).as_posix()


def build_stylesheet() -> str:
    """Rédige la feuille de style Qt de toute l'application.

    Returns:
        La QSS, à appliquer sur l'application avec le style Fusion.
    """
    return f"""
    QWidget {{ font-family: "{UI_FAMILY}"; font-size: 10.5pt; color: {STAGE_TEXT}; }}
    QMainWindow, #stage {{ background: {STAGE}; }}
    QToolTip {{ background: {INK}; color: {SHEET}; border: none; padding: 5px 8px; }}

    QLineEdit#linkInput {{
        background: {STAGE_RAISED}; border: 1px solid {STAGE_LINE}; border-radius: 6px;
        padding: 0 14px; min-height: 42px; font-size: 11.5pt;
        selection-background-color: {TAPE_YELLOW}; selection-color: {INK};
    }}
    QLineEdit#linkInput:focus {{ border: 1px solid {TAPE_YELLOW}; }}

    QPushButton {{
        background: transparent; border: 1px solid {STAGE_LINE}; border-radius: 6px;
        padding: 6px 12px; color: {STAGE_TEXT};
    }}
    QPushButton:hover {{ background: {STAGE_RAISED}; border-color: #4A4952; }}
    QPushButton:pressed {{ background: {STAGE_LINE}; }}
    QPushButton:focus {{ border-color: {TAPE_YELLOW}; }}
    QPushButton:disabled {{ color: #6C6A73; border-color: #2A2930; }}

    QPushButton#primaryButton {{
        background: {TAPE_YELLOW}; color: {INK}; border: none; border-radius: 6px;
        min-height: 42px; padding: 0 22px;
        font-family: "{DISPLAY_FAMILY}"; font-size: 13pt; font-weight: 700;
    }}
    QPushButton#primaryButton:hover {{ background: #F7EE78; }}
    QPushButton#primaryButton:pressed {{ background: #DCCF2E; }}
    QPushButton#primaryButton:focus {{ border: 2px solid {SHEET}; }}

    QPushButton#sheetButton {{
        color: {INK}; border: 1px solid #CFCDC6; background: transparent; padding: 4px 10px;
    }}
    QPushButton#sheetButton:hover {{ background: {SHEET_HOVER}; border-color: #B9B7AF; }}
    QPushButton#sheetButton:focus {{ border-color: {INK}; }}
    QPushButton#sheetButton:disabled {{ color: #A9A7A0; border-color: #E2E0DA; }}

    QPushButton#footerButton {{ border-color: #2E2D34; padding: 4px 10px; color: {STAGE_TEXT}; }}

    QLabel#brand {{
        font-family: "{DISPLAY_FAMILY}"; font-size: 12pt; font-weight: 700; color: {STAGE_MUTED};
    }}
    QLabel#feedback {{ color: {STAGE_MUTED}; font-size: 9.5pt; }}
    QLabel#feedback[tone="problem"] {{ color: {TAPE_PINK}; }}
    QLabel#settingLabel {{ color: {STAGE_MUTED}; }}
    QLabel#sheetTitle {{
        color: {INK}; font-family: "{DISPLAY_FAMILY}"; font-size: 18pt; font-weight: 700;
    }}
    QLabel#sheetSummary {{ color: {INK_MUTED}; }}
    QLabel#footerText {{ color: {STAGE_MUTED}; }}

    QComboBox {{
        background: {STAGE_RAISED}; border: 1px solid {STAGE_LINE}; border-radius: 6px;
        padding: 4px 30px 4px 10px; min-height: 22px;
    }}
    QComboBox:focus {{ border-color: {TAPE_YELLOW}; }}
    QComboBox::drop-down {{ border: none; width: 26px; }}
    QComboBox::down-arrow {{ image: url("{_asset_url("chevron-down.svg")}"); width: 14px; }}
    QComboBox QAbstractItemView {{
        background: {STAGE_RAISED}; border: 1px solid {STAGE_LINE}; outline: none;
        selection-background-color: {TAPE_YELLOW}; selection-color: {INK}; padding: 4px;
    }}

    QPlainTextEdit#logView {{
        background: {STAGE_FOOTER}; border: none; color: {STAGE_TEXT};
        font-family: "Cascadia Mono", Consolas; font-size: 9pt; padding: 4px 18px;
        selection-background-color: {TAPE_YELLOW}; selection-color: {INK};
    }}
    #logPanel {{ background: {STAGE_FOOTER}; border-top: 1px solid #2A2930; }}

    QListView#setlist {{
        background: {SHEET}; border: none; outline: none;
        selection-background-color: transparent;
    }}

    QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
    QScrollBar::handle:vertical {{ background: #C9C7C0; border-radius: 3px; min-height: 32px; }}
    QPlainTextEdit QScrollBar::handle:vertical {{ background: #3A3940; }}
    QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
    QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}

    QMenu {{ background: {SHEET}; color: {INK}; border: 1px solid #CFCDC6; padding: 4px; }}
    QMenu::item {{ padding: 6px 18px 6px 12px; border-radius: 4px; }}
    QMenu::item:selected {{ background: {TAPE_YELLOW}; color: {INK}; }}
    QMenu::separator {{ height: 1px; background: {SHEET_RULE}; margin: 4px 6px; }}

    QMessageBox {{ background: {STAGE}; }}
    """
