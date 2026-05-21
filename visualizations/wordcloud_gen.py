"""
Generación de nube de palabras embebible en PyQt5.
"""
import logging

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from wordcloud import WordCloud

logger = logging.getLogger(__name__)


def generate_wordcloud(keywords: dict[str, int]) -> plt.Figure:
    """
    Genera una nube de palabras a partir de un diccionario {palabra: frecuencia}.

    Retorna una Figure de matplotlib lista para embeber en PyQt5.
    """
    plt.close("all")

    if not keywords:
        fig, ax = plt.subplots(figsize=(8, 4))
        ax.text(
            0.5, 0.5,
            "No hay palabras clave para mostrar",
            ha="center", va="center", fontsize=14, color="gray",
        )
        ax.set_axis_off()
        return fig

    wc = WordCloud(
        width=800,
        height=400,
        background_color="white",
        colormap="RdYlGn",
        max_words=100,
        prefer_horizontal=0.85,
        collocations=False,
        font_path=None,
    ).generate_from_frequencies(keywords)

    fig, ax = plt.subplots(figsize=(9, 4.5))
    ax.imshow(wc, interpolation="bilinear")
    ax.set_axis_off()
    ax.set_title("Nube de Palabras Clave", fontsize=14, fontweight="bold", pad=12)
    fig.tight_layout(pad=0.5)
    return fig
