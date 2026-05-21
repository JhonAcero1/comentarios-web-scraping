"""
Ventana principal de la aplicación PyQt5.
Coordina scraping, NLP, visualizaciones, BD y exportaciones.
"""
import logging
import os
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any

from PyQt5.QtCore import Qt, QThread, pyqtSignal, QObject
from PyQt5.QtGui import QFont, QColor, QIcon
from PyQt5.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QComboBox, QLineEdit, QPushButton,
    QProgressBar, QTabWidget, QTableWidget, QTableWidgetItem,
    QHeaderView, QMessageBox, QFileDialog, QScrollArea,
    QFrame, QSplitter, QListWidget, QListWidgetItem, QSizePolicy,
)
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas

from database.db_manager import DBManager
from gui.dashboard import DashboardWidget
from gui.history import HistoryDialog
from nlp import keywords as kw_module
from nlp import sentiment as sent_module
from scraper import facebook_scraper, reddit_scraper, youtube_scraper
from visualizations import charts, wordcloud_gen
from export import exporter

logger = logging.getLogger(__name__)

# --------------------------------------------------------------------------
# Worker (hilo separado para scraping + NLP)
# --------------------------------------------------------------------------

class AnalysisWorker(QObject):
    """Realiza el análisis completo en un QThread para no bloquear la GUI."""

    progreso = pyqtSignal(int, str)       # (porcentaje, mensaje)
    completado = pyqtSignal(dict, list)   # (sesion_data, comentarios_enriquecidos)
    error = pyqtSignal(str)

    def __init__(self, fuente: str, entrada: str, db: DBManager):
        super().__init__()
        self.fuente = fuente
        self.entrada = entrada
        self.db = db
        self._fuentes_multiples: list[dict] | None = None

    def set_fuentes_multiples(self, fuentes: list[dict]):
        """Configura análisis de múltiples fuentes simultáneamente."""
        self._fuentes_multiples = fuentes

    def run(self):
        try:
            if self._fuentes_multiples:
                self._run_multiples()
            else:
                self._run_simple(self.fuente, self.entrada)
        except Exception as e:
            logger.exception("Error en el análisis:")
            self.error.emit(str(e))

    def _run_simple(self, fuente: str, entrada: str):
        """Análisis de una sola fuente."""
        self.progreso.emit(5, f"Obteniendo comentarios de {fuente}...")
        raw = self._scrape(fuente, entrada)

        if advertencia := raw.get("advertencia"):
            logger.warning("Advertencia del scraper: %s", advertencia)

        comentarios_raw = raw.get("comentarios", [])
        if not comentarios_raw:
            self.error.emit(
                raw.get("advertencia", f"No se obtuvieron comentarios de {fuente}.")
            )
            return

        self.progreso.emit(40, "Analizando sentimientos con Azure Language...")
        textos = [c["texto"] for c in comentarios_raw]
        resultados_nlp = sent_module.analyze_batch(textos)

        self.progreso.emit(65, "Extrayendo palabras clave...")
        keywords = kw_module.extract_keywords(textos)

        # Combinar datos
        comentarios = []
        for com, nlp in zip(comentarios_raw, resultados_nlp):
            top_kw = ", ".join(
                w for w, _ in kw_module.extract_keywords([com["texto"]], top_n=5)
            )
            comentarios.append({
                **com,
                **nlp,
                "palabras_clave": top_kw,
                "fecha_comentario": com.get("fecha", ""),
            })

        self.progreso.emit(75, "Calculando estadísticas...")
        total = len(comentarios)
        conteos = Counter(c["sentimiento"] for c in comentarios)
        pct_pos = round((conteos.get("positive", 0) / total) * 100, 1)
        pct_neg = round((conteos.get("negative", 0) / total) * 100, 1)
        pct_neu = round(100 - pct_pos - pct_neg, 1)
        resumen = sent_module.generate_summary(resultados_nlp)

        sesion_data = {
            "fuente": fuente,
            "url_fuente": raw.get("url_fuente", entrada),
            "titulo_contenido": raw.get("titulo", raw.get("autor_canal", entrada)),
            "total_comentarios": total,
            "pct_positivo": pct_pos,
            "pct_negativo": pct_neg,
            "pct_neutral": pct_neu,
            "resumen_percepcion": resumen,
            "keywords": keywords,
            "fecha_analisis": datetime.now(),
        }

        self.progreso.emit(85, "Guardando en Azure SQL...")
        sesion_id = self.db.guardar_sesion(sesion_data)
        self.db.guardar_comentarios(comentarios, sesion_id)
        sesion_data["sesion_id"] = sesion_id

        self.progreso.emit(100, "¡Análisis completado!")
        self.completado.emit(sesion_data, comentarios)

    def _run_multiples(self):
        """Análisis de todas las fuentes configuradas."""
        todas_fuentes = self._fuentes_multiples or []
        todos_comentarios: list[dict] = []
        datos_por_fuente: list[dict] = []
        paso = 80 // max(len(todas_fuentes), 1)

        for idx, cfg in enumerate(todas_fuentes):
            fuente = cfg["fuente"]
            entrada = cfg["entrada"]
            self.progreso.emit(5 + idx * paso, f"Obteniendo comentarios de {fuente}...")
            try:
                raw = self._scrape(fuente, entrada)
            except Exception as e:
                logger.warning("Fallo en fuente %s: %s — continuando.", fuente, e)
                continue

            coms_raw = raw.get("comentarios", [])
            if not coms_raw:
                continue

            textos = [c["texto"] for c in coms_raw]
            nlp_results = sent_module.analyze_batch(textos)
            total_f = len(coms_raw)
            conteos_f = Counter(r["sentimiento"] for r in nlp_results)

            for com, nlp in zip(coms_raw, nlp_results):
                top_kw = ", ".join(w for w, _ in kw_module.extract_keywords([com["texto"]], top_n=5))
                todos_comentarios.append({
                    **com, **nlp,
                    "palabras_clave": top_kw,
                    "fecha_comentario": com.get("fecha", ""),
                    "_fuente": fuente,
                })

            datos_por_fuente.append({
                "nombre": fuente,
                "positivo": round((conteos_f.get("positive", 0) / total_f) * 100, 1),
                "negativo": round((conteos_f.get("negative", 0) / total_f) * 100, 1),
                "neutral": round((conteos_f.get("neutral", 0) / total_f) * 100, 1),
            })

        if not todos_comentarios:
            self.error.emit("No se obtuvieron comentarios de ninguna fuente.")
            return

        self.progreso.emit(85, "Guardando en Azure SQL...")
        total_global = len(todos_comentarios)
        conteos_global = Counter(c["sentimiento"] for c in todos_comentarios)
        pct_pos = round((conteos_global.get("positive", 0) / total_global) * 100, 1)
        pct_neg = round((conteos_global.get("negative", 0) / total_global) * 100, 1)
        pct_neu = round(100 - pct_pos - pct_neg, 1)

        sesion_data = {
            "fuente": "multiple",
            "url_fuente": "Múltiples fuentes",
            "titulo_contenido": "Análisis multi-fuente",
            "total_comentarios": total_global,
            "pct_positivo": pct_pos,
            "pct_negativo": pct_neg,
            "pct_neutral": pct_neu,
            "resumen_percepcion": sent_module.generate_summary(
                [{"sentimiento": c["sentimiento"],
                  "score_positivo": c.get("score_positivo", 0),
                  "score_negativo": c.get("score_negativo", 0),
                  "score_neutral": c.get("score_neutral", 0)}
                 for c in todos_comentarios]
            ),
            "keywords": kw_module.extract_keywords([c["texto"] for c in todos_comentarios]),
            "fecha_analisis": datetime.now(),
            "datos_por_fuente": datos_por_fuente,
        }

        sesion_id = self.db.guardar_sesion(sesion_data)
        self.db.guardar_comentarios(todos_comentarios, sesion_id)
        sesion_data["sesion_id"] = sesion_id

        self.progreso.emit(100, "¡Análisis completado!")
        self.completado.emit(sesion_data, todos_comentarios)

    def _scrape(self, fuente: str, entrada: str) -> dict:
        """Llama al scraper correspondiente."""
        if fuente == "YouTube":
            return youtube_scraper.obtener_comentarios(entrada)
        if fuente == "Facebook":
            return facebook_scraper.obtener_comentarios(entrada)
        if fuente == "Reddit":
            return reddit_scraper.obtener_comentarios(entrada)
        raise ValueError(f"Fuente desconocida: {fuente}")


