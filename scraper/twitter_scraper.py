"""
Scraper para Twitter/X usando Tweepy con la API v2 (Bearer Token).
Busca tweets recientes relacionados con un término o URL de tweet.
"""
import logging
import re
from typing import Any

import tweepy

from config import settings

logger = logging.getLogger(__name__)

_MAX_TWEETS = 100


def _extraer_tweet_id(url_o_termino: str) -> str | None:
    """Si el input es una URL de tweet, extrae su ID; si no, retorna None."""
    match = re.search(r"twitter\.com/\w+/status/(\d+)|x\.com/\w+/status/(\d+)", url_o_termino)
    if match:
        return match.group(1) or match.group(2)
    return None


def obtener_tweets(termino_o_url: str) -> dict[str, Any]:
    """
    Busca tweets recientes relacionados con el término o hilo de tweet dado.

    Retorna:
        {
            "titulo": str,
            "url_fuente": str,
            "comentarios": [{"autor": str, "texto": str, "fecha": str}]
        }
    """
    cliente = tweepy.Client(bearer_token=settings.TWITTER_BEARER_TOKEN, wait_on_rate_limit=True)

    tweet_id = _extraer_tweet_id(termino_o_url)
    comentarios: list[dict] = []
    titulo = termino_o_url

    if tweet_id:
        # Buscar respuestas al tweet específico
        try:
            tweet_resp = cliente.get_tweet(
                tweet_id,
                tweet_fields=["text", "author_id", "created_at"],
                expansions=["author_id"],
                user_fields=["username"],
            )
            if tweet_resp.data:
                titulo = tweet_resp.data.text[:100]
        except tweepy.TweepyException as e:
            raise RuntimeError(f"Error al obtener el tweet {tweet_id}: {e}") from e

        query = f"conversation_id:{tweet_id} -is:retweet"
        url_fuente = termino_o_url
    else:
        # Búsqueda por término de texto
        query = f"({termino_o_url}) -is:retweet lang:es"
        url_fuente = f"Búsqueda: {termino_o_url}"

    logger.info("Buscando tweets con query: %s", query)

    try:
        respuesta = cliente.search_recent_tweets(
            query=query,
            max_results=min(_MAX_TWEETS, 100),
            tweet_fields=["author_id", "created_at", "text"],
            expansions=["author_id"],
            user_fields=["username", "name"],
        )
    except tweepy.TweepyException as e:
        raise RuntimeError(f"Error al buscar tweets: {e}") from e

    if not respuesta.data:
        logger.warning("No se encontraron tweets para: %s", termino_o_url)
        return {
            "titulo": titulo,
            "url_fuente": url_fuente,
            "comentarios": [],
            "advertencia": "No se encontraron tweets recientes para este término.",
        }

    # Construir mapa usuario_id -> username
    usuarios: dict[str, str] = {}
    if respuesta.includes and "users" in respuesta.includes:
        for usuario in respuesta.includes["users"]:
            usuarios[str(usuario.id)] = usuario.username

    for tweet in respuesta.data:
        username = usuarios.get(str(tweet.author_id), f"user_{tweet.author_id}")
        comentarios.append({
            "autor": f"@{username}",
            "texto": tweet.text,
            "fecha": str(tweet.created_at) if tweet.created_at else "",
        })

    logger.info("Se obtuvieron %d tweets.", len(comentarios))
    return {
        "titulo": titulo,
        "url_fuente": url_fuente,
        "comentarios": comentarios,
    }
