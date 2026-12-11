"""Muestra qué ve un navegador al abrir el SEACE desde ESTE equipo (el servidor de GitHub o tu laptop).
Uso: python probar_seace.py"""
import os, re, httpx
from playwright.sync_api import sync_playwright
import scraper
def http():
    try:
        r = httpx.get(scraper.URL, timeout=40, follow_redirects=True, headers={"User-Agent": scraper.UA})
        print("HTTP:", r.status_code, "| largo:", len(r.text), "| ¿dice «Buscador»?:", "Buscador" in r.text); print("   inicio:", re.sub(r"\s+", " ", r.text[:300]))
    except Exception as e: print("HTTP falló:", str(e)[:150])
def navegador(nombre, realista):
    with sync_playwright() as p:
        if realista: b, pg = scraper._contexto(p)
        else: b = p.chromium.launch(); pg = b.new_page()
        try:
            resp = pg.goto(scraper.URL, wait_until="domcontentloaded", timeout=45000); pg.wait_for_timeout(8000)
            hay = pg.get_by_text(re.compile("Buscador de Procedimientos")).count() > 0
            print(f"[{nombre}] estado: {resp.status if resp else None} | título: {pg.title()[:60]} | ¿aparece la pestaña de procesos?: {hay}")
            print("   texto de la página:", pg.inner_text("body")[:400].replace("\n", " "))
            os.makedirs("debug", exist_ok=True); pg.screenshot(path=f"debug/probar_{nombre}.png")
        except Exception as e: print(f"[{nombre}] falló:", str(e).splitlines()[0][:160])
        b.close()
if __name__ == "__main__":
    http(); navegador("normal", False); navegador("realista", True)
