"""Lee el Buscador Público del SEACE. Si el SEACE cambia su pantalla, ajusta solo _after() y el botón Buscar.
Prueba: python scraper.py "alquiler de volquete" Cusco   (abre el navegador y guarda capturas en debug/)"""
import re, sys, os, time, datetime as dt
from playwright.sync_api import sync_playwright
URL = "https://prodapp2.seace.gob.pe/seacebus-uiwd-pub/buscadorPublico/buscadorPublico.xhtml"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
def _contexto(p, headless=True, **kw):
    """Navegador que se parece al de una persona en Perú: idioma, zona horaria y firma de Chrome normales."""
    b = p.chromium.launch(headless=headless, args=["--disable-blink-features=AutomationControlled"])
    ctx = b.new_context(locale="es-PE", timezone_id="America/Lima", user_agent=UA, viewport={"width": 1500, "height": 1000}, **kw)
    return b, ctx.new_page()
TABS = {"sel": ("Buscador de Procedimientos de Selección", "idFormBuscarProceso"),
        "req": ("Difusión de Requerimientos", "idFormbuscarDifusionRequerimientos"),
        "ocos": ("Órdenes de Compra", "idFormbuscarOCOS")}
def _c(pg, form, campo):
    """Campo de texto por el final de su id. Cada pestaña tiene su propio formulario, por eso el id incluye el nombre del formulario."""
    return pg.locator(f"[id$='{form}:{campo}']").first
def _menu(pg, form, campo, val):
    m = pg.locator(f"div.ui-selectonemenu[id$='{form}:{campo}']").first
    if m.locator(".ui-selectonemenu-label").inner_text().strip().lower() == str(val).lower(): return
    m.click(); pg.locator(".ui-selectonemenu-panel:visible li", has_text=str(val)).first.click(); pg.wait_for_timeout(700)
def _fecha(pg, form, campo, d):
    try: c = _c(pg, form, campo); c.fill(d.strftime("%d/%m/%Y")); c.press("Tab")
    except Exception: pass
def _abrir(pg, clave):
    pg.get_by_text(re.compile(re.escape(TABS[clave][0]), re.I)).first.click(); pg.wait_for_timeout(1500)
def _boton_buscar(pg):
    """El botón «Buscar» visible (las pestañas dicen «Buscador…» y hay otros botones ocultos)."""
    return pg.locator("button:visible").filter(has_text=re.compile(r"^\s*Buscar\s*$", re.I)).first
def _mas_filas(pg):
    try:
        r = pg.locator("select.ui-paginator-rpp-options:visible").first
        if r.count(): r.select_option(label=r.locator("option").all_text_contents()[-1]); pg.wait_for_load_state("networkidle")
    except Exception: pass
def _esperar_resultados(pg, seg=15):
    """Las búsquedas del SEACE actualizan la tabla por AJAX: esperar hasta que haya filas o aparezca «No existen datos»."""
    fin = time.time() + seg
    while time.time() < fin:
        if _parse(pg): return True
        if pg.get_by_text(re.compile("No existen datos", re.I)).first.is_visible(): return False
        pg.wait_for_timeout(500)
    return False
def _siguiente(pg):
    nx = pg.locator(".ui-paginator-next:visible:not(.ui-state-disabled)")
    if not nx.count(): return False
    nx.first.click(); pg.wait_for_load_state("networkidle"); pg.wait_for_timeout(800); _esperar_resultados(pg, 10); return True
def _pick(row, *keys):
    for k, v in row.items():
        if any(x.lower() in k.lower() for x in keys): return v
    return ""
def _monto(s):
    m = re.sub(r"[^\d.]", "", (s or "").replace(",", ""))
    try: return float(m)
    except ValueError: return 0.0
