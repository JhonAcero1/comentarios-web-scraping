"""
Análisis de sentimientos usando Azure AI Language Service.
Procesa comentarios en lotes de 10 (límite del free tier).
"""
import logging
from typing import Any

from azure.ai.textanalytics import TextAnalyticsClient
from azure.core.credentials import AzureKeyCredential
from azure.core.exceptions import HttpResponseError

from config import settings

logger = logging.getLogger(__name__)

_BATCH_SIZE = 10  # Límite del free tier de Azure Language


def _crear_cliente() -> TextAnalyticsClient:
    """Crea y retorna un cliente autenticado de Azure Text Analytics."""
    credential = AzureKeyCredential(settings.AZURE_LANGUAGE_KEY)
    return TextAnalyticsClient(
        endpoint=settings.AZURE_LANGUAGE_ENDPOINT,
        credential=credential,
    )


def analyze_batch(
    comentarios: list[str],
    language: str = "es",
) -> list[dict[str, Any]]:
    """
    Analiza el sentimiento de una lista de textos en lotes de 10.

    Retorna lista de dicts con:
        sentimiento, score_positivo, score_negativo, score_neutral
    """
    if not comentarios:
        return []

    cliente = _crear_cliente()
    resultados: list[dict] = []

    # Dividir en lotes de _BATCH_SIZE
    for i in range(0, len(comentarios), _BATCH_SIZE):
        lote = comentarios[i : i + _BATCH_SIZE]
        documentos = [
            {"id": str(j), "language": language, "text": texto[:5120]}  # límite de caracteres
            for j, texto in enumerate(lote)
        ]

        try:
            respuesta = cliente.analyze_sentiment(documents=documentos, show_opinion_mining=False)
            for doc in respuesta:
                if doc.is_error:
                    logger.warning("Error en documento %s: %s", doc.id, doc.error)
                    resultados.append({
                        "sentimiento": "neutral",
                        "score_positivo": 0.0,
                        "score_negativo": 0.0,
                        "score_neutral": 1.0,
                    })
                else:
                    scores = doc.confidence_scores
                    resultados.append({
                        "sentimiento": doc.sentiment,
                        "score_positivo": round(scores.positive, 4),
                        "score_negativo": round(scores.negative, 4),
                        "score_neutral": round(scores.neutral, 4),
                    })
        except HttpResponseError as e:
            logger.error("Error al llamar a Azure Language Service (lote %d): %s", i, e)
            # Rellenar con neutral para no perder el conteo
            resultados.extend([{
                "sentimiento": "neutral",
                "score_positivo": 0.0,
                "score_negativo": 0.0,
                "score_neutral": 1.0,
            }] * len(lote))

    logger.info("Análisis NLP completado: %d comentarios procesados.", len(resultados))
    return resultados


def generate_summary(resultados: list[dict]) -> str:
    """
    Genera un resumen textual de la percepción general basado en los resultados.

    Ejemplo: "El 72% de los comentarios son negativos, 15% positivos y 13% neutrales."
    """
    if not resultados:
        return "No hay comentarios para analizar."

    total = len(resultados)
    conteos = {"positive": 0, "negative": 0, "neutral": 0, "mixed": 0}

    for r in resultados:
        sent = r.get("sentimiento", "neutral")
        conteos[sent] = conteos.get(sent, 0) + 1

    pct = {k: round((v / total) * 100, 1) for k, v in conteos.items()}

    # Determinar sentimiento dominante
    dominante = max(conteos, key=lambda k: conteos[k])
    etiquetas = {
        "positive": "positivos",
        "negative": "negativos",
        "neutral": "neutrales",
        "mixed": "mixtos",
    }

    partes = [
        f"El {pct[dominante]}% de los comentarios son {etiquetas[dominante]}."
    ]

    otros = [(k, v) for k, v in pct.items() if k != dominante and v > 0]
    otros.sort(key=lambda x: x[1], reverse=True)

    if otros:
        segmentos = ", ".join(
            f"{v}% {etiquetas[k]}" for k, v in otros
        )
        partes.append(f"Le siguen: {segmentos}.")

    avg_pos = round(sum(r["score_positivo"] for r in resultados) / total, 3)
    avg_neg = round(sum(r["score_negativo"] for r in resultados) / total, 3)

    if avg_neg > 0.6:
        partes.append("La percepción general es marcadamente negativa.")
    elif avg_pos > 0.6:
        partes.append("La percepción general es marcadamente positiva.")
    else:
        partes.append("La percepción general es mixta o moderada.")

    return " ".join(partes)
