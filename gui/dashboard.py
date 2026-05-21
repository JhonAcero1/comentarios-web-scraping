"""
Widget principal del dashboard: cards de métricas + gráficos matplotlib embebidos.
"""
import logging
from typing import Any

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont, QColor
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QSizePolicy,
)
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas

from visualizations import charts

logger = logging.getLogger(__name__)


class _MetricCard(QFrame):
    """Card compacta que muestra una métrica: título + valor."""

    def __init__(self, titulo: str, valor: str, color: str, parent=None):
        super().__init__(parent)
        self.setFrameShape(QFrame.StyledPanel)
        self.setStyleSheet(f"""
            QFrame {{
                background-color: {color};
                border-radius: 10px;
                padding: 10px;
            }}
        """)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setMinimumHeight(80)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(4)

        lbl_titulo = QLabel(titulo)
        lbl_titulo.setFont(QFont("Segoe UI", 9, QFont.Bold))
        lbl_titulo.setStyleSheet("color: rgba(255,255,255,0.85);")
        lbl_titulo.setAlignment(Qt.AlignCenter)

        self.lbl_valor = QLabel(valor)
        self.lbl_valor.setFont(QFont("Segoe UI", 20, QFont.Bold))
        self.lbl_valor.setStyleSheet("color: white;")
        self.lbl_valor.setAlignment(Qt.AlignCenter)

        layout.addWidget(lbl_titulo)
        layout.addWidget(self.lbl_valor)

    def set_valor(self, valor: str):
        self.lbl_valor.setText(valor)


class DashboardWidget(QWidget):
    """
    Panel de resultados que muestra:
    - 4 cards de métricas (total, % pos, % neg, % neu)
    - Gráfico de pastel y gráfico de barras
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(12)

        # --- Cards de métricas ---
        cards_layout = QHBoxLayout()
        cards_layout.setSpacing(10)

        self.card_total = _MetricCard("Total Comentarios", "—", "#546E7A")
        self.card_pos   = _MetricCard("Positivos", "—%", "#388E3C")
        self.card_neg   = _MetricCard("Negativos", "—%", "#C62828")
        self.card_neu   = _MetricCard("Neutrales", "—%", "#78909C")

        for card in (self.card_total, self.card_pos, self.card_neg, self.card_neu):
            cards_layout.addWidget(card)
        layout.addLayout(cards_layout)

        # --- Gráficos ---
        graficos_layout = QHBoxLayout()
        graficos_layout.setSpacing(10)

        fig_pastel = charts.pie_chart(0, 0, 100)
        self.canvas_pastel = FigureCanvas(fig_pastel)
        self.canvas_pastel.setMinimumHeight(280)

        fig_barras = charts.bar_chart(0, 0, 100)
        self.canvas_barras = FigureCanvas(fig_barras)
        self.canvas_barras.setMinimumHeight(280)

        graficos_layout.addWidget(self.canvas_pastel)
        graficos_layout.addWidget(self.canvas_barras)
        layout.addLayout(graficos_layout)

    def update_data(self, sesion_data: dict[str, Any], _comentarios: list[dict]):
        """Actualiza las métricas y los gráficos con los datos del análisis."""
        total = sesion_data.get("total_comentarios", 0)
        pct_pos = sesion_data.get("pct_positivo", 0.0)
        pct_neg = sesion_data.get("pct_negativo", 0.0)
        pct_neu = sesion_data.get("pct_neutral", 0.0)

        self.card_total.set_valor(str(total))
        self.card_pos.set_valor(f"{pct_pos:.1f}%")
        self.card_neg.set_valor(f"{pct_neg:.1f}%")
        self.card_neu.set_valor(f"{pct_neu:.1f}%")

        # Actualizar gráfico de pastel
        fig_pastel = charts.pie_chart(pct_pos, pct_neg, pct_neu)
        self.canvas_pastel.figure = fig_pastel
        self.canvas_pastel.draw()

        # Actualizar gráfico de barras
        fig_barras = charts.bar_chart(pct_pos, pct_neg, pct_neu, total=total)
        self.canvas_barras.figure = fig_barras
        self.canvas_barras.draw()

        logger.debug("Dashboard actualizado: total=%d, pos=%.1f%%, neg=%.1f%%", total, pct_pos, pct_neg)
