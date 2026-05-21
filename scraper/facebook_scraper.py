"""
Scraper para Facebook usando Selenium WebDriver.
Usa un perfil de Chrome persistente (browser_profile/) para mantener la sesión.
La primera vez que se ejecute sin sesión, el navegador permanece abierto para
que el usuario inicie sesión manualmente; luego el análisis continúa automáticamente.
"""
import logging
import time
from pathlib import Path
from typing import Any

from selenium import webdriver
from selenium.common.exceptions import (
    NoSuchElementException,
    TimeoutException,
    WebDriverException,
)
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

logger = logging.getLogger(__name__)

_SCROLL_PAUSAS = 5
_PAUSA_SCROLL = 2.0
_TIMEOUT_CARGA = 15
_MAX_COMENTARIOS = 200
_ESPERA_LOGIN_SEG = 120      # Tiempo máximo esperando que el usuario inicie sesión
_POLL_LOGIN_SEG = 3          # Cada cuántos segundos verificar si ya inició sesión

# Perfil de Chrome compartido con Reddit para persistir sesiones
_PROFILE_DIR = str(Path(__file__).resolve().parent.parent / "browser_profile")


def _crear_driver() -> webdriver.Chrome:
    """Configura ChromeDriver con perfil persistente para mantener sesiones."""
    opciones = Options()
    opciones.add_argument("--start-maximized")
    opciones.add_argument("--disable-notifications")
    opciones.add_argument("--disable-popup-blocking")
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
            "instalado y chromedriver disponible en el PATH.\n"
            f"Detalle: {e}"
        ) from e


def _detectar_login_requerido(driver: webdriver.Chrome) -> bool:
    """Retorna True si Facebook está pidiendo inicio de sesión."""
    url_actual = driver.current_url
    if any(ind in url_actual for ind in ("login", "checkpoint", "recover")):
        return True
    try:
        driver.find_element(By.ID, "email")
        return True
    except NoSuchElementException:
        pass
    try:
        cuerpo = driver.find_element(By.TAG_NAME, "body").text.lower()
        if "inicia sesión" in cuerpo or "log in" in cuerpo or "iniciar sesión" in cuerpo:
            if "comentario" not in cuerpo and "comment" not in cuerpo:
                return True
    except NoSuchElementException:
        pass
    return False