ADJ_RE = re.compile(r"adjudic|buena pro|consentid|contratad", re.I)
DOC_RE = re.compile(r"bases|t[eé]rminos de referencia|tdr|resumen ejecutivo|especificaciones", re.I)
SEL_FICHA = "a:has(img[id$='grafichaSel'])"
def _parse(pg):
    out = []
    for t in pg.locator("table").all():
        if not t.is_visible(): continue
        hd = [h.strip() for h in t.locator("thead th").all_text_contents()]
        if not any("Nomenclatura" in h for h in hd): continue
        for tr in t.locator("tbody tr").all():
            tds = [c.strip() for c in tr.locator("td").all_text_contents()]
            if len(tds) == len(hd) and any(tds):
                r = dict(zip(hd, tds)); nom = _pick(r, "Nomenclatura")
                if nom: out.append(({"nom": nom, "ent": _pick(r, "Entidad"), "obj": _pick(r, "Descripción de Objeto", "Descripcion") or _pick(r, "Objeto"),
                                     "desc": _pick(r, "Descripción de Objeto"), "fecha": _pick(r, "Publicación", "Publicacion")[:16],
                                     "monto": _monto(_pick(r, "cuantía", "cuantia", "valor", "monto")), "est": _pick(r, "Estado")}, tr))
        if out: break
    return out
def _cronograma(pg):
    """Filas [etapa, inicio, fin] de la ficha. La ficha anida tablas, por eso solo se aceptan filas de exactamente 3 celdas, sin repetir."""
    out = []; vistos = set()
    for t in pg.locator("table:visible").all():
        hd = [h.strip().lower() for h in t.locator("thead th").all_text_contents()]
        if "etapa" in hd and any("inicio" in h for h in hd):
            for tr in t.locator("tbody tr").all():
                c = [x.strip() for x in tr.locator("td").all_text_contents()]
                if len(c) == 3 and c[0] and tuple(c) not in vistos: vistos.add(tuple(c)); out.append(c)
    return out
def _filas_docs(pg):
    """[(fila, [nro, etapa, documento, archivo, fecha, acciones])] de la tabla de documentos de la ficha."""
    out = []; vistos = set()
    for tr in pg.locator("table:visible tbody tr").all():
        c = [x.strip() for x in tr.locator("td").all_text_contents()]
        if len(c) == 6 and c[0].isdigit() and tuple(c[:3]) not in vistos: vistos.add(tuple(c[:3])); out.append((tr, c))
    return out
KB = re.compile(r"\(\s*([\d.,]+)\s*(KB|MB)\s*\)", re.I)
def _prioridad(nombre):
    n = nombre.lower()
    if "integrada" in n: return 0
    if "bases" in n and "administrativ" in n: return 1
    if re.search(r"t[eé]rminos de referencia|tdr|especificaciones|resumen ejecutivo|requerimiento", n) and not re.search(r"absoluci|pliego", n): return 2
    return None
def _bajar_docs(pg, carpeta, max_docs=3, max_mb=40):
    filas = _filas_docs(pg); cand = sorted([(p, tr, c) for tr, c in filas if (p := _prioridad(c[2])) is not None], key=lambda x: x[0])
    if any(p == 0 for p, _, _ in cand): cand = [x for x in cand if x[0] != 1]  # si hay Bases Integradas, las administrativas sobran
    docs = []
    for _p, tr, c in cand[:max_docs]:
        try:
            m = KB.search(c[3]); mb = (float(m.group(1).replace(",", "")) / (1024 if m.group(2).upper() == "KB" else 1)) if m else 0
            if mb > max_mb: continue
            enlace = tr.locator("a").filter(has_text=KB).first
            with pg.expect_download(timeout=90000) as dl: enlace.click()
            x = dl.value; nombre = re.sub(r"[^\w.\-]+", "_", x.suggested_filename or (c[2] + ".pdf")); ruta = os.path.join(carpeta, f"{len(docs) + 1}_{nombre}"); x.save_as(ruta); nombre = os.path.basename(ruta)
            docs.append({"n": nombre, "ruta": ruta})
        except Exception: continue
    return docs
