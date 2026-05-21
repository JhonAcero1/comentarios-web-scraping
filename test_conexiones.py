"""
Script de verificación de conectividad con Azure Language Service y Azure SQL.
Ejecutar con: python test_conexiones.py
"""
import sys
import logging

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)

VERDE  = "\033[92m"
ROJO   = "\033[91m"
AMARILLO = "\033[93m"
RESET  = "\033[0m"

def ok(msg):    print(f"  {VERDE}[OK]   {msg}{RESET}")
def fallo(msg): print(f"  {ROJO}[FAIL] {msg}{RESET}")
def info(msg):  print(f"  {AMARILLO}[INFO] {msg}{RESET}")


# ──────────────────────────────────────────────
# 1. Carga de configuración
# ──────────────────────────────────────────────
print("\n[1] Verificando variables de entorno...")
try:
    from config import settings
    ok(f"AZURE_LANGUAGE_ENDPOINT : {settings.AZURE_LANGUAGE_ENDPOINT}")
    ok(f"AZURE_SQL_SERVER        : {settings.AZURE_SQL_SERVER}")
    ok(f"AZURE_SQL_DATABASE      : {settings.AZURE_SQL_DATABASE}")
    ok(f"YOUTUBE_API_KEY         : {settings.YOUTUBE_API_KEY[:10]}...")
except EnvironmentError as e:
    fallo(f"Variables faltantes:\n    {e}")
    sys.exit(1)


# ──────────────────────────────────────────────
# 2. Azure Language Service
# ──────────────────────────────────────────────
print("\n[2] Probando Azure Language Service (análisis de sentimientos)...")
try:
    from azure.ai.textanalytics import TextAnalyticsClient
    from azure.core.credentials import AzureKeyCredential
    from azure.core.exceptions import HttpResponseError

    cliente = TextAnalyticsClient(
        endpoint=settings.AZURE_LANGUAGE_ENDPOINT,
        credential=AzureKeyCredential(settings.AZURE_LANGUAGE_KEY),
    )
    documentos = [
        {"id": "1", "language": "es", "text": "Este servicio es excelente, muy buena experiencia."},
        {"id": "2", "language": "es", "text": "Muy malo, pésimo servicio, no lo recomiendo."},
        {"id": "3", "language": "es", "text": "El producto llegó a tiempo, sin novedades."},
    ]
    resultados = cliente.analyze_sentiment(documents=documentos)

    etiquetas = {"positive": "positivo", "negative": "negativo", "neutral": "neutral", "mixed": "mixto"}
    for doc in resultados:
        if doc.is_error:
            fallo(f"  Doc {doc.id}: {doc.error}")
        else:
            s = doc.confidence_scores
            sentimiento = etiquetas.get(doc.sentiment, doc.sentiment)
            ok(
                f'  Doc {doc.id}: {sentimiento:10s} '
                f'(pos={s.positive:.2f} / neg={s.negative:.2f} / neu={s.neutral:.2f})'
            )
    ok("Azure Language Service responde correctamente.")

except HttpResponseError as e:
    fallo(f"Error HTTP de Azure Language: {e.status_code} — {e.message}")
except Exception as e:
    fallo(f"Error inesperado con Azure Language Service: {e}")


# ──────────────────────────────────────────────
# 3. Azure SQL Database
# ──────────────────────────────────────────────
print("\n[3] Probando Azure SQL Database...")
try:
    import pyodbc

    conn = pyodbc.connect(settings.SQL_CONNECTION_STRING, timeout=15)
    cursor = conn.cursor()

    # Verificar versión del servidor
    cursor.execute("SELECT @@VERSION")
    version = cursor.fetchone()[0].split("\n")[0].strip()
    ok(f"Conectado a: {version[:80]}")

    # Verificar/crear tablas
    from database.db_manager import DBManager
    db = DBManager()
    db.init_database()
    ok("Tablas 'analisis_sesiones' y 'comentarios' verificadas/creadas.")

    # Contar registros existentes
    cursor.execute("SELECT COUNT(*) FROM analisis_sesiones")
    n_sesiones = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM comentarios")
    n_comentarios = cursor.fetchone()[0]
    ok(f"Registros en BD: {n_sesiones} sesiones, {n_comentarios} comentarios.")

    cursor.close()
    conn.close()
    db.close()

except pyodbc.Error as e:
    fallo(f"Error de conexión a Azure SQL: {e}")
    info("Verifica AZURE_SQL_SERVER, AZURE_SQL_USERNAME, AZURE_SQL_PASSWORD en .env")
    info("y que el firewall de Azure SQL permita tu IP actual.")
except Exception as e:
    fallo(f"Error inesperado con Azure SQL: {e}")


# ──────────────────────────────────────────────
# 4. YouTube API
# ──────────────────────────────────────────────
print("\n[4] Probando YouTube Data API v3...")
try:
    from googleapiclient.discovery import build
    from googleapiclient.errors import HttpError

    yt = build("youtube", "v3", developerKey=settings.YOUTUBE_API_KEY)
    resp = yt.videos().list(part="snippet", id="dQw4w9WgXcQ").execute()
    titulo = resp["items"][0]["snippet"]["title"] if resp.get("items") else "N/A"
    ok(f"API responde correctamente. Título de prueba: '{titulo}'")

except HttpError as e:
    fallo(f"Error HTTP de YouTube API: {e.status_code} — {e.reason}")
except Exception as e:
    fallo(f"Error con YouTube API: {e}")


# ──────────────────────────────────────────────
# 5. Reddit (Selenium / ChromeDriver)
# ──────────────────────────────────────────────
print("\n[5] Probando Selenium (Reddit usa ChromeDriver)...")
try:
    from selenium import webdriver
    from selenium.webdriver.chrome.options import Options

    opciones = Options()
    opciones.add_argument("--headless=new")
    opciones.add_argument("--disable-gpu")
    opciones.add_experimental_option("excludeSwitches", ["enable-logging"])

    driver = webdriver.Chrome(options=opciones)
    driver.get("https://old.reddit.com/r/test/")
    titulo = driver.title
    driver.quit()
    ok(f"ChromeDriver responde correctamente. Título obtenido: '{titulo[:60]}'")

except Exception as e:
    fallo(f"Error con Selenium/ChromeDriver: {e}")
    info("Asegúrate de tener Google Chrome y chromedriver disponibles en el PATH.")


# ──────────────────────────────────────────────
# Resumen
# ──────────────────────────────────────────────
print(f"\n{'-'*55}")
print("Test de conexiones finalizado.")
print(f"{'-'*55}\n")
