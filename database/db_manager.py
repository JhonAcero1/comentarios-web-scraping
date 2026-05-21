"""
Gestión de la conexión y operaciones CRUD contra Azure SQL Database.
"""
import logging
from typing import Any

import pyodbc

from config import settings
from database.models import SQL_CREATE_SESIONES, SQL_CREATE_COMENTARIOS

logger = logging.getLogger(__name__)


class DBManager:
    """Administra la conexión y las operaciones sobre Azure SQL."""

    def __init__(self):
        self._conn_str = settings.SQL_CONNECTION_STRING
        self._connection: pyodbc.Connection | None = None

    # ------------------------------------------------------------------
    # Conexión
    # ------------------------------------------------------------------

    def _get_connection(self) -> pyodbc.Connection:
        """Retorna una conexión activa, reconectando si es necesario."""
        try:
            if self._connection is None:
                self._connection = pyodbc.connect(self._conn_str, autocommit=False)
                logger.info("Conexión a Azure SQL establecida.")
            else:
                # Verificar que la conexión sigue viva
                self._connection.execute("SELECT 1")
        except pyodbc.Error:
            logger.warning("Reconectando a Azure SQL...")
            self._connection = pyodbc.connect(self._conn_str, autocommit=False)
        return self._connection

    def close(self):
        """Cierra la conexión a la base de datos."""
        if self._connection:
            self._connection.close()
            self._connection = None
            logger.info("Conexión a Azure SQL cerrada.")

    # ------------------------------------------------------------------
    # Inicialización de esquema
    # ------------------------------------------------------------------

    def init_database(self):
        """Crea las tablas si no existen."""
        conn = self._get_connection()
        cursor = conn.cursor()
        try:
            cursor.execute(SQL_CREATE_SESIONES)
            cursor.execute(SQL_CREATE_COMENTARIOS)
            conn.commit()
            logger.info("Tablas verificadas/creadas correctamente.")
        except pyodbc.Error as e:
            conn.rollback()
            logger.error("Error al inicializar la base de datos: %s", e)
            raise
        finally:
            cursor.close()

    # ------------------------------------------------------------------
    # Sesiones
    # ------------------------------------------------------------------

    def guardar_sesion(self, datos: dict[str, Any]) -> int:
        """
        Inserta una sesión de análisis y retorna su ID generado.

        datos debe contener:
            fuente, url_fuente, titulo_contenido, total_comentarios,
            pct_positivo, pct_negativo, pct_neutral, resumen_percepcion
        """
        sql = """
            INSERT INTO analisis_sesiones
                (fuente, url_fuente, titulo_contenido, total_comentarios,
                 pct_positivo, pct_negativo, pct_neutral, resumen_percepcion)
            OUTPUT INSERTED.id
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        try:
            cursor.execute(sql, (
                datos["fuente"],
                datos["url_fuente"],
                datos["titulo_contenido"],
                datos.get("total_comentarios", 0),
                datos.get("pct_positivo", 0.0),
                datos.get("pct_negativo", 0.0),
                datos.get("pct_neutral", 0.0),
                datos.get("resumen_percepcion", ""),
            ))
            sesion_id: int = cursor.fetchone()[0]
            conn.commit()
            logger.info("Sesión guardada con ID=%d", sesion_id)
            return sesion_id
        except pyodbc.Error as e:
            conn.rollback()
            logger.error("Error al guardar sesión: %s", e)
            raise
        finally:
            cursor.close()

    def obtener_historial(self) -> list[dict]:
        """Retorna todas las sesiones de análisis ordenadas por fecha desc."""
        sql = """
            SELECT id, fuente, url_fuente, titulo_contenido,
                   fecha_analisis, total_comentarios,
                   pct_positivo, pct_negativo, pct_neutral
            FROM analisis_sesiones
            ORDER BY fecha_analisis DESC
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        try:
            cursor.execute(sql)
            columnas = [col[0] for col in cursor.description]
            return [dict(zip(columnas, row)) for row in cursor.fetchall()]
        except pyodbc.Error as e:
            logger.error("Error al obtener historial: %s", e)
            return []
        finally:
            cursor.close()

    # ------------------------------------------------------------------
    # Comentarios
    # ------------------------------------------------------------------

    def guardar_comentarios(self, comentarios: list[dict], sesion_id: int):
        """Inserta en lote los comentarios asociados a una sesión."""
        sql = """
            INSERT INTO comentarios
                (sesion_id, autor, texto, sentimiento,
                 score_positivo, score_negativo, score_neutral,
                 fecha_comentario, palabras_clave)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        try:
            filas = [
                (
                    sesion_id,
                    c.get("autor", "Desconocido"),
                    c.get("texto", ""),
                    c.get("sentimiento", "neutral"),
                    c.get("score_positivo", 0.0),
                    c.get("score_negativo", 0.0),
                    c.get("score_neutral", 0.0),
                    c.get("fecha_comentario", ""),
                    c.get("palabras_clave", ""),
                )
                for c in comentarios
            ]
            cursor.executemany(sql, filas)
            conn.commit()
            logger.info("%d comentarios guardados para sesión %d.", len(filas), sesion_id)
        except pyodbc.Error as e:
            conn.rollback()
            logger.error("Error al guardar comentarios: %s", e)
            raise
        finally:
            cursor.close()

    def obtener_comentarios_sesion(self, sesion_id: int) -> list[dict]:
        """Retorna todos los comentarios de una sesión específica."""
        sql = """
            SELECT autor, texto, sentimiento,
                   score_positivo, score_negativo, score_neutral,
                   fecha_comentario, palabras_clave
            FROM comentarios
            WHERE sesion_id = ?
            ORDER BY id
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        try:
            cursor.execute(sql, (sesion_id,))
            columnas = [col[0] for col in cursor.description]
            return [dict(zip(columnas, row)) for row in cursor.fetchall()]
        except pyodbc.Error as e:
            logger.error("Error al obtener comentarios de sesión %d: %s", sesion_id, e)
            return []
        finally:
            cursor.close()