def _fecha_fin(c):
    m = re.findall(r"\d{2}/\d{2}/\d{4}", " ".join(c[1:])); return dt.datetime.strptime(m[-1], "%d/%m/%Y").date() if m else None
def estado_desde_ficha(cron, nombres):
    """El listado no trae estado: se deduce del cronograma (¿ya pasó la Buena Pro?) y de los documentos (¿declaratoria de desierto?)."""
    bp = next((_fecha_fin(c) for c in cron if "buena pro" in c[0].lower()), None)
    if any("desiert" in n.lower() for n in nombres): return "Desierto"
    if bp and bp <= dt.date.today(): return "Buena Pro"
    return "Convocado"
def _contratista(texto):
    """La celda puede venir como «RUC-NOMBRE» o solo como nombre."""
    m = re.match(r"^\s*(\d{11})\s*-\s*(.+)$", texto)
    if m: return m.group(2).strip()[:200], m.group(1)
    r = re.search(r"\b\d{11}\b", texto)
    return re.sub(r"\b\d{11}\b", "", texto).strip(" -")[:200] or texto[:200], (r.group(0) if r else None)
def _ganador(pg, ent=""):
    """Abre «Ver contratos» y lee TODOS los contratos (un proceso por ítems puede tener varios contratistas).
    Devuelve el primero como ganador y la lista completa en «contratos». None si aún no hay contratos registrados."""
    try:
        enl = pg.locator("a").filter(has_text=re.compile(r"^\s*Ver contratos\s*$", re.I)).first
        if not enl.count() or not enl.is_visible(): return None
        enl.click(timeout=8000); fin = time.time() + 9
        while time.time() < fin:
            pg.wait_for_timeout(800); contratos = []; vistos = set()
            for t in pg.locator("table:visible").all():
                hd = [h.strip().lower() for h in t.locator("thead th").all_text_contents() if h.strip()]
                ci = next((i for i, h in enumerate(hd) if "contratista" in h), None)
                if ci is None: continue
                mi = next((i for i, h in enumerate(hd) if "monto" in h), None); ni = next((i for i, h in enumerate(hd) if "contrato" in h and "entidad" not in h and "contratista" not in h), None)
                for tr in t.locator("tbody tr").all():
                    if tr.locator("table").count(): continue  # fila envolvente: contiene la tabla anidada
                    c = [x.strip() for x in tr.locator("td").all_text_contents()]
                    if len(c) < len(hd) or re.search(r"no existen|sin datos|no hay", " ".join(c), re.I): continue
                    off = len(c) - len(hd); nombre, ruc = _contratista(c[off + ci])
                    if not nombre or nombre.upper() == (ent or "").upper() or re.match(r"(GOBIERNO REGIONAL|MUNICIPALIDAD|UNIVERSIDAD)", nombre.upper()): continue
                    clave = (nombre, c[off + ni] if ni is not None else "", c[off + mi] if mi is not None else "")
                    if clave in vistos: continue
                    vistos.add(clave); f = re.search(r"\d{2}/\d{2}/\d{4}", " ".join(c))
                    contratos.append({"nombre": nombre, "ruc": ruc, "monto": (_monto(c[off + mi]) or None) if mi is not None else None,
                                      "numero": c[off + ni] if ni is not None else "", "fecha": f.group(0) if f else None})
            if contratos: return {**contratos[0], "contratos": contratos}
    except Exception:
        return None
    return None
def _ficha(pg, tr, carpeta, bajar=True, ent=""):
    """Abre la ficha (se abre en la MISMA pestaña), lee cronograma y documentos. Solo si el proceso sigue abierto baja las bases;
    si ya se otorgó la Buena Pro, lee el contrato (contratista y monto). Devuelve (cronograma, documentos, ganador, nombres de documentos)."""
    os.makedirs(carpeta, exist_ok=True)
    tr.locator(SEL_FICHA).first.click(); pg.wait_for_url(re.compile("fichaSeleccion"), timeout=30000); pg.wait_for_load_state("networkidle"); pg.wait_for_timeout(1500)
    cron = _cronograma(pg); nombres = [c[2] for _t, c in _filas_docs(pg)]; est = estado_desde_ficha(cron, nombres)
    docs = _bajar_docs(pg, carpeta) if (bajar and est == "Convocado") else []
    return cron, docs, (_ganador(pg, ent) if est == "Buena Pro" else None), nombres
