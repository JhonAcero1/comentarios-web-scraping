"""
Exportación de resultados a CSV, Excel y PDF.
"""
import io
import logging
from datetime import datetime
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from openpyxl.drawing.image import Image as XLImage
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    Image as RLImage, PageBreak,
)

logger = logging.getLogger(__name__)

# Colores de sentimiento para Excel
_FILL_POSITIVO = PatternFill(start_color="C8E6C9", end_color="C8E6C9", fill_type="solid")
_FILL_NEGATIVO  = PatternFill(start_color="FFCDD2", end_color="FFCDD2", fill_type="solid")
_FILL_NEUTRAL   = PatternFill(start_color="ECEFF1", end_color="ECEFF1", fill_type="solid")
_FILL_MIXTO     = PatternFill(start_color="FFF9C4", end_color="FFF9C4", fill_type="solid")
_FILL_HEADER    = PatternFill(start_color="37474F", end_color="37474F", fill_type="solid")

_SENTIMIENTO_FILLS = {
    "positive": _FILL_POSITIVO,
    "negative": _FILL_NEGATIVO,
    "neutral": _FILL_NEUTRAL,
    "mixed": _FILL_MIXTO,
}


# ------------------------------------------------------------------
# CSV
# ------------------------------------------------------------------

def export_csv(comentarios: list[dict], filepath: str | Path):
    """Exporta la lista de comentarios a un archivo CSV."""
    columnas = [
        "autor", "texto", "sentimiento",
        "score_positivo", "score_negativo", "score_neutral",
        "palabras_clave", "fecha_comentario",
    ]
    df = pd.DataFrame(comentarios)
    for col in columnas:
        if col not in df.columns:
            df[col] = ""
    df[columnas].to_csv(filepath, index=False, encoding="utf-8-sig")
    logger.info("CSV exportado: %s", filepath)


# ------------------------------------------------------------------
# Excel
# ------------------------------------------------------------------

