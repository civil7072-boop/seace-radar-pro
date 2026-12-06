"""Muestra qué pasa en pantalla DESPUÉS de pulsar Buscar en cada pestaña del SEACE (mensajes, captcha, tablas, filas).
Uso:  py -3.12 diagnostico.py            (prueba la ficha del proceso y la ventana de entidades)
      py -3.12 diagnostico.py sel        (solo procesos de selección)   ·   req   ·   ocos   ·   ficha"""
import sys, os, re, datetime as dt
from playwright.sync_api import sync_playwright
import scraper as S
ESTADO = """() => {
  const v = e => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0; };
  const t = s => [...document.querySelectorAll(s)].filter(v);
  return {
    mensajes: t('.ui-messages, .ui-growl-message, .ui-message-error, .ui-state-error, .ui-messages-error').map(e => e.innerText.trim().replace(/\\s+/g, ' ').slice(0, 200)).filter(Boolean),
    marcos: t('iframe').map(e => e.src.slice(0, 90)),
    captcha: t('.g-recaptcha, [class*=recaptcha]').length,
    tablas: t('table').map(x => ({cab: [...x.querySelectorAll('thead th')].map(h => h.innerText.trim()).filter(Boolean).slice(0, 10), filas: x.querySelectorAll('tbody tr').length,
                                 primera: ((x.querySelector('tbody tr') || {}).innerText || '').trim().replace(/\\s+/g, ' ').slice(0, 220)})).filter(x => x.cab.length > 2),
    paginas: t('.ui-paginator-current').map(e => e.innerText.trim()),
    final: document.body.innerText.replace(/\\s+/g, ' ').slice(-300)};
}"""
DIALOGOS = """() => [...document.querySelectorAll('.ui-dialog')].filter(e => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0; })
  .map(d => ({titulo: (d.querySelector('.ui-dialog-title') || {}).innerText, campos: [...d.querySelectorAll('input,select,.ui-selectonemenu')].map(i => i.id.split(':').slice(-2).join(':')),
              botones: [...d.querySelectorAll('button, a.ui-commandlink')].map(b => b.innerText.trim()).filter(Boolean)}))"""
BFRAME = """() => [...document.querySelectorAll('iframe')].filter(e => { const r = e.getBoundingClientRect(); return r.width > 50 && r.height > 50; }).some(e => /bframe/.test(e.src))"""
def resumen(pg, etiqueta, guardar=False):
    pg.wait_for_load_state("networkidle"); pg.wait_for_timeout(3500)
    e = pg.evaluate(ESTADO); os.makedirs("debug", exist_ok=True)
    if guardar: pg.screenshot(path=f"debug/diag_{re.sub(r'[^a-z0-9]+', '_', etiqueta.lower())}.png", full_page=True)
    print(f"  {etiqueta:<46} -> {(e['paginas'] or ['—'])[0]:<52} | {(e['mensajes'] or ['sin mensaje'])[0][:60]} | desafío captcha: {pg.evaluate(BFRAME)}")
def pruebas_sel(pg, term, dep, dias, etiqueta, guardar=False):
    F = S.TABS["sel"][1]; pg.goto(S.URL, wait_until="networkidle"); S._abrir(pg, "sel")
    if term: S._c(pg, F, "descripcionObjeto").fill(term)
    if dep or dias:
        pg.locator(".ui-fieldset-legend:visible", has_text="Búsqueda Avanzada").first.click(); pg.wait_for_timeout(800)
        if dep: S._menu(pg, F, "departamento", dep)
        if dias:
            hoy = dt.date.today(); S._fecha(pg, F, "dfechaInicio_input", hoy - dt.timedelta(days=dias)); S._fecha(pg, F, "dfechaFin_input", hoy)
    S._boton_buscar(pg).click(); resumen(pg, etiqueta, guardar)
def pruebas_req(pg, term, objeto, etiqueta, guardar=False):
    F = S.TABS["req"][1]; pg.goto(S.URL, wait_until="networkidle"); S._abrir(pg, "req")
    if term: S._c(pg, F, "idDescExpreInteres").fill(term)
    S._menu(pg, F, "cbxObjContratacion", objeto); S._boton_buscar(pg).click(); resumen(pg, etiqueta, guardar)
