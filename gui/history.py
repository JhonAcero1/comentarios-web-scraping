"""
Diálogo de historial de análisis desde Azure SQL.
"""
import logging

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QFont
from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem,
    QPushButton, QLabel, QHeaderView, QMessageBox, QSizePolicy,
)

logger = logging.getLogger(__name__)


class HistoryDialog(QDialog):
    """Ventana modal con el historial de sesiones guardadas en la BD."""

    # Señal emitida cuando el usuario elige cargar un análisis anterior
    sesion_seleccionada = pyqtSignal(int)

    def __init__(self, db_manager, parent=None):
        super().__init__(parent)
        self._db = db_manager
        self._sesion_id_seleccionada: int | None = None

        self.setWindowTitle("Historial de Análisis")
        self.setMinimumSize(900, 500)
        self.setModal(True)
        self._build_ui()
        self._cargar_datos()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(15, 15, 15, 15)
        layout.setSpacing(10)

        titulo = QLabel("Historial de Análisis Realizados")
        titulo.setFont(QFont("Segoe UI", 13, QFont.Bold))
        titulo.setAlignment(Qt.AlignCenter)
        layout.addWidget(titulo)

        # Tabla
        self.tabla = QTableWidget()
        self.tabla.setColumnCount(8)
        self.tabla.setHorizontalHeaderLabels([
            "ID", "Fecha", "Fuente", "URL / Término",
            "Título", "Total", "% Pos", "% Neg",
        ])
        self.tabla.setEditTriggers(QTableWidget.NoEditTriggers)
        self.tabla.setSelectionBehavior(QTableWidget.SelectRows)
        self.tabla.setAlternatingRowColors(True)
        self.tabla.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        self.tabla.horizontalHeader().setSectionResizeMode(4, QHeaderView.Stretch)
        self.tabla.setStyleSheet("""
            QTableWidget { font-size: 10px; }
            QHeaderView::section { background-color: #37474F; color: white; font-weight: bold; }
        """)
        self.tabla.selectionModel().selectionChanged.connect(self._on_seleccion_cambio)
        layout.addWidget(self.tabla)

        # Botones
        botones_layout = QHBoxLayout()
        self.btn_cargar = QPushButton("Cargar Análisis Seleccionado")
        self.btn_cargar.setEnabled(False)
        self.btn_cargar.setStyleSheet(
            "QPushButton { background-color: #1976D2; color: white; "
            "border-radius: 5px; padding: 8px 16px; font-weight: bold; }"
            "QPushButton:disabled { background-color: #B0BEC5; }"
            "QPushButton:hover { background-color: #1565C0; }"
        )
        self.btn_cargar.clicked.connect(self._on_cargar)

        btn_cerrar = QPushButton("Cerrar")
        btn_cerrar.setStyleSheet(
            "QPushButton { background-color: #546E7A; color: white; "
            "border-radius: 5px; padding: 8px 16px; }"
            "QPushButton:hover { background-color: #455A64; }"
        )
        btn_cerrar.clicked.connect(self.reject)

        botones_layout.addWidget(self.btn_cargar)
        botones_layout.addStretch()
        botones_layout.addWidget(btn_cerrar)
        layout.addLayout(botones_layout)

    def _cargar_datos(self):
        """Consulta la BD y llena la tabla."""
        try:
            sesiones = self._db.obtener_historial()
        except Exception as e:
            QMessageBox.critical(
                self, "Error de base de datos",
                f"No se pudo obtener el historial:\n{e}",
            )
            return

        self.tabla.setRowCount(len(sesiones))
        for fila_idx, ses in enumerate(sesiones):
            valores = [
                str(ses.get("id", "")),
                str(ses.get("fecha_analisis", ""))[:16],
                ses.get("fuente", ""),
                ses.get("url_fuente", ""),
                ses.get("titulo_contenido", ""),
                str(ses.get("total_comentarios", 0)),
                f"{ses.get('pct_positivo', 0):.1f}%",
                f"{ses.get('pct_negativo', 0):.1f}%",
            ]
            for col_idx, valor in enumerate(valores):
                item = QTableWidgetItem(valor)
                item.setTextAlignment(Qt.AlignCenter)
                if col_idx == 0:
                    item.setData(Qt.UserRole, ses.get("id"))
                self.tabla.setItem(fila_idx, col_idx, item)

        self.tabla.resizeColumnsToContents()

    def _on_seleccion_cambio(self):
        filas = self.tabla.selectionModel().selectedRows()
        self.btn_cargar.setEnabled(bool(filas))
        if filas:
            item = self.tabla.item(filas[0].row(), 0)
            self._sesion_id_seleccionada = item.data(Qt.UserRole) if item else None

    def _on_cargar(self):
        if self._sesion_id_seleccionada is not None:
            self.sesion_seleccionada.emit(self._sesion_id_seleccionada)
            self.accept()
