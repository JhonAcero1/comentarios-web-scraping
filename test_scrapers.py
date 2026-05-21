"""
Prueba de los tres scrapers: YouTube, Reddit y Facebook.
Ejecutar con: python test_scrapers.py
"""
import sys
import logging

logging.basicConfig(
    level=logging.WARNING,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)

VERDE   = "\033[92m"
ROJO    = "\033[91m"
AMARILLO = "\033[93m"
RESET   = "\033[0m"

def ok(msg):    print(f"  {VERDE}[OK]   {msg}{RESET}")
def fallo(msg): print(f"  {ROJO}[FAIL] {msg}{RESET}")
def info(msg):  print(f"  {AMARILLO}[INFO] {msg}{RESET}")


# ──────────────────────────────────────────────
# 1. YouTube
# ──────────────────────────────────────────────
print("\n[1] Probando scraper de YouTube...")
YT_URL = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
try:
    from scraper.youtube_scraper import obtener_comentarios as yt_scrape
    resultado = yt_scrape(YT_URL)

    titulo = resultado.get("titulo", "")
    canal  = resultado.get("autor_canal", "")
    comentarios = resultado.get("comentarios", [])

    if titulo:
        ok(f"Título   : {titulo[:70]}")
    if canal:
        ok(f"Canal    : {canal}")
    if comentarios:
        ok(f"Comentarios obtenidos: {len(comentarios)}")
        ok(f"Primer comentario — {comentarios[0]['autor']}: {comentarios[0]['texto'][:80]}")
    else:
        advertencia = resultado.get("advertencia", "Sin comentarios.")
        info(f"Sin comentarios: {advertencia}")

except Exception as e:
    fallo(f"YouTube scraper falló: {e}")


# ──────────────────────────────────────────────
# 2. Reddit
# ──────────────────────────────────────────────
print("\n[2] Probando scraper de Reddit (abre Chrome)...")
REDDIT_URL = "https://old.reddit.com/r/Python/comments/1tig17a/100_days_of_python_code_by_dr_angela_vs_python/"
try:
    from scraper.reddit_scraper import obtener_comentarios as reddit_scrape
    resultado = reddit_scrape(REDDIT_URL)

    titulo = resultado.get("titulo", "")
    comentarios = resultado.get("comentarios", [])

    if titulo:
        ok(f"Título   : {titulo[:80]}")

    if comentarios:
        ok(f"Comentarios obtenidos: {len(comentarios)}")
        ok(f"Primer comentario — {comentarios[0]['autor']}: {comentarios[0]['texto'][:80]}")
    else:
        advertencia = resultado.get("advertencia", "Sin comentarios.")
        info(f"Sin comentarios: {advertencia}")

except Exception as e:
    fallo(f"Reddit scraper falló: {e}")


# ──────────────────────────────────────────────
# 3. Facebook
# ──────────────────────────────────────────────
print("\n[3] Probando scraper de Facebook (abre Chrome)...")
FB_URL = "https://web.facebook.com/NASA/posts/pfbid02Jnc2BwJT8JPEpZSyNr6LP45HE1dr6mKUuQ3hu95hCYgKBTs3WKqXBivbbkTdRt8Al"
try:
    from scraper.facebook_scraper import obtener_comentarios as fb_scrape
    resultado = fb_scrape(FB_URL)

    titulo = resultado.get("titulo", "")
    comentarios = resultado.get("comentarios", [])

    if titulo:
        ok(f"Título   : {titulo[:80]}")

    if comentarios:
        ok(f"Comentarios obtenidos: {len(comentarios)}")
        ok(f"Primer comentario — {comentarios[0]['autor']}: {comentarios[0]['texto'][:80]}")
    else:
        advertencia = resultado.get("advertencia", "Sin comentarios.")
        info(f"Sin comentarios: {advertencia}")
        info("Facebook requiere sesión iniciada. Si se abrió el navegador, inicia sesión manualmente.")

except Exception as e:
    fallo(f"Facebook scraper falló: {e}")


# ──────────────────────────────────────────────
print(f"\n{'-'*55}")
print("Prueba de scrapers finalizada.")
print(f"{'-'*55}\n")