def sel(pg):
    print("\n=== PROCESOS DE SELECCIÓN (cuántos resultados da cada combinación) ===")
    for term, dep, dias, et in [("volquete", None, 0, "volquete, todo el país, sin fechas"), ("volquete", "CUSCO", 0, "volquete, Cusco, sin fechas"),
                                ("alquiler de volquete", "CUSCO", 0, "alquiler de volquete, Cusco, sin fechas"), ("maquinaria", None, 0, "maquinaria, todo el país, sin fechas"),
                                ("alquiler", None, 0, "alquiler, todo el país, sin fechas"), ("", "CUSCO", 30, "sin palabra, Cusco, últimos 30 días"), ("volquete", "CUSCO", 60, "volquete, Cusco, últimos 60 días")]:
        try: pruebas_sel(pg, term, dep, dias, et, guardar=(et.startswith("volquete, todo")))
        except Exception as e: print(f"  {et:<46} -> FALLÓ: {str(e).splitlines()[0][:100]}")
def req(pg):
    print("\n=== DIFUSIÓN DE REQUERIMIENTOS ===")
    for term, obj, et in [("volquete", "Servicio", "volquete, Servicio"), ("maquinaria", "Servicio", "maquinaria, Servicio"), ("", "Servicio", "sin palabra, Servicio"), ("carretera", "Obra", "carretera, Obra")]:
        try: pruebas_req(pg, term, obj, et, guardar=(et == "sin palabra, Servicio"))
        except Exception as e: print(f"  {et:<46} -> FALLÓ: {str(e).splitlines()[0][:100]}")
TABLA = """() => { const v = e => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0; };
  const t = [...document.querySelectorAll('table')].filter(v).find(x => [...x.querySelectorAll('thead th')].some(h => /Nomenclatura/.test(h.innerText)));
  if (!t) return null; const limpio = s => s.innerText.trim().replace(/\\s+/g, ' ').slice(0, 70);
  const filas = [...t.querySelectorAll('tbody tr')].map((tr, i) => ({i, celdas: [...tr.querySelectorAll('td')].map(limpio)})).filter(f => f.celdas.length > 5);
  return {cab: [...t.querySelectorAll('thead th')].map(limpio).filter(Boolean), filas: filas.slice(0, 6),
          enlaces: filas.length ? [...t.querySelectorAll('tbody tr')][filas[0].i].querySelectorAll('a,button,img,input[type=image]').length : 0}; }"""
ENLACES = """() => { const t = [...document.querySelectorAll('table')].filter(e => e.getBoundingClientRect().width > 0).find(x => [...x.querySelectorAll('thead th')].some(h => /Nomenclatura/.test(h.innerText)));
  const tr = [...t.querySelectorAll('tbody tr')].find(r => r.querySelectorAll('td').length > 5);
  return [...tr.querySelectorAll('a,button,img,input[type=image]')].map((e, i) => ({i, tag: e.tagName.toLowerCase(), id: (e.id || '').split(':').slice(-1)[0].slice(0, 30), title: e.title || e.alt || '', texto: (e.innerText || '').trim().slice(0, 30), clase: (e.className || '').toString().slice(0, 40)})); }"""
LISTA = """() => ({tablas: [...document.querySelectorAll('table')].filter(e => e.getBoundingClientRect().width > 0).map(t => ({cab: [...t.querySelectorAll('thead th')].map(h => h.innerText.trim()).filter(Boolean).slice(0, 8), filas: t.querySelectorAll('tbody tr').length})).filter(t => t.cab.length > 1),
  pestanas: [...document.querySelectorAll('.ui-tabs-nav a, .ui-tabs-header a')].map(a => a.innerText.trim()).filter(Boolean).slice(0, 15),
  enlaces: [...document.querySelectorAll('a, button')].filter(e => /descarg|bases|archivo|documento|expediente|cronograma|adjudic/i.test((e.innerText || '') + (e.title || ''))).slice(0, 25).map(e => ((e.innerText || e.title || '').trim().slice(0, 50)) + ' [' + e.tagName.toLowerCase() + ']'),
  texto: document.body.innerText.replace(/\\s+/g, ' ').slice(0, 700)})"""
