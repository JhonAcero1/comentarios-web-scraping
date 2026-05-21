"""
Scraper para Reddit usando Selenium WebDriver.
Usa un perfil de Chrome persistente (browser_profile/) compartido con el scraper
de Facebook para mantener sesiones iniciadas.
Navega a old.reddit.com para mayor estabilidad del DOM.
"""
import logging
import time
from pathlib import Path
from typing import Any

from selenium import webdriver
from selenium.common.exceptions import NoSuchElementException, TimeoutException, WebDriverException
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

logger = logging.getLogger(__name__)

_TIMEOUT_CARGA = 15
_MAX_COMENTARIOS = 200
_MAX_RONDAS_EXPANDIR = 3
_ESPERA_LOGIN_SEG = 120
_POLL_LOGIN_SEG = 3

# Mismo directorio de perfil que Facebook para compartir sesión de Chrome
_PROFILE_DIR = str(Path(__file__).resolve().parent.parent / "browser_profile")


def _normalizar_url(url: str) -> str:
    """Convierte URL de reddit.com a old.reddit.com para DOM más estable."""
    url = url.strip()
    if "reddit.com" in url and "old.reddit.com" not in url:
        url = url.replace("www.reddit.com", "old.reddit.com")
        if "old.reddit.com" not in url:
            url = url.replace("reddit.com", "old.reddit.com")
    return url


def _crear_driver() -> webdriver.Chrome:
    """Configura ChromeDriver con perfil persistente para mantener sesiones."""
    opciones = Options()
    opciones.add_argument("--start-maximized")
    opciones.add_argument("--disable-notifications")
    opciones.add_argument("--lang=es-419")
    opciones.add_argument("--no-first-run")
    opciones.add_argument("--no-default-browser-check")
    opciones.add_argument(f"--user-data-dir={_PROFILE_DIR}")
    opciones.add_experimental_option("excludeSwitches", ["enable-logging"])
    opciones.add_experimental_option("useAutomationExtension", False)
    opciones.add_argument("--disable-blink-features=AutomationControlled")

    try:
        driver = webdriver.Chrome(options=opciones)
        driver.execute_script(
            "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"
        )
        return driver
    except WebDriverException as e:
        raise RuntimeError(
            "No se pudo iniciar ChromeDriver. Asegúrate de tener Google Chrome "
            f"instalado y chromedriver en el PATH.\nDetalle: {e}"
        ) from e


def _detectar_login_requerido(driver: webdriver.Chrome) -> bool:
    """Retorna True si Reddit está mostrando pantalla de login o bloqueo."""
    url = driver.current_url
    if "reddit.com/login" in url or "reddit.com/register" in url:
        return True
    try:
        cuerpo = driver.find_element(By.TAG_NAME, "body").text.lower()
        indicadores = ("log in to reddit", "inicia sesión", "sign in", "create account")
        if any(ind in cuerpo for ind in indicadores):
            # Verificar que no sea solo el encabezado de la página
            if "comentario" not in cuerpo and "comment" not in cuerpo and len(cuerpo) < 500:
                return True
    except NoSuchElementException:
        pass
    return False