# --------------------------------------------------------------------------
# Ventana principal
# --------------------------------------------------------------------------

class MainWindow(QMainWindow):
    """Ventana principal de la aplicación de análisis de sentimientos."""

    def __init__(self, db: DBManager):
        super().__init__()
        self.db = db
        self._sesion_actual: dict | None = None
        self._comentarios_actuales: list[dict] = []
        self._thread: QThread | None = None
        self._worker: AnalysisWorker | None = None
        self._pagina_actual = 0
        self._comentarios_filtrados: list[dict] = []
        self._ITEMS_POR_PAGINA = 50

        self.setWindowTitle("Social Sentiment Analyzer")
        self.setMinimumSize(1200, 800)
        self._aplicar_estilo_global()
        self._build_ui()

    # ------------------------------------------------------------------
    # Estilos
    # ------------------------------------------------------------------

    def _aplicar_estilo_global(self):
        self.setStyleSheet("""
            QMainWindow { background-color: #ECEFF1; }
            QWidget { font-family: 'Segoe UI', Arial, sans-serif; font-size: 10pt; }
            QTabWidget::pane { border: 1px solid #B0BEC5; border-radius: 4px; background: white; }
            QTabBar::tab {
                background: #CFD8DC; color: #37474F; padding: 8px 18px;
                border-top-left-radius: 4px; border-top-right-radius: 4px; margin-right: 2px;
            }
            QTabBar::tab:selected { background: white; color: #1565C0; font-weight: bold; }
            QLineEdit {
                border: 1px solid #B0BEC5; border-radius: 5px;
                padding: 6px; background: white;
            }
            QComboBox {
                border: 1px solid #B0BEC5; border-radius: 5px;
                padding: 5px; background: white;
            }
            QProgressBar {
                border: 1px solid #B0BEC5; border-radius: 5px;
                text-align: center; background: #ECEFF1;
            }
            QProgressBar::chunk { background: #1976D2; border-radius: 5px; }
        """)

    # ------------------------------------------------------------------
    # Construcción de la UI
    # ------------------------------------------------------------------

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QHBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        splitter = QSplitter(Qt.Horizontal)
        splitter.addWidget(self._build_panel_izquierdo())
        splitter.addWidget(self._build_panel_derecho())
        splitter.setSizes([280, 920])
        splitter.setHandleWidth(2)

        main_layout.addWidget(splitter)

    def _build_panel_izquierdo(self) -> QWidget:
        panel = QFrame()
        panel.setFixedWidth(300)
        panel.setStyleSheet("QFrame { background-color: #263238; }")
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(16, 20, 16, 20)
        layout.setSpacing(14)

        # Título
        titulo = QLabel("Social Sentiment\nAnalyzer")
        titulo.setFont(QFont("Segoe UI", 14, QFont.Bold))
        titulo.setStyleSheet("color: #ECEFF1;")
        titulo.setAlignment(Qt.AlignCenter)
        layout.addWidget(titulo)

        subtitulo = QLabel("Análisis de Redes Sociales\ncon Azure AI")
        subtitulo.setFont(QFont("Segoe UI", 8))
        subtitulo.setStyleSheet("color: #90A4AE;")
        subtitulo.setAlignment(Qt.AlignCenter)
        layout.addWidget(subtitulo)

        self._separador(layout)

        # --- Sección fuente de datos ---
        layout.addWidget(self._label_seccion("FUENTE DE DATOS"))

        self.combo_fuente = QComboBox()
        self.combo_fuente.addItems(["YouTube", "Facebook", "Reddit"])
        self.combo_fuente.setStyleSheet(
            "QComboBox { background: #37474F; color: #ECEFF1; border: 1px solid #546E7A; border-radius: 5px; padding: 5px; }"
        )
        layout.addWidget(self.combo_fuente)

        self.input_url = QLineEdit()
        self.input_url.setPlaceholderText("URL del video o término de búsqueda...")
        self.input_url.setStyleSheet(
            "QLineEdit { background: #37474F; color: #ECEFF1; border: 1px solid #546E7A; border-radius: 5px; padding: 6px; }"
            "QLineEdit::placeholder { color: #78909C; }"
        )
        layout.addWidget(self.input_url)

        self.btn_analizar = QPushButton("Analizar")
        self.btn_analizar.setStyleSheet(
            "QPushButton { background-color: #2E7D32; color: white; border-radius: 6px; "
            "padding: 10px; font-weight: bold; font-size: 11pt; }"
            "QPushButton:hover { background-color: #388E3C; }"
            "QPushButton:pressed { background-color: #1B5E20; }"
        )
        self.btn_analizar.clicked.connect(self._iniciar_analisis)
        layout.addWidget(self.btn_analizar)

        self.btn_analizar_todas = QPushButton("Analizar Todas las Fuentes")
        self.btn_analizar_todas.setStyleSheet(
            "QPushButton { background-color: #1565C0; color: white; border-radius: 6px; "
            "padding: 8px; font-weight: bold; }"
            "QPushButton:hover { background-color: #1976D2; }"
        )
        self.btn_analizar_todas.clicked.connect(self._iniciar_analisis_multifuente)
        layout.addWidget(self.btn_analizar_todas)

        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        self.progress_bar.setRange(0, 100)
        layout.addWidget(self.progress_bar)

        self.lbl_estado = QLabel("Listo")
        self.lbl_estado.setStyleSheet("color: #90A4AE; font-size: 9pt;")
        self.lbl_estado.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.lbl_estado)

        self._separador(layout)

        # --- Sección exportar ---
        layout.addWidget(self._label_seccion("EXPORTAR"))

        for texto, slot in [
            ("Exportar CSV", self._exportar_csv),
            ("Exportar Excel", self._exportar_excel),
            ("Exportar PDF", self._exportar_pdf),
        ]:
            btn = QPushButton(texto)
            btn.setStyleSheet(
                "QPushButton { background-color: #455A64; color: #ECEFF1; "
                "border-radius: 5px; padding: 7px; }"
                "QPushButton:hover { background-color: #546E7A; }"
            )
            btn.clicked.connect(slot)
            layout.addWidget(btn)

        self._separador(layout)

        # --- Sección historial ---
        layout.addWidget(self._label_seccion("HISTORIAL"))
        btn_historial = QPushButton("Ver Historial")
        btn_historial.setStyleSheet(
            "QPushButton { background-color: #6A1B9A; color: white; "
            "border-radius: 5px; padding: 7px; font-weight: bold; }"
            "QPushButton:hover { background-color: #7B1FA2; }"
        )
        btn_historial.clicked.connect(self._ver_historial)
        layout.addWidget(btn_historial)

        layout.addStretch()
        return panel

    def _build_panel_derecho(self) -> QWidget:
        panel = QWidget()
        panel.setStyleSheet("background-color: #F5F5F5;")
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(8, 8, 8, 8)

        self.tabs = QTabWidget()
        self.tabs.addTab(self._tab_dashboard(), "Dashboard")
        self.tabs.addTab(self._tab_wordcloud(), "Wordcloud")
        self.tabs.addTab(self._tab_comentarios(), "Comentarios")
        self.tabs.addTab(self._tab_comparativa(), "Comparativa")

        layout.addWidget(self.tabs)
        return panel

    # ------------------------------------------------------------------
    # Tabs
    # ------------------------------------------------------------------

    def _tab_dashboard(self) -> QWidget:
        self.dashboard = DashboardWidget()
        return self.dashboard

    def _tab_wordcloud(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(8, 8, 8, 8)

        # Canvas wordcloud
        fig_wc = wordcloud_gen.generate_wordcloud({})
        self.canvas_wc = FigureCanvas(fig_wc)
        self.canvas_wc.setMinimumHeight(300)
        layout.addWidget(self.canvas_wc)

        # Lista de keywords
        layout.addWidget(QLabel("Top 20 palabras clave:"))
        self.lista_kw = QListWidget()
        self.lista_kw.setMaximumHeight(200)
        self.lista_kw.setStyleSheet(
            "QListWidget { background: white; border: 1px solid #B0BEC5; border-radius: 4px; }"
        )
        layout.addWidget(self.lista_kw)
        return tab

    def _tab_comentarios(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(8, 8, 8, 8)

        # Filtros
        filtros_layout = QHBoxLayout()
        self.combo_filtro_sent = QComboBox()
        self.combo_filtro_sent.addItems(["Todos", "positive", "negative", "neutral", "mixed"])
        self.combo_filtro_sent.currentTextChanged.connect(self._aplicar_filtros)

        self.input_busqueda = QLineEdit()
        self.input_busqueda.setPlaceholderText("Buscar en comentarios...")
        self.input_busqueda.textChanged.connect(self._aplicar_filtros)

        filtros_layout.addWidget(QLabel("Sentimiento:"))
        filtros_layout.addWidget(self.combo_filtro_sent)
        filtros_layout.addSpacing(10)
        filtros_layout.addWidget(QLabel("Buscar:"))
        filtros_layout.addWidget(self.input_busqueda, stretch=1)
        layout.addLayout(filtros_layout)

        # Tabla
        self.tabla_comentarios = QTableWidget()
        self.tabla_comentarios.setColumnCount(6)
        self.tabla_comentarios.setHorizontalHeaderLabels([
            "Autor", "Texto", "Sentimiento", "Score +", "Score -", "Fecha",
        ])
        self.tabla_comentarios.setEditTriggers(QTableWidget.NoEditTriggers)
        self.tabla_comentarios.setSelectionBehavior(QTableWidget.SelectRows)
        self.tabla_comentarios.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.tabla_comentarios.setAlternatingRowColors(True)
        self.tabla_comentarios.setStyleSheet(
            "QHeaderView::section { background-color: #37474F; color: white; font-weight: bold; }"
        )
        layout.addWidget(self.tabla_comentarios)

        # Paginación
        pag_layout = QHBoxLayout()
        self.btn_pag_anterior = QPushButton("← Anterior")
        self.btn_pag_siguiente = QPushButton("Siguiente →")
        self.lbl_paginacion = QLabel("Página 1")
        self.lbl_paginacion.setAlignment(Qt.AlignCenter)
        self.btn_pag_anterior.clicked.connect(self._pagina_anterior)
        self.btn_pag_siguiente.clicked.connect(self._pagina_siguiente)
        pag_layout.addWidget(self.btn_pag_anterior)
        pag_layout.addWidget(self.lbl_paginacion, stretch=1)
        pag_layout.addWidget(self.btn_pag_siguiente)
        layout.addLayout(pag_layout)

        return tab

    def _tab_comparativa(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(8, 8, 8, 8)

        fig_comp = charts.sentiment_comparison_chart([])
        self.canvas_comp = FigureCanvas(fig_comp)
        self.canvas_comp.setMinimumHeight(300)
        layout.addWidget(self.canvas_comp)

        self.tabla_comparativa = QTableWidget()
        self.tabla_comparativa.setColumnCount(4)
        self.tabla_comparativa.setHorizontalHeaderLabels(["Fuente", "% Positivo", "% Negativo", "% Neutral"])
        self.tabla_comparativa.setStyleSheet(
            "QHeaderView::section { background-color: #37474F; color: white; font-weight: bold; }"
        )
        layout.addWidget(self.tabla_comparativa)
        return tab

    # ------------------------------------------------------------------
    # Helpers de UI
    # ------------------------------------------------------------------

    def _separador(self, layout: QVBoxLayout):
        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        line.setStyleSheet("color: #37474F;")
        layout.addWidget(line)

    def _label_seccion(self, texto: str) -> QLabel:
        lbl = QLabel(texto)
        lbl.setFont(QFont("Segoe UI", 8, QFont.Bold))
        lbl.setStyleSheet("color: #78909C; letter-spacing: 1px;")
        return lbl

    # ------------------------------------------------------------------
    # Análisis
    # ------------------------------------------------------------------

    def _iniciar_analisis(self):
        fuente = self.combo_fuente.currentText()
        entrada = self.input_url.text().strip()
        if not entrada:
            QMessageBox.warning(self, "Campo vacío", "Ingresa una URL o término de búsqueda.")
            return
        self._lanzar_worker(fuente, entrada)

    def _iniciar_analisis_multifuente(self):
        entrada = self.input_url.text().strip()
        if not entrada:
            QMessageBox.warning(self, "Campo vacío", "Ingresa un término de búsqueda común para todas las fuentes.")
            return
        fuentes_cfg = [
            {"fuente": "YouTube", "entrada": entrada},
            {"fuente": "Facebook", "entrada": entrada},
            {"fuente": "Reddit", "entrada": entrada},
        ]
        self._lanzar_worker("multiple", entrada, fuentes_multiples=fuentes_cfg)

    def _lanzar_worker(self, fuente: str, entrada: str, fuentes_multiples=None):
        if self._thread and self._thread.isRunning():
            QMessageBox.information(self, "En progreso", "Hay un análisis en curso. Espera a que termine.")
            return

        self.btn_analizar.setEnabled(False)
        self.btn_analizar_todas.setEnabled(False)
        self.progress_bar.setVisible(True)
        self.progress_bar.setValue(0)
        self.lbl_estado.setText("Iniciando análisis...")

        self._thread = QThread()
        self._worker = AnalysisWorker(fuente, entrada, self.db)
        if fuentes_multiples:
            self._worker.set_fuentes_multiples(fuentes_multiples)

        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.run)
        self._worker.progreso.connect(self._on_progreso)
        self._worker.completado.connect(self._on_completado)
        self._worker.error.connect(self._on_error)
        self._worker.completado.connect(self._thread.quit)
        self._worker.error.connect(self._thread.quit)
        self._thread.finished.connect(self._on_thread_terminado)
        self._thread.start()

    def _on_progreso(self, pct: int, mensaje: str):
        self.progress_bar.setValue(pct)
        self.lbl_estado.setText(mensaje)

    def _on_completado(self, sesion_data: dict, comentarios: list[dict]):
        self._sesion_actual = sesion_data
        self._comentarios_actuales = comentarios

        # Dashboard
        self.dashboard.update_data(sesion_data, comentarios)

        # Wordcloud
        keywords = sesion_data.get("keywords", [])
        kw_dict = kw_module.keywords_como_dict(keywords)
        fig_wc = wordcloud_gen.generate_wordcloud(kw_dict)
        self.canvas_wc.figure = fig_wc
        self.canvas_wc.draw()

        self.lista_kw.clear()
        for palabra, freq in keywords[:20]:
            item = QListWidgetItem(f"  {palabra}  —  {freq}")
            self.lista_kw.addItem(item)

        # Tabla de comentarios
        self._comentarios_filtrados = comentarios
        self._pagina_actual = 0
        self._renderizar_tabla()

        # Comparativa (si es multi-fuente)
        datos_por_fuente = sesion_data.get("datos_por_fuente", [])
        if datos_por_fuente:
            fig_comp = charts.sentiment_comparison_chart(datos_por_fuente)
            self.canvas_comp.figure = fig_comp
            self.canvas_comp.draw()
            self._llenar_tabla_comparativa(datos_por_fuente)
            self.tabs.setCurrentIndex(3)
        else:
            self.tabs.setCurrentIndex(0)

        self.lbl_estado.setText(
            f"Completado: {sesion_data['total_comentarios']} comentarios analizados."
        )

    def _on_error(self, mensaje: str):
        QMessageBox.critical(
            self, "Error en el análisis",
            f"Ocurrió un error durante el análisis:\n\n{mensaje}"
        )
        self.lbl_estado.setText("Error. Revisa los datos e intenta nuevamente.")

    def _on_thread_terminado(self):
        self.btn_analizar.setEnabled(True)
        self.btn_analizar_todas.setEnabled(True)
        self.progress_bar.setVisible(False)

    # ------------------------------------------------------------------
    # Tabla de comentarios
    # ------------------------------------------------------------------

    _COLOR_SENTIMIENTO = {
        "positive": QColor("#C8E6C9"),
        "negative": QColor("#FFCDD2"),
        "neutral":  QColor("#ECEFF1"),
        "mixed":    QColor("#FFF9C4"),
    }

    def _aplicar_filtros(self):
        filtro_sent = self.combo_filtro_sent.currentText()
        busqueda = self.input_busqueda.text().lower()

        self._comentarios_filtrados = [
            c for c in self._comentarios_actuales
            if (filtro_sent == "Todos" or c.get("sentimiento") == filtro_sent)
            and (not busqueda or busqueda in c.get("texto", "").lower())
        ]
        self._pagina_actual = 0
        self._renderizar_tabla()

    def _renderizar_tabla(self):
        inicio = self._pagina_actual * self._ITEMS_POR_PAGINA
        fin = inicio + self._ITEMS_POR_PAGINA
        pagina = self._comentarios_filtrados[inicio:fin]
        total_paginas = max(1, (len(self._comentarios_filtrados) - 1) // self._ITEMS_POR_PAGINA + 1)

        self.tabla_comentarios.setRowCount(len(pagina))
        for fila_idx, com in enumerate(pagina):
            sent = com.get("sentimiento", "neutral")
            valores = [
                com.get("autor", ""),
                com.get("texto", ""),
                sent,
                f"{com.get('score_positivo', 0):.2f}",
                f"{com.get('score_negativo', 0):.2f}",
                com.get("fecha_comentario", "")[:16],
            ]
            color = self._COLOR_SENTIMIENTO.get(sent, QColor("#FFFFFF"))
            for col_idx, valor in enumerate(valores):
                item = QTableWidgetItem(valor)
                item.setBackground(color)
                if col_idx != 1:
                    item.setTextAlignment(Qt.AlignCenter)
                self.tabla_comentarios.setItem(fila_idx, col_idx, item)

        self.tabla_comentarios.resizeRowsToContents()
        self.lbl_paginacion.setText(
            f"Página {self._pagina_actual + 1} de {total_paginas} "
            f"({len(self._comentarios_filtrados)} comentarios)"
        )
        self.btn_pag_anterior.setEnabled(self._pagina_actual > 0)
        self.btn_pag_siguiente.setEnabled(fin < len(self._comentarios_filtrados))

    def _pagina_anterior(self):
        if self._pagina_actual > 0:
            self._pagina_actual -= 1
            self._renderizar_tabla()

    def _pagina_siguiente(self):
        if (self._pagina_actual + 1) * self._ITEMS_POR_PAGINA < len(self._comentarios_filtrados):
            self._pagina_actual += 1
            self._renderizar_tabla()

    # ------------------------------------------------------------------
    # Comparativa
    # ------------------------------------------------------------------

    def _llenar_tabla_comparativa(self, datos: list[dict]):
        self.tabla_comparativa.setRowCount(len(datos))
        for i, d in enumerate(datos):
            for j, val in enumerate([d["nombre"], f"{d['positivo']}%", f"{d['negativo']}%", f"{d['neutral']}%"]):
                item = QTableWidgetItem(val)
                item.setTextAlignment(Qt.AlignCenter)
                self.tabla_comparativa.setItem(i, j, item)

    # ------------------------------------------------------------------
    # Exportaciones
    # ------------------------------------------------------------------

    def _verificar_datos(self) -> bool:
        if not self._sesion_actual or not self._comentarios_actuales:
            QMessageBox.warning(self, "Sin datos", "Realiza un análisis primero.")
            return False
        return True

    def _exportar_csv(self):
        if not self._verificar_datos():
            return
        ruta, _ = QFileDialog.getSaveFileName(self, "Guardar CSV", "comentarios.csv", "CSV (*.csv)")
        if ruta:
            try:
                exporter.export_csv(self._comentarios_actuales, ruta)
                QMessageBox.information(self, "Éxito", f"CSV exportado:\n{ruta}")
            except Exception as e:
                QMessageBox.critical(self, "Error", f"No se pudo exportar el CSV:\n{e}")

    def _exportar_excel(self):
        if not self._verificar_datos():
            return
        ruta, _ = QFileDialog.getSaveFileName(self, "Guardar Excel", "analisis.xlsx", "Excel (*.xlsx)")
        if ruta:
            try:
                fig_pastel = charts.pie_chart(
                    self._sesion_actual.get("pct_positivo", 0),
                    self._sesion_actual.get("pct_negativo", 0),
                    self._sesion_actual.get("pct_neutral", 0),
                )
                exporter.export_excel(self._sesion_actual, self._comentarios_actuales, ruta, fig_pastel)
                QMessageBox.information(self, "Éxito", f"Excel exportado:\n{ruta}")
            except Exception as e:
                QMessageBox.critical(self, "Error", f"No se pudo exportar Excel:\n{e}")

    def _exportar_pdf(self):
        if not self._verificar_datos():
            return
        ruta, _ = QFileDialog.getSaveFileName(self, "Guardar PDF", "analisis.pdf", "PDF (*.pdf)")
        if ruta:
            try:
                ses = self._sesion_actual
                charts_dict = {
                    "pastel": charts.pie_chart(ses.get("pct_positivo", 0), ses.get("pct_negativo", 0), ses.get("pct_neutral", 0)),
                    "barras": charts.bar_chart(ses.get("pct_positivo", 0), ses.get("pct_negativo", 0), ses.get("pct_neutral", 0), total=ses.get("total_comentarios", 0)),
                    "wordcloud": wordcloud_gen.generate_wordcloud(kw_module.keywords_como_dict(ses.get("keywords", []))),
                }
                exporter.export_pdf(ses, self._comentarios_actuales, charts_dict, ruta)
                QMessageBox.information(self, "Éxito", f"PDF exportado:\n{ruta}")
            except Exception as e:
                QMessageBox.critical(self, "Error", f"No se pudo exportar el PDF:\n{e}")

    # ------------------------------------------------------------------
    # Historial
    # ------------------------------------------------------------------

    def _ver_historial(self):
        dialogo = HistoryDialog(self.db, parent=self)
        dialogo.sesion_seleccionada.connect(self._cargar_sesion_historica)
        dialogo.exec_()

    def _cargar_sesion_historica(self, sesion_id: int):
        try:
            comentarios = self.db.obtener_comentarios_sesion(sesion_id)
            historial = self.db.obtener_historial()
            sesion_data = next((s for s in historial if s["id"] == sesion_id), {})

            if not sesion_data:
                QMessageBox.warning(self, "No encontrado", "No se encontró la sesión en el historial.")
                return

            total = len(comentarios)
            from collections import Counter
            conteos = Counter(c.get("sentimiento", "neutral") for c in comentarios)
            sesion_data["pct_positivo"] = round((conteos.get("positive", 0) / max(total, 1)) * 100, 1)
            sesion_data["pct_negativo"] = round((conteos.get("negative", 0) / max(total, 1)) * 100, 1)
            sesion_data["pct_neutral"]  = round((conteos.get("neutral",  0) / max(total, 1)) * 100, 1)
            sesion_data["keywords"] = kw_module.extract_keywords([c.get("texto", "") for c in comentarios])

            self._on_completado(sesion_data, comentarios)
        except Exception as e:
            QMessageBox.critical(self, "Error", f"No se pudo cargar la sesión:\n{e}")