TEXTO_FIN = """() => document.body.innerText.replace(/\\s+/g, ' ').slice(-700)"""
def describir(pagina, titulo):
    r = pagina.evaluate(LISTA); print(f"\n=== {titulo} ===\n  dirección:", pagina.url[:130], "| título:", pagina.title()[:60]); print("  pestañas:", r["pestanas"])
    for x in r["tablas"]: print("  tabla:", x)
    print("  enlaces útiles:", r["enlaces"]); print("  final de la página:", pagina.evaluate(TEXTO_FIN)); print("  ventanas abiertas:", pagina.evaluate(DIALOGOS))
VOLCAR = """() => { const v = e => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0; };
  const lim = s => s.innerText.trim().replace(/\\s+/g, ' ').slice(0, 45); const out = [], vistos = new Set();
  [...document.querySelectorAll('table')].filter(v).forEach(t => {
    const cab = [...t.querySelectorAll('thead th')].map(lim).filter(Boolean); if (cab.length < 3) return;
    const filas = [...t.querySelectorAll('tbody tr')].filter(tr => tr.querySelectorAll('td').length === cab.length && !tr.querySelector('table')).slice(0, 9).map(tr => ({
      celdas: [...tr.querySelectorAll('td')].map(lim), enlaces: [...tr.querySelectorAll('a,button,img')].slice(0, 5).map(e => e.tagName.toLowerCase() + ':' + (e.id || '').split(':').pop() + ':' + (e.title || e.alt || e.innerText || '').trim().slice(0, 25))}));
    const k = cab.join('|') + JSON.stringify(filas[0] || ''); if (vistos.has(k)) return; vistos.add(k); out.push({cab, filas}); });
  return out; }"""
def volcar(pg, titulo):
    print(f"\n=== {titulo} ===")
    for t in pg.evaluate(VOLCAR):
        print("  columnas:", t["cab"])
        for f in t["filas"]: print("    ", f["celdas"], "\n       enlaces:", f["enlaces"])
def probar_boton(pg, texto, titulo):
    try:
        pg.get_by_text(re.compile(texto, re.I)).first.click(timeout=5000); pg.wait_for_timeout(4500); volcar(pg, titulo)
        pg.screenshot(path=f"debug/diag_{re.sub(r'[^a-z]+', '_', titulo.lower())[:25]}.png", full_page=True); pg.keyboard.press("Escape"); pg.wait_for_timeout(800)
    except Exception as e: print(f"\n=== {titulo}: no pude abrirlo ->", str(e).splitlines()[0][:120])
def botones_texto(pg, texto, titulo):
    loc = pg.locator("a, button, span, input").filter(has_text=re.compile(texto, re.I)); n = loc.count()
    info = []
    for k in range(min(n, 6)):
        try: info.append((loc.nth(k).evaluate("e => e.tagName.toLowerCase() + ' id=' + (e.id || '').split(':').pop() + ' clase=' + (e.className || '').toString().slice(0, 30)"), "visible" if loc.nth(k).is_visible() else "oculto", "activo" if loc.nth(k).is_enabled() else "desactivado"))
        except Exception: pass
    print(f"\n=== {titulo}: {n} elementos con ese texto ==="); [print("   ", x) for x in info]
    for k in range(min(n, 6)):
        try:
            if loc.nth(k).is_visible():
                loc.nth(k).click(force=True, timeout=5000); pg.wait_for_timeout(4500); volcar(pg, titulo + " (contenido)")
                pg.screenshot(path=f"debug/diag_{re.sub(r'[^a-z]+', '_', titulo.lower())[:25]}.png", full_page=True); pg.keyboard.press("Escape"); pg.wait_for_timeout(800); return
        except Exception as e: print("    clic falló:", str(e).splitlines()[0][:100])
    print("    ninguno se pudo pulsar")
