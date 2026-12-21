"""Analyse et normalisation des liens YouTube."""

import re
from dataclasses import dataclass
from urllib.parse import parse_qs, urlsplit

VIDEO_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{11}$")
PLAYLIST_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{2,}$")

YOUTUBE_HOSTS = frozenset(
    {
        "youtube.com",
        "www.youtube.com",
        "m.youtube.com",
        "music.youtube.com",
        "youtube-nocookie.com",
        "www.youtube-nocookie.com",
    }
)
SHORT_LINK_HOSTS = frozenset({"youtu.be", "www.youtu.be"})
PATH_PREFIXES_WITH_VIDEO_ID = ("shorts", "live", "embed", "v")


class InvalidYoutubeUrlError(ValueError):
    """Levée quand un texte n'est pas un lien YouTube exploitable."""


@dataclass(frozen=True, slots=True)
class YoutubeLink:
    """Lien YouTube réduit à ce qui identifie le contenu.

    Attributes:
        video_id: Identifiant de la vidéo (11 caractères), absent pour un lien de playlist pur.
        playlist_id: Identifiant de la playlist, absent si le lien n'en mentionne pas.
    """

    video_id: str | None
    playlist_id: str | None

    @property
    def has_playlist(self) -> bool:
        """Indique si le lien mentionne une playlist.

        Returns:
            `True` si un identifiant de playlist est présent.
        """
        return self.playlist_id is not None

    def build_download_url(self, include_playlist: bool) -> str:
        """Construit l'URL canonique à transmettre à yt-dlp.

        Args:
            include_playlist: Si `True` et que le lien mentionne une playlist, vise la playlist
                entière. Sinon vise la seule vidéo. Un lien de playlist sans vidéo vise
                toujours la playlist.

        Returns:
            URL `https://www.youtube.com/...` sans paramètre superflu (horodatage, traçage).

        Example:
            >>> YoutubeLink("dQw4w9WgXcQ", "PL123").build_download_url(include_playlist=False)
            'https://www.youtube.com/watch?v=dQw4w9WgXcQ'
        """
        if self.playlist_id is not None and (include_playlist or self.video_id is None):
            return f"https://www.youtube.com/playlist?list={self.playlist_id}"
        return f"https://www.youtube.com/watch?v={self.video_id}"


def parse_youtube_url(text: str) -> YoutubeLink:
    """Extrait la vidéo et la playlist désignées par un lien YouTube.

    Formes reconnues : `watch?v=`, `playlist?list=`, `youtu.be/<id>`, `/shorts/<id>`,
    `/live/<id>`, `/embed/<id>`, sur youtube.com, m.youtube.com et music.youtube.com.
    Le schéma `https://` est facultatif.

    Args:
        text: Texte saisi ou collé par l'utilisateur. Les espaces autour sont ignorés.

    Returns:
        Le lien réduit à ses identifiants de vidéo et de playlist.

    Raises:
        InvalidYoutubeUrlError: Si le texte est vide, n'est pas sur un domaine YouTube, ou ne
            désigne ni une vidéo ni une playlist valide.

    Example:
        >>> parse_youtube_url("https://youtu.be/dQw4w9WgXcQ?t=42")
        YoutubeLink(video_id='dQw4w9WgXcQ', playlist_id=None)
    """
    cleaned_text = text.strip()
    if not cleaned_text:
        raise InvalidYoutubeUrlError("Aucun lien saisi.")
    if "://" not in cleaned_text:
        cleaned_text = f"https://{cleaned_text}"

    parts = urlsplit(cleaned_text)
    host = (parts.hostname or "").lower()
    query = parse_qs(parts.query)
    path_segments = [segment for segment in parts.path.split("/") if segment]

    if host in SHORT_LINK_HOSTS:
        video_id = path_segments[0] if path_segments else None
    elif host in YOUTUBE_HOSTS:
        video_id = _extract_video_id_from_youtube_path(path_segments, query)
    else:
        raise InvalidYoutubeUrlError(f"« {parts.hostname or text.strip()} » n'est pas YouTube.")

    playlist_id = query.get("list", [None])[0]

    if video_id is not None and not VIDEO_ID_PATTERN.fullmatch(video_id):
        raise InvalidYoutubeUrlError(f"Identifiant de vidéo invalide : {video_id!r}.")
    if playlist_id is not None and not PLAYLIST_ID_PATTERN.fullmatch(playlist_id):
        raise InvalidYoutubeUrlError(f"Identifiant de playlist invalide : {playlist_id!r}.")
    if video_id is None and playlist_id is None:
        raise InvalidYoutubeUrlError("Le lien ne désigne ni une vidéo ni une playlist.")

    return YoutubeLink(video_id=video_id, playlist_id=playlist_id)


@dataclass(frozen=True, slots=True)
class LinkBatch:
    """Résultat de l'analyse d'un texte susceptible de contenir plusieurs liens.

    Attributes:
        links: Liens YouTube valides, sans doublon, dans l'ordre d'apparition.
        rejected: Fragments qui ressemblaient à un lien mais n'ont pas pu être exploités.
    """

    links: list[YoutubeLink]
    rejected: list[str]


def split_youtube_links(text: str) -> LinkBatch:
    """Extrait tous les liens YouTube d'un bloc de texte collé ou déposé.

    Les liens peuvent être séparés par des retours à la ligne, des espaces, des virgules ou
    des points-virgules. Les mots qui ne ressemblent pas à un lien (pas de point ni de
    barre oblique) sont ignorés en silence ; les autres, s'ils ne sont pas exploitables,
    sont signalés dans `rejected`.

    Args:
        text: Texte libre, par exemple plusieurs liens copiés depuis un navigateur.

    Returns:
        Les liens valides dédoublonnés et les fragments rejetés.

    Example:
        >>> batch = split_youtube_links("https://youtu.be/dQw4w9WgXcQ vimeo.com/1")
        >>> len(batch.links), batch.rejected
        (1, ['vimeo.com/1'])
    """
    links: list[YoutubeLink] = []
    rejected: list[str] = []
    for fragment in re.split(r"[\s,;]+", text):
        if "." not in fragment and "/" not in fragment:
            continue
        try:
            link = parse_youtube_url(fragment)
        except InvalidYoutubeUrlError:
            rejected.append(fragment)
            continue
        if link not in links:
            links.append(link)
    return LinkBatch(links=links, rejected=rejected)


def _extract_video_id_from_youtube_path(
    path_segments: list[str],
    query: dict[str, list[str]],
) -> str | None:
    """Retrouve l'identifiant de vidéo d'un lien sur un domaine youtube.com.

    Args:
        path_segments: Segments non vides du chemin de l'URL.
        query: Paramètres de la requête, tels que renvoyés par `parse_qs`.

    Returns:
        L'identifiant brut, non validé, ou `None` si le lien n'en porte pas.
    """
    if path_segments == ["watch"]:
        return query.get("v", [None])[0]
    if len(path_segments) >= 2 and path_segments[0] in PATH_PREFIXES_WITH_VIDEO_ID:
        return path_segments[1]
    return None