def _hacer_busqueda(pg, term, depto, anio, dias):
    F = TABS["sel"][1]; pg.goto(URL, wait_until="networkidle"); _abrir(pg, "sel")
    c = _c(pg, F, "descripcionObjeto"); c.wait_for(state="visible"); c.fill(term)
    try: _menu(pg, F, "anioConvocatoria", anio)
    except Exception: pass
    aplicado = False
    try:  # «Búsqueda Avanzada» viene cerrada: ahí están departamento y fechas
        pg.locator(".ui-fieldset-legend:visible", has_text="Búsqueda Avanzada").first.click(); pg.wait_for_timeout(800)
        if depto: _menu(pg, F, "departamento", depto); aplicado = True
        if dias:
            hoy = dt.date.today(); _fecha(pg, F, "dfechaInicio_input", max(dt.date(int(anio), 1, 1), hoy - dt.timedelta(days=dias))); _fecha(pg, F, "dfechaFin_input", hoy)
    except Exception: pass
    _boton_buscar(pg).click(); pg.wait_for_load_state("networkidle"); _esperar_resultados(pg)
    return aplicado
def buscar(term, depto, anio, quiero=None, carpeta="tmp_bases", headless=True, paginas=3, dump="debug", dias=None):
    """Procesos de selección. quiero(fila)->bool decide a qué procesos se les abre la ficha y se bajan las bases.
    Como la ficha reemplaza el listado, antes de abrir cada una se repite la búsqueda y se vuelve a la misma página de resultados."""
    res = []; pendientes = []
    with sync_playwright() as p:
        b, pg = _contexto(p, headless, accept_downloads=True); pg.set_default_timeout(25000)
        try:
            aplicado = _hacer_busqueda(pg, term, depto, anio, dias)
            if not _parse(pg):
                os.makedirs(dump, exist_ok=True); pg.screenshot(path=f"{dump}/sin_filas.png", full_page=True)
                print("SIN FILAS. Lo que dice la pantalla:", pg.evaluate("() => document.body.innerText.replace(/\\s+/g, ' ').slice(-400)"), "| captura: debug/sin_filas.png")
            for pidx in range(paginas):
                pares = _parse(pg)
                for r, _t in pares: r["dep_aplicado"] = aplicado
                res += [r for r, _t in pares]
                if quiero: pendientes += [(pidx, i, row) for i, (row, _t) in enumerate(pares) if quiero(row)]
                if not _siguiente(pg): break
            for pidx, i, row in pendientes:
                try:
                    _hacer_busqueda(pg, term, depto, anio, dias)
                    for _ in range(pidx): _siguiente(pg)
                    tr = _parse(pg)[i][1]; base = os.path.join(carpeta, re.sub(r"[^\w\-]+", "_", row["nom"]))
                    row["cron"], row["docs"], row["gan"], nombres = _ficha(pg, tr, base, ent=row.get("ent", ""))
                    row["est"] = estado_desde_ficha(row["cron"], nombres)
                    if row["est"] != "Convocado": row["docs"] = []  # ya no hay nada que cotizar: no hace falta guardar las bases
                except Exception as e:
                    row["ficha_error"] = str(e).splitlines()[0][:100]
        except Exception:
            os.makedirs(dump, exist_ok=True)
            pg.screenshot(path=f"{dump}/error.png", full_page=True)
            open(f"{dump}/error.html", "w", encoding="utf-8").write(pg.content())
            raise
        finally:
            b.close()
    return res