def ficha(pg):
    F = S.TABS["sel"][1]; S._abrir(pg, "sel"); S._c(pg, F, "descripcionObjeto").fill("alquiler de volquete")
    pg.locator(".ui-fieldset-legend:visible", has_text="Búsqueda Avanzada").first.click(); pg.wait_for_timeout(800); S._menu(pg, F, "departamento", "CUSCO")
    S._boton_buscar(pg).click(); pg.wait_for_load_state("networkidle"); pg.wait_for_timeout(3000)
    filas = S._parse(pg); idx = next((i for i, (r, _) in enumerate(filas) if "MDS" in r["nom"]), 0)
    print("\n=== PROCESO ELEGIDO PARA LA PRUEBA ===", filas[idx][0]["nom"], "|", filas[idx][0]["ent"][:50])
    filas[idx][1].locator(S.SEL_FICHA).first.click(); pg.wait_for_url("**/fichaSeleccion/**", timeout=25000); pg.wait_for_load_state("networkidle"); pg.wait_for_timeout(3000)
    os.makedirs("debug", exist_ok=True); pg.screenshot(path="debug/diag_ficha_completa.png", full_page=True)
    cron = S._cronograma(pg); nombres = [c[2] for _t, c in S._filas_docs(pg)]
    print("\n=== LO QUE ENTIENDE EL SISTEMA ===\n  cronograma:", len(cron), "etapas; última:", cron[-1] if cron else None); print("  documentos:", nombres); print("  estado deducido:", S.estado_desde_ficha(cron, nombres))
    print("\n=== DESCARGA REAL DE BASES ===")
    docs = S._bajar_docs(pg, os.path.join("debug", "descargas"))
    for x in docs: print("  descargó:", x["n"], os.path.getsize(x["ruta"]), "bytes")
    if not docs: print("  no descargó nada")
    for tab in ("Datos del Item", "Ejecución del Item", "Valor Item"):
        try:
            pg.locator(".ui-tabs-nav a").filter(has_text=tab).first.click(timeout=5000); pg.wait_for_timeout(2500); volcar(pg, "PESTAÑA " + tab.upper())
            print("   texto visible:", pg.evaluate("() => [...document.querySelectorAll('.ui-tabs-panel')].filter(p => p.getBoundingClientRect().height > 0).map(p => p.innerText.replace(/\\s+/g, ' ').slice(0, 500)).join(' || ')"))
        except Exception as e: print(f"\n=== PESTAÑA {tab}: no pude abrirla ->", str(e).splitlines()[0][:100])
    try: pg.locator(".ui-tabs-nav a").filter(has_text="Ficha de Seleccion").first.click(timeout=4000); pg.wait_for_timeout(1500)
    except Exception: pass
    botones_texto(pg, "Ver Ofertas Presentadas", "OFERTAS PRESENTADAS"); botones_texto(pg, "Ver contratos", "CONTRATOS")
def ocos(pg):
    F = S.TABS["ocos"][1]; S._abrir(pg, "ocos"); print("\n=== ÓRDENES DE COMPRA Y DE SERVICIO: elegir entidad ===")
    S._c(pg, F, "nombreEntidad").click(timeout=4000)
    caja = pg.locator(f"[id$='{F}:txtNombreEntidad']"); caja.wait_for(state="visible", timeout=15000); caja.fill("CANCHIS")
    pg.locator(f"[id$='{F}:btnBuscarEntidad']").click(); pg.wait_for_timeout(4500); volcar(pg, "RESULTADOS DE ENTIDAD")
    pg.screenshot(path="debug/diag_ocos_entidad.png", full_page=True)
with sync_playwright() as p:
    b = p.chromium.launch(headless=False); pg = b.new_page(viewport={"width": 1500, "height": 1000}); pg.set_default_timeout(25000)
    for nombre in (sys.argv[1:] or ["ficha", "ocos"]):
        try:
            pg.goto(S.URL, wait_until="networkidle"); {"sel": sel, "req": req, "ocos": ocos, "ficha": ficha}[nombre](pg)
        except Exception as e: print(f"\n--- {nombre}: FALLÓ ->", str(e).splitlines()[0][:160]); pg.screenshot(path=f"debug/diag_{nombre}_error.png", full_page=True)
    print("\nListo. Mándame TODO este texto y las capturas de la carpeta debug (diag_*.png)"); b.close()
