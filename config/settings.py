"""
Configuración central: carga variables de entorno desde .env
y expone constantes tipadas para el resto de la aplicación.
"""
import os
import logging
from pathlib import Path
from dotenv import load_dotenv

# Cargar .env desde la raíz del proyecto
_BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(_BASE_DIR / ".env")

logger = logging.getLogger(__name__)


def _require(var: str) -> str:
    """Retorna el valor de una variable de entorno crítica o lanza error."""
    value = os.getenv(var)
    if not value:
        raise EnvironmentError(
            f"Variable de entorno requerida no configurada: '{var}'\n"
            f"Copia .env.example a .env y completa el valor de {var}."
        )
    return value


def _optional(var: str, default: str = "") -> str:
    """Retorna el valor de una variable opcional o el valor por defecto."""
    return os.getenv(var, default)


# --- Azure Language Service ---
AZURE_LANGUAGE_ENDPOINT: str = _require("AZURE_LANGUAGE_ENDPOINT")
AZURE_LANGUAGE_KEY: str = _require("AZURE_LANGUAGE_KEY")

# --- Azure SQL Database ---
AZURE_SQL_SERVER: str = _require("AZURE_SQL_SERVER")
AZURE_SQL_DATABASE: str = _require("AZURE_SQL_DATABASE")
AZURE_SQL_USERNAME: str = _require("AZURE_SQL_USERNAME")
AZURE_SQL_PASSWORD: str = _require("AZURE_SQL_PASSWORD")
AZURE_SQL_DRIVER: str = _optional("AZURE_SQL_DRIVER", "ODBC Driver 18 for SQL Server")

# --- APIs de redes sociales ---
YOUTUBE_API_KEY: str = _require("YOUTUBE_API_KEY")
# Facebook y Reddit usan Selenium — no requieren token
FACEBOOK_URL: str = _optional("FACEBOOK_URL", "")

def _odbc_escape(value: str) -> str:
    """Envuelve en llaves si el valor contiene ; { } (requerido por ODBC)."""
    if any(c in value for c in (";", "{", "}")):
        return "{" + value.replace("}", "}}") + "}"
    return value


# --- Cadena de conexión SQL Server ---
SQL_CONNECTION_STRING: str = (
    f"DRIVER={{{AZURE_SQL_DRIVER}}};"
    f"SERVER={AZURE_SQL_SERVER};"
    f"DATABASE={AZURE_SQL_DATABASE};"
    f"UID={_odbc_escape(AZURE_SQL_USERNAME)};"
    f"PWD={_odbc_escape(AZURE_SQL_PASSWORD)};"
    "Encrypt=yes;TrustServerCertificate=no;Connection Timeout=30;"
)

logger.debug("Configuración cargada correctamente desde .env")