def export_excel(
    sesion_data: dict[str, Any],
    comentarios: list[dict],
    filepath: str | Path,
    fig_pastel: plt.Figure | None = None,
):
    """
    Exporta a Excel con dos hojas:
      - 'Resumen': métricas generales y gráfico de pastel
      - 'Comentarios': tabla con formato condicional por sentimiento
    """
    wb = Workbook()

    # --- Hoja Resumen ---
    ws_resumen = wb.active
    ws_resumen.title = "Resumen"

    titulo_font = Font(bold=True, size=14, color="FFFFFF")
    subtitulo_font = Font(bold=True, size=11)
    thin_border = Border(
        left=Side(style="thin"), right=Side(style="thin"),
        top=Side(style="thin"), bottom=Side(style="thin"),
    )

    ws_resumen["A1"] = "ANÁLISIS DE SENTIMIENTOS EN REDES SOCIALES"
    ws_resumen["A1"].font = Font(bold=True, size=16, color="FFFFFF")
    ws_resumen["A1"].fill = _FILL_HEADER
    ws_resumen["A1"].alignment = Alignment(horizontal="center")
    ws_resumen.merge_cells("A1:D1")

    metricas = [
        ("Fuente", sesion_data.get("fuente", "")),
        ("URL / Término", sesion_data.get("url_fuente", "")),
        ("Título del contenido", sesion_data.get("titulo_contenido", "")),
        ("Fecha de análisis", str(sesion_data.get("fecha_analisis", datetime.now()))),
        ("Total de comentarios", sesion_data.get("total_comentarios", 0)),
        ("% Positivo", f"{sesion_data.get('pct_positivo', 0):.1f}%"),
        ("% Negativo", f"{sesion_data.get('pct_negativo', 0):.1f}%"),
        ("% Neutral", f"{sesion_data.get('pct_neutral', 0):.1f}%"),
        ("Resumen de percepción", sesion_data.get("resumen_percepcion", "")),
    ]

    for fila_idx, (clave, valor) in enumerate(metricas, start=3):
        celda_clave = ws_resumen.cell(row=fila_idx, column=1, value=clave)
        celda_valor = ws_resumen.cell(row=fila_idx, column=2, value=valor)
        celda_clave.font = subtitulo_font
        celda_clave.fill = PatternFill(start_color="B0BEC5", end_color="B0BEC5", fill_type="solid")
        celda_clave.border = thin_border
        celda_valor.border = thin_border
        celda_valor.alignment = Alignment(wrap_text=True)

    ws_resumen.column_dimensions["A"].width = 25
    ws_resumen.column_dimensions["B"].width = 60

    # Embeber gráfico de pastel si está disponible
    if fig_pastel is not None:
        try:
            buf = io.BytesIO()
            fig_pastel.savefig(buf, format="png", dpi=120, bbox_inches="tight")
            buf.seek(0)
            img = XLImage(buf)
            img.width = 350
            img.height = 280
            ws_resumen.add_image(img, "D3")
        except Exception as e:
            logger.warning("No se pudo embeber el gráfico en Excel: %s", e)

    # --- Hoja Comentarios ---
    ws_com = wb.create_sheet("Comentarios")
    encabezados = [
        "Autor", "Texto", "Sentimiento",
        "Score +", "Score -", "Score ~",
        "Palabras Clave", "Fecha",
    ]
    ws_com.append(encabezados)
    for col_idx, enc in enumerate(encabezados, 1):
        celda = ws_com.cell(row=1, column=col_idx)
        celda.font = Font(bold=True, color="FFFFFF")
        celda.fill = _FILL_HEADER
        celda.alignment = Alignment(horizontal="center")
        celda.border = thin_border

    anchos = [20, 60, 15, 10, 10, 10, 30, 20]
    for i, ancho in enumerate(anchos, 1):
        ws_com.column_dimensions[get_column_letter(i)].width = ancho

    for fila_idx, com in enumerate(comentarios, start=2):
        sentimiento = com.get("sentimiento", "neutral")
        fila = [
            com.get("autor", ""),
            com.get("texto", ""),
            sentimiento,
            com.get("score_positivo", 0),
            com.get("score_negativo", 0),
            com.get("score_neutral", 0),
            com.get("palabras_clave", ""),
            com.get("fecha_comentario", ""),
        ]
        ws_com.append(fila)
        fill = _SENTIMIENTO_FILLS.get(sentimiento, _FILL_NEUTRAL)
        for col_idx in range(1, len(encabezados) + 1):
            celda = ws_com.cell(row=fila_idx, column=col_idx)
            celda.fill = fill
            celda.border = thin_border
            if col_idx == 2:
                celda.alignment = Alignment(wrap_text=True)

    wb.save(filepath)
    logger.info("Excel exportado: %s", filepath)


# ------------------------------------------------------------------
# PDF
# ------------------------------------------------------------------