def _esperar_login(driver: webdriver.Chrome) -> bool:
    """
    Espera hasta _ESPERA_LOGIN_SEG segundos a que el usuario inicie sesión
    manualmente en el navegador abierto.
    Retorna True si el login fue exitoso, False si se agotó el tiempo.
    """
    logger.info(
        "Sesión de Facebook no encontrada. El navegador está abierto — "
        "inicia sesión manualmente. Esperando hasta %d segundos...",
        _ESPERA_LOGIN_SEG,
    )
    for _ in range(_ESPERA_LOGIN_SEG // _POLL_LOGIN_SEG):
        time.sleep(_POLL_LOGIN_SEG)
        if not _detectar_login_requerido(driver):
            logger.info("Inicio de sesión detectado. Continuando con el scraping...")
            return True
    return False


def _abrir_seccion_comentarios(driver: webdriver.Chrome):
    """
    Clica el botón de comentarios para expandir la sección.
    Necesario en Reels y videos donde los comentarios están colapsados por defecto.
    """
    driver.execute_script("window.scrollBy(0, 400);")
    time.sleep(1.5)

    selectores = [
        # Botón de comentarios en Reels (icono burbuja de chat)
        "//div[@role='button' and contains(@aria-label,'comentar')]",
        "//div[@role='button' and contains(@aria-label,'Comentar')]",
        "//div[@role='button' and contains(@aria-label,'Comment')]",
        "//div[@role='button' and contains(@aria-label,'comment')]",
        # Contador de comentarios como enlace o botón
        "//span[contains(translate(text(),'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'),'comentario')]"
        "/ancestor::div[@role='button'][1]",
        "//span[contains(translate(text(),'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'),'comment')]"
        "/ancestor::div[@role='button'][1]",
        # Enlace directo a comentarios
        "//a[contains(@href,'#')][@aria-label]",
        # Icono SVG de comentario (ruta aria genérica)
        "//*[@data-testid='UFI2CommentsCount/root']",
        "//*[@data-testid='comment_entry_point']",
    ]

    for selector in selectores:
        try:
            elems = driver.find_elements(By.XPATH, selector)
            for elem in elems[:2]:
                try:
                    driver.execute_script("arguments[0].scrollIntoView({block:'center'});", elem)
                    time.sleep(0.5)
                    driver.execute_script("arguments[0].click();", elem)
                    time.sleep(2.5)
                    logger.debug("Sección de comentarios abierta con selector: %s", selector)
                    return
                except Exception:
                    pass
        except Exception:
            continue

    logger.debug("No se encontró botón de comentarios; continuando con scroll directo.")


def _scroll_para_cargar(driver: webdriver.Chrome, num_scrolls: int = _SCROLL_PAUSAS):
    """Hace scroll para cargar más comentarios."""
    for i in range(num_scrolls):
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
        time.sleep(_PAUSA_SCROLL)
        logger.debug("Scroll %d/%d completado.", i + 1, num_scrolls)
        _expandir_mas_comentarios(driver)


def _expandir_mas_comentarios(driver: webdriver.Chrome):
    """Intenta hacer clic en botones de 'Ver más comentarios'."""
    selectores_ver_mas = [
        "//span[contains(text(),'Ver más comentarios')]",
        "//span[contains(text(),'Ver más')]",
        "//span[contains(text(),'More comments')]",
        "//div[@role='button'][contains(.,'Ver más')]",
    ]
    for selector in selectores_ver_mas:
        try:
            botones = driver.find_elements(By.XPATH, selector)
            for btn in botones[:3]:
                try:
                    driver.execute_script("arguments[0].click();", btn)
                    time.sleep(1.0)
                except Exception:
                    pass
            if botones:
                logger.debug("Se hizo clic en 'Ver más comentarios'.")
                return
        except Exception:
            continue


def _extraer_comentarios(driver: webdriver.Chrome) -> list[dict]:
    """Extrae comentarios del DOM de Facebook con múltiples estrategias."""
    comentarios: list[dict] = []
    vistos: set[str] = set()

    estrategias = [
        (By.CSS_SELECTOR, "div[aria-label='Comentario'] > div"),
        (By.XPATH, "//div[@role='article']//div[@data-sigil='comment']"),
        (By.XPATH, "//div[@role='article'][.//a[@role='link']]"),
    ]

    for by, selector in estrategias:
        try:
            elementos = driver.find_elements(by, selector)
            if elementos:
                for elem in elementos:
                    com = _parsear_elemento(elem)
                    if com and com["texto"] and com["texto"] not in vistos:
                        vistos.add(com["texto"])
                        comentarios.append(com)
                if comentarios:
                    break
        except Exception as e:
            logger.debug("Estrategia '%s' falló: %s", selector, e)
            continue

    if not comentarios:
        comentarios = _extraer_por_estructura_generica(driver, vistos)

    return comentarios[:_MAX_COMENTARIOS]


def _parsear_elemento(elem) -> dict | None:
    """Extrae autor, texto y fecha de un elemento de comentario."""
    try:
        texto_completo = elem.text.strip()
        if not texto_completo or len(texto_completo) < 2:
            return None
        lineas = [l.strip() for l in texto_completo.splitlines() if l.strip()]
        if not lineas:
            return None
        autor = lineas[0]
        texto = lineas[1] if len(lineas) > 1 else lineas[0]
        fecha = lineas[-1] if len(lineas) > 2 else ""
        palabras_ui = {"me gusta", "responder", "reply", "like", "seguir", "compartir"}
        if texto.lower() in palabras_ui or autor.lower() in palabras_ui:
            return None
        return {"autor": autor, "texto": texto, "fecha": fecha}
    except Exception:
        return None


def _extraer_por_estructura_generica(driver: webdriver.Chrome, vistos: set) -> list[dict]:
    """Fallback genérico usando div[role='article']."""
    comentarios = []
    try:
        articulos = driver.find_elements(By.XPATH, "//div[@role='article']")
        for art in articulos:
            texto = art.text.strip()
            if len(texto) > 10 and texto not in vistos:
                lineas = [l for l in texto.splitlines() if l.strip()]
                autor = lineas[0] if lineas else "Anónimo"
                cuerpo = " ".join(lineas[1:]) if len(lineas) > 1 else lineas[0] if lineas else ""
                if cuerpo and cuerpo not in vistos:
                    vistos.add(cuerpo)
                    comentarios.append({"autor": autor, "texto": cuerpo, "fecha": ""})
    except Exception as e:
        logger.debug("Extracción genérica falló: %s", e)
    return comentarios


def obtener_comentarios(url: str) -> dict[str, Any]:
    """
    Abre la URL del post de Facebook con Selenium y extrae los comentarios.
    Usa un perfil de Chrome persistente para mantener la sesión iniciada.
    Si no hay sesión, espera a que el usuario inicie sesión en el navegador abierto.

    Retorna:
        {
            "titulo": str,
            "url_fuente": str,
            "fuente": "facebook",
            "comentarios": [{"autor": str, "texto": str, "fecha": str}]
        }
    """
    if not url or not url.startswith("http"):
        return {
            "titulo": "Facebook — URL inválida",
            "url_fuente": url,
            "fuente": "facebook",
            "comentarios": [],
            "advertencia": (
                "Ingresa una URL válida de Facebook, por ejemplo:\n"
                "https://www.facebook.com/usuario/posts/12345"
            ),
        }

    logger.info("Iniciando Selenium para Facebook: %s", url)
    driver = _crear_driver()

    try:
        driver.get(url)
        WebDriverWait(driver, _TIMEOUT_CARGA).until(
            EC.presence_of_element_located((By.TAG_NAME, "body"))
        )
        time.sleep(3)

        # Si no hay sesión, esperar a que el usuario inicie sesión en el navegador
        if _detectar_login_requerido(driver):
            login_ok = _esperar_login(driver)
            if not login_ok:
                driver.quit()
                return {
                    "titulo": "Facebook — Sesión requerida",
                    "url_fuente": url,
                    "fuente": "facebook",
                    "comentarios": [],
                    "advertencia": (
                        "No se detectó inicio de sesión en los 2 minutos de espera.\n"
                        "Inicia sesión en el navegador que se abre y vuelve a intentarlo.\n"
                        "La sesión quedará guardada automáticamente para futuros análisis."
                    ),
                }
            # Navegar al post original después del login
            driver.get(url)
            time.sleep(3)

        # Obtener título del post
        titulo = "Post de Facebook"
        try:
            elem_titulo = driver.find_element(
                By.XPATH,
                "//div[@data-ad-preview='message']//span | "
                "//div[@data-testid='post_message']//p",
            )
            titulo = elem_titulo.text.strip()[:120] or titulo
        except NoSuchElementException:
            try:
                titulo = driver.title[:120] or titulo
            except Exception:
                pass

        _abrir_seccion_comentarios(driver)
        logger.info("Realizando %d scrolls para cargar comentarios...", _SCROLL_PAUSAS)
        _scroll_para_cargar(driver, num_scrolls=_SCROLL_PAUSAS)

        comentarios = _extraer_comentarios(driver)
        logger.info("Se extrajeron %d comentarios de Facebook.", len(comentarios))

        if not comentarios:
            return {
                "titulo": titulo,
                "url_fuente": url,
                "fuente": "facebook",
                "comentarios": [],
                "advertencia": (
                    "No se encontraron comentarios en este post.\n"
                    "Verifica que la URL sea de un post público con comentarios visibles."
                ),
            }

        return {
            "titulo": titulo,
            "url_fuente": url,
            "fuente": "facebook",
            "comentarios": comentarios,
        }

    except TimeoutException:
        return {
            "titulo": "Facebook — Tiempo agotado",
            "url_fuente": url,
            "fuente": "facebook",
            "comentarios": [],
            "advertencia": "La página tardó demasiado en cargar. Verifica la URL e intenta nuevamente.",
        }
    except WebDriverException as e:
        raise RuntimeError(f"Error de Selenium al acceder a Facebook: {e}") from e
    finally:
        try:
            driver.quit()
        except Exception:
            pass
