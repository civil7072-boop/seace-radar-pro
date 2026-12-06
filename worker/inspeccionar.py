"""Muestra los campos del formulario del Buscador Público del SEACE para ajustar el lector.
Uso: py -3.12 inspeccionar.py            (pestaña de procesos de selección)
     py -3.12 inspeccionar.py "Órdenes de Compra"   (otra pestaña, por parte de su nombre)"""
import sys, os, json, re
from playwright.sync_api import sync_playwright
import scraper
PESTANA = sys.argv[1] if len(sys.argv) > 1 else "Buscador de Procedimientos de Selección"
CAMPOS = """(todos) => {
  const vis = e => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0; };
  const cerca = e => { const td = e.closest('td'); const p = td && td.previousElementSibling; return (p ? p.innerText : (td ? td.innerText : '')).trim().slice(0, 60); };
  return [...document.querySelectorAll('input,select,textarea,.ui-selectonemenu,.ui-calendar')]
    .filter(e => e.type !== 'hidden' && !e.closest('.ui-datatable') && !e.closest('.ui-paginator') && !/_focus$/.test(e.id) && (todos || vis(e)))
    .map(e => ({tag: e.tagName.toLowerCase(), id: e.id.split(':').slice(-2).join(':'), visible: vis(e), cerca: cerca(e)}));
}"""
TOGGLES = """() => [...document.querySelectorAll('.ui-fieldset-legend, legend, .ui-panel-titlebar, .ui-accordion-header, .ui-tabs-nav a, a.ui-panel-titlebar-icon')]
    .map((e, i) => ({i, texto: (e.innerText || e.title || e.className).trim().slice(0, 60), clase: (e.className || '').toString().slice(0, 40)}))"""
with sync_playwright() as p:
    b = p.chromium.launch(headless=False); pg = b.new_page(viewport={"width": 1500, "height": 1000})
    pg.goto(scraper.URL, wait_until="networkidle")
    pg.get_by_text(re.compile(re.escape(PESTANA), re.I)).first.click(); pg.wait_for_timeout(2500)
    os.makedirs("debug", exist_ok=True)
    print("\n=== CAMPOS VISIBLES ===")
    for c in pg.evaluate(CAMPOS, False): print(c)
    print("\n=== CAMPOS OCULTOS (departamento, provincia, fechas, etc.) ===")
    for c in pg.evaluate(CAMPOS, True):
        if not c["visible"]: print(c)
    print("\n=== TÍTULOS Y PANELES QUE SE PUEDEN ABRIR ===")
    t = pg.evaluate(TOGGLES)
    for x in t: print(x)
    for x in t:
        if re.search(r"avanzad|ubicaci|fecha|filtro|m[aá]s", x["texto"], re.I):
            try: pg.locator(".ui-fieldset-legend, legend, .ui-panel-titlebar, .ui-accordion-header, .ui-tabs-nav a, a.ui-panel-titlebar-icon").nth(x["i"]).click(timeout=2000); pg.wait_for_timeout(1000)
            except Exception: pass
    print("\n=== CAMPOS VISIBLES DESPUÉS DE ABRIR LOS PANELES ===")
    for c in pg.evaluate(CAMPOS, False): print(c)
    pg.screenshot(path="debug/formulario.png", full_page=True); open("debug/formulario.html", "w", encoding="utf-8").write(pg.content())
    print("\nListo. Mándame TODO este texto y la captura debug\\formulario.png")
    b.close()
