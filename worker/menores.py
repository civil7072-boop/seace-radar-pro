"""Compras menores (hasta 8 UIT) en el Buscador Público de Contratos Menores, la app nueva del SEACE.
No conocemos su estructura interna, así que captura las respuestas JSON que la propia página recibe y las interpreta por nombres de campo.
Calibrar: python menores.py descubrir volquete   (abre el navegador, muestra qué datos llegan y guarda debug/menores_*.json)"""
import re, os, sys, json, unicodedata, datetime as dt
from playwright.sync_api import sync_playwright
URL = "https://prod6.seace.gob.pe/buscador-publico/"
TOK = {"nom": ("nomenclatura", "numerocontrat", "nrocontrat", "numero", "codigo"), "ent": ("entidad",),
       "obj": ("descripcion", "requerimiento", "detalle"), "tipo": ("tipoobjeto", "objeto"),
       "ini": ("fechainicio", "inicio"), "fin": ("fechafin", "fincotiz", "fechalimite", "cierre", "fin"),
       "est": ("estado",), "dep": ("region", "departamento"), "prov": ("provincia",)}
def nk(s): return re.sub(r"[^a-z]", "", "".join(c for c in unicodedata.normalize("NFD", str(s).lower()) if unicodedata.category(c) != "Mn"))
def plano(d, pre=""):
    out = {}
    for k, v in d.items():
        if isinstance(v, dict): out.update(plano(v, pre + str(k)))
        elif not isinstance(v, list): out[pre + str(k)] = v
    return out
def campo(f, clave):
    for t in TOK[clave]:
        for k, v in f.items():
            if t in nk(k) and v not in (None, ""): return v
    return None
def fecha(v):
    if v in (None, ""): return ""
    try:
        if isinstance(v, (int, float)): return (dt.datetime.fromtimestamp(v / 1000 if v > 1e11 else v, dt.timezone.utc) - dt.timedelta(hours=5)).strftime("%d/%m/%Y %H:%M")
        s = str(v)
        if re.match(r"\d{4}-\d{2}-\d{2}", s): return dt.datetime.fromisoformat(s.replace("Z", "+00:00").replace(" ", "T")[:19]).strftime("%d/%m/%Y %H:%M")
        return s[:16]
    except Exception: return str(v)[:16]
def lista(j):
    mejor = []
    def rec(x):
        nonlocal mejor
        if isinstance(x, list):
            if x and all(isinstance(i, dict) for i in x) and len(x) > len(mejor): mejor = x
            for i in x: rec(i)
        elif isinstance(x, dict):
            for v in x.values(): rec(v)
    rec(j); return mejor
def fila(d):
    f = plano(d); r = {c: campo(f, c) for c in TOK}
    if not r["nom"] or not (r["obj"] or r["ent"]): return None
    return {"nom": str(r["nom"]), "ent": str(r["ent"] or ""), "obj": str(r["obj"] or r["tipo"] or ""), "desc": str(r["obj"] or ""),
            "fecha": fecha(f.get("fechaPublicacion") or campo(f, "ini")), "ini": fecha(r["ini"]), "fin": fecha(r["fin"]), "monto": 0.0,
            "est": str(r["est"] or "Vigente"), "dep": str(r["dep"] or ""), "prov": str(r["prov"] or ""), "tipo_obj": str(r["tipo"] or "")}
def _dom(pg):
    out = []
    for b in pg.get_by_text(re.compile(r"^\s*Cotizar\s*$")).all():
        try:
            t = b.locator("xpath=ancestor::*[4]").inner_text(timeout=2000); L = [x.strip() for x in t.splitlines() if x.strip()]
            nom = next((x for x in L if re.search(r"[A-Z]{2,}.*\d", x) and len(x) < 60), None)
            fs = re.findall(r"\d{2}/\d{2}/\d{4}(?:\s+\d{1,2}:\d{2})?", t)
            if nom: out.append({"nom": nom, "ent": next((x for x in L if x != nom and x.isupper() and len(x) > 8), ""),
                                "obj": max(L, key=len), "desc": "", "fecha": "", "ini": fs[0] if fs else "", "fin": fs[-1] if fs else "", "monto": 0.0, "est": "Vigente", "dep": "", "prov": "", "tipo_obj": ""})
        except Exception: continue
    return out
def buscar(term, paginas=3, headless=True, dump="debug", mostrar=False):
    cap = []; filas = {}
    with sync_playwright() as p:
        b = p.chromium.launch(headless=headless); pg = b.new_page(viewport={"width": 1400, "height": 1000}); pg.set_default_timeout(25000)
        def resp(r):
            try:
                if "json" in (r.headers.get("content-type") or "") and r.request.resource_type in ("xhr", "fetch"): cap.append({"url": r.url, "json": r.json()})
            except Exception: pass
        pg.on("response", resp)
        try:
            pg.goto(URL, wait_until="networkidle")
            caja = pg.get_by_role("textbox").first; caja.fill(term); caja.press("Enter")
            for i in range(paginas):
                pg.wait_for_load_state("networkidle"); pg.wait_for_timeout(1500)
                sig = pg.get_by_role("button", name=re.compile(r"siguiente|next|›|»", re.I))
                if i == paginas - 1 or not sig.count() or not sig.first.is_enabled(): break
                sig.first.click()
            for c in cap:
                for d in lista(c["json"]):
                    f = fila(d)
                    if f: filas[f["nom"]] = f
            if not filas: filas = {f["nom"]: f for f in _dom(pg)}
            if mostrar or not filas:
                os.makedirs(dump, exist_ok=True); json.dump(cap, open(f"{dump}/menores_{nk(term)}.json", "w", encoding="utf-8"), ensure_ascii=False, default=str)
                pg.screenshot(path=f"{dump}/menores.png", full_page=True)
        finally:
            b.close()
    if mostrar:
        print("Endpoints JSON capturados:"); [print(" ", c["url"][:140], "→", len(lista(c["json"])), "registros", list(lista(c["json"])[0].keys())[:12] if lista(c["json"]) else "") for c in cap]
    return list(filas.values())
if __name__ == "__main__":
    t = sys.argv[2] if len(sys.argv) > 2 and sys.argv[1] == "descubrir" else (sys.argv[1] if len(sys.argv) > 1 else "volquete")
    rows = buscar(t, paginas=1, headless=False, mostrar=True)
    for r in rows[:8]: print(r)
    print(len(rows), "compras menores leídas")
