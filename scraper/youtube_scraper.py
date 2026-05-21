"""
Scraper para YouTube usando la Data API v3.
Extrae título, canal y hasta 500 comentarios de un video.
"""
import logging
import re
from typing import Any

from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from config import settings

logger = logging.getLogger(__name__)

_YOUTUBE_MAX_RESULTS_PER_PAGE = 100
_MAX_COMENTARIOS = 500


def _extraer_video_id(url_o_id: str) -> str:
    """Extrae el video ID de una URL de YouTube o lo retorna directamente."""
    patrones = [
        r"(?:v=|youtu\.be/)([A-Za-z0-9_-]{11})",
        r"(?:embed/)([A-Za-z0-9_-]{11})",
    ]
    for patron in patrones:
        match = re.search(patron, url_o_id)
        if match:
            return match.group(1)
    # Asumir que es directamente un ID si tiene 11 caracteres
    if re.match(r"^[A-Za-z0-9_-]{11}$", url_o_id.strip()):
        return url_o_id.strip()
    raise ValueError(f"No se pudo extraer el ID de video de: '{url_o_id}'")


def obtener_comentarios(url_o_id: str) -> dict[str, Any]:
    """
    Obtiene los comentarios de un video de YouTube.

    Retorna:
        {
            "titulo": str,
            "autor_canal": str,
            "url_fuente": str,
            "comentarios": [{"autor": str, "texto": str, "fecha": str}]
        }
    """
    video_id = _extraer_video_id(url_o_id)
    youtube = build("youtube", "v3", developerKey=settings.YOUTUBE_API_KEY)

    # --- Obtener metadatos del video ---
    try:
        respuesta_video = youtube.videos().list(
            part="snippet",
            id=video_id,
        ).execute()
    except HttpError as e:
        raise RuntimeError(f"Error al obtener datos del video {video_id}: {e}") from e

    items = respuesta_video.get("items", [])
    if not items:
        raise ValueError(f"No se encontró el video con ID: {video_id}")

    snippet = items[0]["snippet"]
    titulo = snippet.get("title", "Sin título")
    autor_canal = snippet.get("channelTitle", "Desconocido")
    url_fuente = f"https://www.youtube.com/watch?v={video_id}"

    logger.info("Video encontrado: '%s' — canal: '%s'", titulo, autor_canal)

    # --- Obtener comentarios con paginación ---
    comentarios: list[dict] = []
    next_page_token = None

    try:
        while len(comentarios) < _MAX_COMENTARIOS:
            kwargs: dict[str, Any] = {
                "part": "snippet",
                "videoId": video_id,
                "maxResults": _YOUTUBE_MAX_RESULTS_PER_PAGE,
                "textFormat": "plainText",
                "order": "relevance",
            }
            if next_page_token:
                kwargs["pageToken"] = next_page_token

            respuesta = youtube.commentThreads().list(**kwargs).execute()

            for item in respuesta.get("items", []):
                top_comment = item["snippet"]["topLevelComment"]["snippet"]
                comentarios.append({
                    "autor": top_comment.get("authorDisplayName", "Anónimo"),
                    "texto": top_comment.get("textDisplay", ""),
                    "fecha": top_comment.get("publishedAt", ""),
                })
                if len(comentarios) >= _MAX_COMENTARIOS:
                    break

            next_page_token = respuesta.get("nextPageToken")
            if not next_page_token:
                break

    except HttpError as e:
        error_info = str(e)
        if "commentsDisabled" in error_info or "403" in error_info:
            logger.warning("Los comentarios están desactivados para el video %s.", video_id)
            return {
                "titulo": titulo,
                "autor_canal": autor_canal,
                "url_fuente": url_fuente,
                "comentarios": [],
                "advertencia": "Los comentarios están desactivados para este video.",
            }
        raise RuntimeError(f"Error al obtener comentarios: {e}") from e

    logger.info("Se obtuvieron %d comentarios de YouTube.", len(comentarios))
    return {
        "titulo": titulo,
        "autor_canal": autor_canal,
        "url_fuente": url_fuente,
        "comentarios": comentarios,
    }