def export_pdf(
    sesion_data: dict[str, Any],
    comentarios: list[dict],
    charts: dict[str, plt.Figure],
    filepath: str | Path,
):
    """
    Exporta a PDF con:
      - Pág 1: resumen y gráfico de pastel
      - Pág 2: gráfico de barras y wordcloud
      - Pág 3+: tabla de comentarios paginada
    """
    doc = SimpleDocTemplate(
        str(filepath),
        pagesize=A4,
        rightMargin=2 * cm,
        leftMargin=2 * cm,
        topMargin=2.5 * cm,
        bottomMargin=2 * cm,
    )

    estilos = getSampleStyleSheet()
    estilo_titulo = ParagraphStyle(
        "Titulo",
        parent=estilos["Title"],
        fontSize=18,
        textColor=colors.HexColor("#263238"),
        spaceAfter=8,
    )
    estilo_subtitulo = ParagraphStyle(
        "Subtitulo",
        parent=estilos["Heading2"],
        fontSize=12,
        textColor=colors.HexColor("#37474F"),
        spaceAfter=4,
    )
    estilo_normal = estilos["Normal"]
    estilo_normal.fontSize = 9

    contenido = []

    # --- Página 1: Resumen ---
    contenido.append(Paragraph("Análisis de Sentimientos en Redes Sociales", estilo_titulo))
    contenido.append(Spacer(1, 0.3 * cm))

    info_resumen = [
        ["Fuente", sesion_data.get("fuente", "")],
        ["URL / Término", sesion_data.get("url_fuente", "")],
        ["Título", sesion_data.get("titulo_contenido", "")],
        ["Fecha análisis", str(sesion_data.get("fecha_analisis", ""))],
        ["Total comentarios", str(sesion_data.get("total_comentarios", 0))],
        ["% Positivo", f"{sesion_data.get('pct_positivo', 0):.1f}%"],
        ["% Negativo", f"{sesion_data.get('pct_negativo', 0):.1f}%"],
        ["% Neutral", f"{sesion_data.get('pct_neutral', 0):.1f}%"],
    ]

    tabla_resumen = Table(info_resumen, colWidths=[5 * cm, 12 * cm])
    tabla_resumen.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#B0BEC5")),
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("ROWBACKGROUNDS", (1, 0), (1, -1), [colors.white, colors.HexColor("#F5F5F5")]),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("PADDING", (0, 0), (-1, -1), 5),
        ("WORDWRAP", (1, 0), (1, -1), True),
    ]))
    contenido.append(tabla_resumen)
    contenido.append(Spacer(1, 0.4 * cm))

    resumen_texto = sesion_data.get("resumen_percepcion", "")
    if resumen_texto:
        contenido.append(Paragraph("Percepción General:", estilo_subtitulo))
        contenido.append(Paragraph(resumen_texto, estilo_normal))
        contenido.append(Spacer(1, 0.3 * cm))

    # Gráfico de pastel en página 1
    _agregar_figura_pdf(contenido, charts.get("pastel"), ancho=9 * cm)

    contenido.append(PageBreak())

    # --- Página 2: Barras + Wordcloud ---
    contenido.append(Paragraph("Gráficos de Análisis", estilo_subtitulo))
    _agregar_figura_pdf(contenido, charts.get("barras"), ancho=14 * cm)
    contenido.append(Spacer(1, 0.5 * cm))
    _agregar_figura_pdf(contenido, charts.get("wordcloud"), ancho=14 * cm)

    contenido.append(PageBreak())

    # --- Página 3+: Tabla de comentarios ---
    contenido.append(Paragraph("Detalle de Comentarios", estilo_subtitulo))
    contenido.append(Spacer(1, 0.2 * cm))

    encabezados_tabla = ["Autor", "Texto", "Sentimiento", "Score +", "Score -", "Fecha"]
    filas_tabla = [encabezados_tabla]

    for com in comentarios:
        texto = com.get("texto", "")[:200]  # Truncar para PDF
        filas_tabla.append([
            com.get("autor", "")[:25],
            texto,
            com.get("sentimiento", ""),
            f"{com.get('score_positivo', 0):.2f}",
            f"{com.get('score_negativo', 0):.2f}",
            com.get("fecha_comentario", "")[:16],
        ])

    color_filas = []
    for i, com in enumerate(comentarios, start=1):
        sent = com.get("sentimiento", "neutral")
        color_map = {
            "positive": colors.HexColor("#C8E6C9"),
            "negative": colors.HexColor("#FFCDD2"),
            "neutral": colors.HexColor("#ECEFF1"),
            "mixed": colors.HexColor("#FFF9C4"),
        }
        c = color_map.get(sent, colors.white)
        color_filas.append(("BACKGROUND", (0, i), (-1, i), c))

    tabla_com = Table(
        filas_tabla,
        colWidths=[3 * cm, 7.5 * cm, 2.5 * cm, 1.5 * cm, 1.5 * cm, 2.5 * cm],
        repeatRows=1,
    )
    estilo_tabla = [
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#37474F")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 7.5),
        ("GRID", (0, 0), (-1, -1), 0.3, colors.grey),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("WORDWRAP", (1, 0), (1, -1), True),
        ("PADDING", (0, 0), (-1, -1), 4),
    ] + color_filas

    tabla_com.setStyle(TableStyle(estilo_tabla))
    contenido.append(tabla_com)

    doc.build(contenido)
    logger.info("PDF exportado: %s", filepath)


def _agregar_figura_pdf(contenido: list, fig: plt.Figure | None, ancho: float = 12 * cm):
    """Convierte una Figure de matplotlib a imagen y la agrega al PDF."""
    if fig is None:
        return
    try:
        buf = io.BytesIO()
        fig.savefig(buf, format="png", dpi=150, bbox_inches="tight")
        buf.seek(0)
        img = RLImage(buf, width=ancho)
        contenido.append(img)
    except Exception as e:
        logger.warning("No se pudo embeber la figura en el PDF: %s", e)
