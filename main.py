"""
Punto de entrada de la aplicación Social Sentiment Analyzer.
Inicializa logging, verifica la configuración, conecta a la BD y lanza la GUI.
"""
import logging
import sys

# Configurar logging antes de importar módulos propios
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("app.log", encoding="utf-8"),
    ],
)
logger = logging.getLogger(__name__)


def main():
    logger.info("Iniciando Social Sentiment Analyzer...")

    # Verificar configuración (lanza EnvironmentError si falta algo crítico)
    try:
        from config import settings  # noqa: F401
    except EnvironmentError as e:
        print(f"\n[ERROR DE CONFIGURACIÓN]\n{e}\n")
        sys.exit(1)

    # Inicializar PyQt5 antes que cualquier canvas matplotlib
    from PyQt5.QtWidgets import QApplication
    from PyQt5.QtCore import Qt
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
    app = QApplication(sys.argv)
    app.setApplicationName("Social Sentiment Analyzer")

    # Conectar a la base de datos e inicializar tablas
    from database.db_manager import DBManager
    from PyQt5.QtWidgets import QMessageBox
    db = DBManager()
    try:
        db.init_database()
        logger.info("Base de datos inicializada correctamente.")
    except Exception as e:
        logger.error("No se pudo conectar a Azure SQL: %s", e)
        # Advertencia no bloqueante: la GUI arranca igual, el historial y
        # el guardado no estarán disponibles hasta resolver la conexión.
        QMessageBox.warning(
            None,
            "Advertencia — Base de datos",
            f"No se pudo conectar a Azure SQL Database.\n\n"
            f"La aplicación iniciará en modo sin persistencia:\n"
            f"el análisis funcionará pero no se guardará el historial.\n\n"
            f"Driver disponible: verifica AZURE_SQL_DRIVER en .env\n"
            f"Detalle: {e}",
        )

    # Lanzar ventana principal
    from gui.app import MainWindow
    ventana = MainWindow(db)
    ventana.show()
    logger.info("GUI iniciada correctamente.")

    codigo_salida = app.exec_()
    db.close()
    logger.info("Aplicación cerrada (código %d).", codigo_salida)
    sys.exit(codigo_salida)


if __name__ == "__main__":
    main()