def _tabla_generica(pg, claves):
    for t in pg.locator("table").all():
        if not t.is_visible(): continue
        hd = [h.strip() for h in t.locator("thead th").all_text_contents() if h.strip()]
        if len(hd) < 3 or not any(k in " ".join(hd).lower() for k in claves): continue
        filas = []
        for tr in t.locator("tbody tr").all():
            c = [x.strip() for x in tr.locator("td").all_text_contents()]
            if len(c) >= len(hd) - 1 and any(c): filas.append(dict(zip(hd, c)))
        if filas: return filas
    return []
def _otra_pestana(clave, llenar, claves, paginas=3, headless=True, dump="debug"):
    """Abre una pestaña, llena su formulario con llenar(pg, F) y devuelve las filas como {encabezado: texto}."""
    res = []; F = TABS[clave][1]
    with sync_playwright() as p:
        b, pg = _contexto(p, headless); pg.set_default_timeout(25000)
        try:
            pg.goto(URL, wait_until="networkidle"); _abrir(pg, clave); llenar(pg, F)
            _boton_buscar(pg).click(); pg.wait_for_load_state("networkidle"); pg.wait_for_timeout(2500)
            for _ in range(paginas):
                res += _tabla_generica(pg, claves)
                if not _siguiente(pg): break
        except Exception:
            os.makedirs(dump, exist_ok=True); pg.screenshot(path=f"{dump}/error_{clave}.png", full_page=True)
            open(f"{dump}/error_{clave}.html", "w", encoding="utf-8").write(pg.content()); raise
        finally:
            b.close()
    return res
OBRA_RE = re.compile(r"defensa|carretera|trocha|mejoramiento|construcci|saneamiento|rehabilita|puente|camino", re.I)
def buscar_requerimientos(term, dias=60, **k):
    """Difusión de Requerimientos (alerta temprana). El formulario exige elegir el objeto: Servicio u Obra."""
    def llenar(pg, F):
        _c(pg, F, "idDescExpreInteres").fill(term)
        _menu(pg, F, "cbxObjContratacion", "Obra" if OBRA_RE.search(term) else "Servicio")
        hoy = dt.date.today(); _fecha(pg, F, "dfechaInicio_input", hoy - dt.timedelta(days=dias)); _fecha(pg, F, "dfechaFin_input", hoy)
    return _otra_pestana("req", llenar, ("entidad", "descrip", "requerimiento"), **k)
MESES = ["Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"]
def buscar_ocos(entidad, anio, mes, **k):
    """Órdenes de compra y de servicio de una entidad en un mes (este buscador no tiene campo de descripción)."""
    def llenar(pg, F):
        _c(pg, F, "nombreEntidad").fill(entidad)
        _menu(pg, F, "idCmbAnioOCOS", anio)
        try: _menu(pg, F, "idCmbMesOCOS", MESES[int(mes) - 1])
        except Exception: _menu(pg, F, "idCmbMesOCOS", int(mes))
    return _otra_pestana("ocos", llenar, ("entidad", "orden", "proveedor", "contratista"), **k)
if __name__ == "__main__":
    modo = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1] in ("sel", "req", "ocos") else "sel"
    args = sys.argv[2:] if (len(sys.argv) > 1 and sys.argv[1] in ("sel", "req", "ocos")) else sys.argv[1:]
    hoy = dt.date.today()
    if modo == "sel":
        rows = buscar(args[0], args[1] if len(args) > 1 else "", hoy.year, quiero=lambda r: True, headless=False, paginas=1, carpeta="debug/descargas")
        for r in rows:
            print(r["nom"], "|", r["fecha"], "|", r.get("est") or "sin leer", "| ganador:", r.get("gan"), "| etapas:", len(r.get("cron") or []),
                  "| bases:", [d["n"] for d in r.get("docs") or []], "|", r.get("ficha_error") or "")
    elif modo == "req":
        rows = buscar_requerimientos(args[0], headless=False, paginas=1); [print(r) for r in rows[:10]]
    else:
        rows = buscar_ocos(args[0], hoy.year, hoy.month, headless=False, paginas=1); [print(r) for r in rows[:10]]
    print(len(rows), "filas")