def _esperar_login(driver: webdriver.Chrome) -> bool:
    """Espera hasta _ESPERA_LOGIN_SEG segundos a que el usuario inicie sesión."""
    logger.info(
        "Sesión de Reddit no encontrada. El navegador está abierto — "
        "inicia sesión manualmente. Esperando hasta %d segundos...",
        _ESPERA_LOGIN_SEG,
    )
    for _ in range(_ESPERA_LOGIN_SEG // _POLL_LOGIN_SEG):
        time.sleep(_POLL_LOGIN_SEG)
        if not _detectar_login_requerido(driver):
            logger.info("Inicio de sesión en Reddit detectado. Continuando...")
            return True
    return False


def _expandir_comentarios(driver: webdriver.Chrome):
    """Hace clic en enlaces 'load more comments' en old.reddit.com."""
    for _ in range(_MAX_RONDAS_EXPANDIR):
        try:
            botones = driver.find_elements(
                By.CSS_SELECTOR, "div.morecomments a, span.morecomments a"
            )
            if not botones:
                break
            for btn in botones[:5]:
                try:
                    driver.execute_script("arguments[0].click();", btn)
                    time.sleep(1.0)
                except Exception:
                    pass
        except Exception:
            break


def _extraer_comentarios(driver: webdriver.Chrome) -> list[dict]:
    """Extrae comentarios del DOM de old.reddit.com."""
    comentarios: list[dict] = []
    vistos: set[str] = set()

    try:
        elementos = driver.find_elements(By.CSS_SELECTOR, "div.comment")
        for elem in elementos:
            try:
                try:
                    autor = elem.find_element(By.CSS_SELECTOR, "a.author").text.strip()
                except NoSuchElementException:
                    autor = "Anónimo"

                try:
                    parrafos = elem.find_elements(By.CSS_SELECTOR, "div.md p")
                    texto = " ".join(p.text.strip() for p in parrafos if p.text.strip())
                except NoSuchElementException:
                    continue

                if not texto or len(texto) < 3 or texto in vistos:
                    continue
                vistos.add(texto)

                fecha = ""
                try:
                    time_elem = elem.find_element(By.CSS_SELECTOR, "time")
                    fecha = time_elem.get_attribute("title") or time_elem.text
                except NoSuchElementException:
                    pass

                comentarios.append({"autor": autor, "texto": texto, "fecha": fecha})
                if len(comentarios) >= _MAX_COMENTARIOS:
                    break

            except Exception:
                continue

    except Exception as e:
        logger.debug("Error extrayendo comentarios de Reddit: %s", e)

    return comentarios


def obtener_comentarios(url: str) -> dict[str, Any]:
    """
    Abre un post de Reddit con Selenium y extrae los comentarios.
    Usa un perfil de Chrome persistente para mantener la sesión.
    Si no hay sesión, espera a que el usuario inicie sesión en el navegador abierto.

    Retorna:
        {
            "titulo": str,
            "url_fuente": str,
            "fuente": "reddit",
            "comentarios": [{"autor": str, "texto": str, "fecha": str}]
        }
    """
    if not url or "reddit.com" not in url:
        return {
            "titulo": "Reddit — URL inválida",
            "url_fuente": url,
            "fuente": "reddit",
            "comentarios": [],
            "advertencia": (
                "Ingresa una URL válida de Reddit, por ejemplo:\n"
                "https://www.reddit.com/r/tema/comments/xxxxx/titulo/"
            ),
        }

    url = _normalizar_url(url)
    logger.info("Iniciando Selenium para Reddit: %s", url)
    driver = _crear_driver()

    try:
        driver.get(url)
        WebDriverWait(driver, _TIMEOUT_CARGA).until(
            EC.presence_of_element_located((By.TAG_NAME, "body"))
        )
        time.sleep(2)

        # Si no hay sesión, esperar login manual
        if _detectar_login_requerido(driver):
            login_ok = _esperar_login(driver)
            if not login_ok:
                driver.quit()
                return {
                    "titulo": "Reddit — Sesión requerida",
                    "url_fuente": url,
                    "fuente": "reddit",
                    "comentarios": [],
                    "advertencia": (
                        "No se detectó inicio de sesión en los 2 minutos de espera.\n"
                        "Inicia sesión en el navegador que se abre y vuelve a intentarlo.\n"
                        "La sesión quedará guardada automáticamente para futuros análisis."
                    ),
                }
            driver.get(url)
            time.sleep(2)

        # Obtener título del post
        titulo = "Post de Reddit"
        try:
            titulo = driver.find_element(By.CSS_SELECTOR, "p.title a").text.strip()[:200] or titulo
        except NoSuchElementException:
            try:
                titulo = driver.title[:200] or titulo
            except Exception:
                pass

        _expandir_comentarios(driver)

        comentarios = _extraer_comentarios(driver)
        logger.info("Se extrajeron %d comentarios de Reddit.", len(comentarios))

        if not comentarios:
            return {
                "titulo": titulo,
                "url_fuente": url,
                "fuente": "reddit",
                "comentarios": [],
                "advertencia": (
                    "No se encontraron comentarios en este post.\n"
                    "Verifica que la URL sea de un post público con comentarios."
                ),
            }

        return {
            "titulo": titulo,
            "url_fuente": url,
            "fuente": "reddit",
            "comentarios": comentarios,
        }

    except TimeoutException:
        return {
            "titulo": "Reddit — Tiempo agotado",
            "url_fuente": url,
            "fuente": "reddit",
            "comentarios": [],
            "advertencia": "La página tardó demasiado en cargar. Verifica la URL e intenta nuevamente.",
        }
    except WebDriverException as e:
        raise RuntimeError(f"Error de Selenium al acceder a Reddit: {e}") from e
    finally:
        try:
            driver.quit()
        except Exception:
            pass
