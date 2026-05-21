"""
Generación de gráficas con matplotlib/seaborn embebibles en PyQt5.
Todas las funciones retornan un objeto matplotlib.figure.Figure.
"""
import logging

import matplotlib
matplotlib.use("Agg")  # Backend sin pantalla para embeber en Qt
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import seaborn as sns

logger = logging.getLogger(__name__)

# Paleta de colores corporativa
COLOR_POSITIVO = "#27ae60"
COLOR_NEGATIVO = "#e74c3c"
COLOR_NEUTRAL   = "#95a5a6"
COLOR_MIXTO     = "#f39c12"

sns.set_theme(style="whitegrid", palette="muted")


def _cerrar_figura_anterior():
    """Libera memoria de figuras matplotlib anteriores."""
    plt.close("all")


# ------------------------------------------------------------------
# Gráfico de pastel
# ------------------------------------------------------------------

def pie_chart(positivo: float, negativo: float, neutral: float) -> plt.Figure:
    """
    Gráfico de pastel con los porcentajes de sentimiento.
    Recibe valores entre 0 y 100.
    """
    _cerrar_figura_anterior()

    etiquetas, valores, colores = [], [], []
    for etiqueta, valor, color in [
        ("Positivo", positivo, COLOR_POSITIVO),
        ("Negativo", negativo, COLOR_NEGATIVO),
        ("Neutral", neutral, COLOR_NEUTRAL),
    ]:
        if valor > 0:
            etiquetas.append(etiqueta)
            valores.append(valor)
            colores.append(color)

    if not valores:
        valores = [100]
        etiquetas = ["Sin datos"]
        colores = [COLOR_NEUTRAL]

    fig, ax = plt.subplots(figsize=(5, 4))
    wedges, texts, autotexts = ax.pie(
        valores,
        labels=etiquetas,
        colors=colores,
        autopct="%1.1f%%",
        startangle=140,
        pctdistance=0.75,
        wedgeprops={"linewidth": 1.5, "edgecolor": "white"},
    )
    for autotext in autotexts:
        autotext.set_fontsize(10)
        autotext.set_fontweight("bold")
        autotext.set_color("white")

    ax.set_title("Distribución de Sentimientos", fontsize=13, fontweight="bold", pad=15)
    fig.tight_layout()
    return fig


# ------------------------------------------------------------------
# Gráfico de barras horizontales
# ------------------------------------------------------------------

def bar_chart(
    positivo: float,
    negativo: float,
    neutral: float,
    total: int = 0,
) -> plt.Figure:
    """
    Barras horizontales con conteos y porcentajes.
    """
    _cerrar_figura_anterior()

    categorias = ["Positivo", "Negativo", "Neutral"]
    porcentajes = [positivo, negativo, neutral]
    colores = [COLOR_POSITIVO, COLOR_NEGATIVO, COLOR_NEUTRAL]

    conteos = [int(p * total / 100) if total > 0 else 0 for p in porcentajes]

    fig, ax = plt.subplots(figsize=(6, 3.5))
    bars = ax.barh(categorias, porcentajes, color=colores, edgecolor="white", height=0.5)

    for bar, pct, cnt in zip(bars, porcentajes, conteos):
        label = f"{pct:.1f}%  ({cnt})" if total > 0 else f"{pct:.1f}%"
        ax.text(
            bar.get_width() + 0.5,
            bar.get_y() + bar.get_height() / 2,
            label,
            va="center",
            fontsize=10,
            fontweight="bold",
        )

    ax.set_xlim(0, 115)
    ax.set_xlabel("Porcentaje (%)", fontsize=10)
    ax.set_title("Sentimientos por Categoría", fontsize=13, fontweight="bold")
    ax.tick_params(axis="y", labelsize=11)
    fig.tight_layout()
    return fig


# ------------------------------------------------------------------
# Gráfico de línea temporal
# ------------------------------------------------------------------

def timeline_chart(comentarios_por_fecha: dict[str, int]) -> plt.Figure:
    """
    Línea temporal del volumen de comentarios agrupados por fecha.
    """
    _cerrar_figura_anterior()

    if not comentarios_por_fecha:
        fig, ax = plt.subplots(figsize=(7, 3))
        ax.text(0.5, 0.5, "Sin datos de fechas", ha="center", va="center", fontsize=12)
        ax.set_axis_off()
        return fig

    fechas = list(comentarios_por_fecha.keys())
    cantidades = list(comentarios_por_fecha.values())

    fig, ax = plt.subplots(figsize=(7, 3.5))
    ax.plot(fechas, cantidades, marker="o", color="#2980b9", linewidth=2, markersize=5)
    ax.fill_between(range(len(fechas)), cantidades, alpha=0.15, color="#2980b9")
    ax.set_xticks(range(len(fechas)))
    ax.set_xticklabels(fechas, rotation=45, ha="right", fontsize=8)
    ax.set_ylabel("Comentarios", fontsize=10)
    ax.set_title("Volumen de Comentarios por Fecha", fontsize=13, fontweight="bold")
    fig.tight_layout()
    return fig


# ------------------------------------------------------------------
# Gráfico comparativo entre fuentes
# ------------------------------------------------------------------

def sentiment_comparison_chart(fuentes: list[dict]) -> plt.Figure:
    """
    Barras agrupadas comparando sentimientos entre múltiples fuentes.

    fuentes: [{"nombre": str, "positivo": float, "negativo": float, "neutral": float}]
    """
    _cerrar_figura_anterior()

    if not fuentes:
        fig, ax = plt.subplots(figsize=(7, 4))
        ax.text(0.5, 0.5, "Sin datos comparativos", ha="center", va="center", fontsize=12)
        ax.set_axis_off()
        return fig

    nombres = [f["nombre"] for f in fuentes]
    positivos = [f.get("positivo", 0) for f in fuentes]
    negativos = [f.get("negativo", 0) for f in fuentes]
    neutrales = [f.get("neutral", 0) for f in fuentes]

    x = range(len(nombres))
    ancho = 0.25

    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.bar([i - ancho for i in x], positivos, ancho, label="Positivo", color=COLOR_POSITIVO)
    ax.bar(list(x), negativos, ancho, label="Negativo", color=COLOR_NEGATIVO)
    ax.bar([i + ancho for i in x], neutrales, ancho, label="Neutral", color=COLOR_NEUTRAL)

    ax.set_xticks(list(x))
    ax.set_xticklabels(nombres, fontsize=10)
    ax.set_ylabel("Porcentaje (%)", fontsize=10)
    ax.set_title("Comparativa de Sentimientos por Fuente", fontsize=13, fontweight="bold")
    ax.legend(fontsize=9)
    ax.set_ylim(0, 115)
    fig.tight_layout()
    return fig
