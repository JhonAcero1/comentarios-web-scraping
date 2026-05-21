"""
Extracción de palabras clave y temas tendencia usando NLTK para español.
"""
import logging
import re
import string
from collections import Counter
from typing import Any

import nltk

logger = logging.getLogger(__name__)

# Descargar/reparar recursos de NLTK al iniciar
for _recurso in ("stopwords", "punkt", "punkt_tab", "wordnet", "omw-1.4"):
    try:
        nltk.download(_recurso, quiet=True)
    except Exception:
        pass

try:
    from nltk.corpus import stopwords as _sw
    from nltk.tokenize import word_tokenize as _wt
    from nltk.stem import SnowballStemmer as _SS
    _NLTK_OK = True
except Exception:
    _NLTK_OK = False

# Alias condicionales para que el resto del módulo funcione sin NLTK
if _NLTK_OK:
    from nltk.corpus import stopwords
    from nltk.tokenize import word_tokenize
    from nltk.stem import SnowballStemmer
else:
    logger.warning("NLTK no disponible; se usará tokenización básica.")
    word_tokenize = str.split  # type: ignore[assignment]

try:
    _STOPWORDS_ES = set(stopwords.words("spanish"))
except Exception:
    _STOPWORDS_ES = set()

_STOPWORDS_EXTRA = {
    "si", "así", "también", "además", "pero", "porque", "cuando",
    "como", "https", "http", "www", "co", "com", "rt", "via",
    "que", "de", "la", "el", "en", "y", "a", "los", "las",
}
_STOPWORDS_COMPLETAS = _STOPWORDS_ES | _STOPWORDS_EXTRA

try:
    _STEMMER = SnowballStemmer("spanish")
except Exception:
    class _FallbackStemmer:
        def stem(self, w): return w
    _STEMMER = _FallbackStemmer()  # type: ignore[assignment]


def _limpiar_texto(texto: str) -> list[str]:
    """Tokeniza y limpia un texto en español."""
    texto = texto.lower()
    # Eliminar URLs
    texto = re.sub(r"https?://\S+|www\.\S+", "", texto)
    # Eliminar menciones y hashtags
    texto = re.sub(r"[@#]\w+", "", texto)
    # Eliminar puntuación y números
    texto = re.sub(r"[" + re.escape(string.punctuation) + r"0-9]", " ", texto)

    try:
        tokens = word_tokenize(texto, language="spanish")
    except LookupError:
        tokens = texto.split()

    return [
        token for token in tokens
        if len(token) > 2 and token not in _STOPWORDS_COMPLETAS
    ]


def extract_keywords(textos: list[str], top_n: int = 50) -> list[tuple[str, int]]:
    """
    Extrae las palabras clave más frecuentes de una lista de textos.

    Retorna lista de (palabra, frecuencia) ordenada por frecuencia descendente.
    """
    if not textos:
        return []

    contador: Counter = Counter()

    for texto in textos:
        tokens = _limpiar_texto(texto)
        # Usar stem para agrupar variantes morfológicas
        stems = [_STEMMER.stem(t) for t in tokens]
        # Contar el token original más común por cada stem
        for token, stem in zip(tokens, stems):
            contador[token] += 1

    return contador.most_common(top_n)


def get_trending_topics(keywords: list[tuple[str, int]], top_n: int = 10) -> list[dict[str, Any]]:
    """
    Agrupa las palabras clave en temas tendencia (top N).

    Retorna lista de {tema, palabras_relacionadas, frecuencia_total}.
    """
    if not keywords:
        return []

    # Agrupación simple por raíz de palabra (stem)
    grupos: dict[str, dict] = {}
    for palabra, freq in keywords:
        stem = _STEMMER.stem(palabra)
        if stem not in grupos:
            grupos[stem] = {"tema": palabra, "palabras_relacionadas": [], "frecuencia_total": 0}
        grupos[stem]["palabras_relacionadas"].append(palabra)
        grupos[stem]["frecuencia_total"] += freq

    temas = sorted(grupos.values(), key=lambda x: x["frecuencia_total"], reverse=True)
    return temas[:top_n]


def keywords_como_dict(keywords: list[tuple[str, int]]) -> dict[str, int]:
    """Convierte la lista de (palabra, frecuencia) a dict para wordcloud."""
    return dict(keywords)
