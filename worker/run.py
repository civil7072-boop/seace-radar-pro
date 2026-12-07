"""Uso: python run.py scan   |   python run.py resumen"""
import os, re, sys, shutil, datetime as dt
from dotenv import load_dotenv
load_dotenv()
import sb, scoring, scraper, notify, analyzer, menores, ordenes
TMP = os.path.abspath("tmp_bases")
def safe(s): return re.sub(r"[^\w\-]+", "_", s)
def _antiguo(f, dias=120):
    """Sin columna de estado en el listado, la fecha de publicación es la mejor pista: lo muy viejo ya se resolvió."""
    m = re.search(r"(\d{2})/(\d{2})/(\d{4})", f or "")
    return bool(m) and (dt.date.today() - dt.date(int(m.group(3)), int(m.group(2)), int(m.group(1)))).days > dias
def _bp_pasada(cron):
    """¿Ya pasó la fecha de otorgamiento de la Buena Pro en el cronograma guardado?"""
    for c in cron or []:
        if "buena pro" in c[0].lower():
            f = re.findall(r"\d{2}/\d{2}/\d{4}", " ".join(c[1:]))
            return bool(f) and dt.datetime.strptime(f[-1], "%d/%m/%Y").date() <= dt.date.today()
    return False
def es_adj(r): return bool(scoring.ADJ_RE.search(r.get("est") or ""))
def procesar(r, dep, pf, kn, nuevos):
    k = kn.get(r["nom"]); adj = es_adj(r); gan = r.get("gan") or {}
    if r.get("ficha_error"): sb.log(f"[AVISO] ficha de {r['nom']}: {r['ficha_error']}")
    if k:  # ya lo conocíamos: solo nos interesa si ahora fue adjudicado
        if r.get("est") == "Desierto": sb.actualizar(r["nom"], {"etapa": "desierto", "rev": 2}); kn[r["nom"]] = {**k, "etapa": "desierto"}; return
        if not (adj and k.get("etapa") != "adjudicado"): return
        d = {"est": r.get("est"), "etapa": "adjudicado", "ganador": gan.get("nombre"), "ganador_ruc": gan.get("ruc"),
             "monto_adj": gan.get("monto"), "fecha_adj": gan.get("fecha")}
        if r.get("cron"): d["cron"] = r["cron"]
        sb.actualizar(r["nom"], d); kn[r["nom"]] = {**k, "etapa": "adjudicado"}
        _registrar_orden(r, dep, gan)
        info = {"nom": r["nom"], "obj": r["obj"], "ent": r["ent"], "dep": dep, "monto": r.get("monto") or 0}
        if k.get("tipo") == "sub" and notify.adjudicado(info, gan, pf): sb.log(f"Buena Pro avisada: {r['nom']}")
        return
    dep = dep if r.get("dep_aplicado", True) else ""
    if (r.get("est") == "Desierto" or _antiguo(r.get("fecha"))) and not r.get("solo_mercado"): return
    p = scoring.evaluar(r, dep, pf)
    if not p: return
    if r.get("solo_mercado"):  # proceso viejo: solo sirve para el mercado. Se guarda oculto para no leerlo de nuevo
        p.update(rev=2, etapa="adjudicado", ganador=gan.get("nombre"), ganador_ruc=gan.get("ruc"), monto_adj=gan.get("monto"), fecha_adj=gan.get("fecha"), cron=r.get("cron") or [], docs=[])
        if sb.insertar(p): kn[p["nom"]] = {"nom": p["nom"], "etapa": "adjudicado", "tipo": p["tipo"]}; _registrar_orden(r, dep, gan)
        return
    ia = None; docs = r.get("docs") or []
    if adj:
        p.update(etapa="adjudicado", ganador=gan.get("nombre"), ganador_ruc=gan.get("ruc"), monto_adj=gan.get("monto"), fecha_adj=gan.get("fecha"))
    else:
        txt = analyzer.texto([d["ruta"] for d in docs]) if docs else ""
        if txt:
            try: ia = analyzer.analizar(txt, r, pf)
            except Exception as e: sb.log(f"[AVISO] IA no disponible ({str(e)[:160]}); lectura básica"); ia = analyzer.heuristico(txt)
        elif docs: sb.log(f"[AVISO] {r['nom']}: PDF sin texto legible" + (" (falta instalar el OCR en esta computadora; en GitHub se instala solo)" if analyzer.STATS["sin_ocr"] else " (el OCR no pudo leerlo o se acabó el tiempo)"))
        if txt and analyzer.STATS["ocr"]: sb.log(f"OCR: {analyzer.STATS['ocr']} PDF escaneados leídos ({analyzer.STATS['paginas']} páginas)")
        if ia:
            if ia.get("proveedor"): sb.log(f"IA usada: {ia['proveedor']}")
            if ia.get("score") is not None: p["sc"] = ia["score"]
            p["res"] = ia.get("resumen") or p["res"]; p["rk"] = [[x["nivel"], x["texto"]] for x in ia["riesgos"]]; p["ia"] = ia
        p["docs"] = [{"n": d["n"], "p": ""} for d in docs]
    p["cron"] = r.get("cron") or []
    if sb.insertar(p):
        kn[p["nom"]] = {"nom": p["nom"], "etapa": p.get("etapa", "convocado"), "tipo": p["tipo"], "cron": p["cron"], "fuente": "seleccion"}; nuevos.append((p, ia, gan, docs))
        if adj: _registrar_orden(r, dep, gan)
def _dep(r, pf):
    """Devuelve (departamento de tu lista, descartar). Si la fila no dice el departamento, no se descarta."""
    d = r.get("dep") or ""
    if not d: return "", False
    m = next((x for x in pf["deptos"] if scoring.norm(x) in scoring.norm(d)), "")
    return m, not m
def _menores(pf, kn, nuevos):
    fallos = 0
    for term in pf["terminos"]:
        if fallos >= 3: break
        try: rows = menores.buscar(term); fallos = 0
        except Exception as e: fallos += 1; sb.log(f"[ERROR] menores / {term}: {str(e)[:110]}"); continue
        sb.log(f"[OK] compras menores / {term}: {len(rows)} vigentes o recientes")
        for r in rows:
            if r["nom"] in kn or "vigente" not in scoring.norm(r.get("est", "vigente")): continue
            dep, fuera = _dep(r, pf)
            if fuera: continue
            p = scoring.evaluar(r, dep, pf)
            if not p: continue
            p.update(fuente="menor", est="Vigente", fin=r.get("fin") or "", prov=r.get("prov") or "", dep=dep or r.get("dep") or "", cron=[["Cotización", r.get("ini") or "", r.get("fin") or ""]])
            if sb.insertar(p): kn[p["nom"]] = {"nom": p["nom"], "etapa": "convocado", "tipo": p["tipo"]}; nuevos.append((p, None, {}, []))
def _requerimientos(pf, kn, nuevos, anio):
    fallos = 0
    for term in pf["terminos"]:
        if fallos >= 3: return
        try: rows = scraper.buscar_requerimientos(term); fallos = 0
        except Exception as e: fallos += 1; sb.log(f"[ERROR] requerimientos / {term}: {str(e)[:100]}"); continue
        sb.log(f"[OK] requerimientos / {term}: {len(rows)}")
        for row in rows:
            num = ordenes._pick(row, "n°", "nº", "número", "numero", "nro", "nomenclatura")
            r = {"nom": "REQ-" + num, "ent": ordenes._pick(row, "entidad"), "obj": ordenes._pick(row, "descrip") or ordenes._pick(row, "objeto"), "desc": "",
                 "fecha": ordenes._pick(row, "publica", "fecha")[:16], "monto": 0.0, "est": "Requerimiento"}
            if not num or r["nom"] in kn: continue
            p = scoring.evaluar(r, "", pf)
            if not p: continue
            p.update(fuente="requerimiento", est="Requerimiento", dep="")
            if sb.insertar(p): kn[p["nom"]] = {"nom": p["nom"], "etapa": "convocado", "tipo": p["tipo"]}; nuevos.append((p, None, {}, []))
def _registrar_orden(r, dep, gan):
    """Cada contrato leído en una ficha alimenta la pestaña Mercado: quién contrata, a quién y por cuánto."""
    if not gan or not gan.get("nombre"): return
    desc = r.get("obj") or ""; m = ordenes.MAQ.search(desc)
    for i, c in enumerate(gan.get("contratos") or [gan]):
        monto = c.get("monto") or 0; t, u = ordenes.tarifa(desc, monto)
        sb.insertar_orden({"ref": f"CONT|{r['nom']}|{c.get('numero') or i}", "ent": (r.get("ent") or "")[:200], "dep": dep, "proveedor": c["nombre"][:200], "ruc": c.get("ruc"), "monto": monto,
                           "fecha": (c.get("fecha") or r.get("fecha") or "")[:16], "descr": desc[:500], "tarifa": t, "unidad": u, "maq": m.group(0).lower() if m else "maquinaria"})
def scan():
    sb.verificar()
    sb.estado(True); sb.limpiar_logs(); sb.compactar()
    try: _scan()
    finally: shutil.rmtree(TMP, ignore_errors=True); sb.estado(False)
def _scan():
    pf = {**scoring.DEFAULT, **sb.perfil()}; kn = sb.conocidos(); anio = dt.date.today().year
    nuevos = []; leidos = [0]; mer = [0]; fallos = 0
    sb.log("Inicio de búsqueda en el SEACE")
    fu0 = {**scoring.DEFAULT["fuentes"], **(pf.get("fuentes") or {})}
    for term in (pf["terminos"] if fu0["seleccion"] else []):
        for dep in pf["deptos"]:
            if fallos >= 3: break
            def quiero(r, dep=dep):
                if leidos[0] >= 12: return False
                k = kn.get(r["nom"])
                if k is None and _antiguo(r.get("fecha")):
                    if fu0["mercado"] and mer[0] < 6 and scoring.evaluar(r, dep, pf) is not None: mer[0] += 1; leidos[0] += 1; r["solo_mercado"] = True; return True
                    return False
                ok = scoring.evaluar(r, dep, pf) is not None if k is None else (k.get("etapa") == "convocado" and (k.get("fuente") or "seleccion") == "seleccion" and _bp_pasada(k.get("cron")))
                if ok: leidos[0] += 1
                return ok
            try:
                rows = scraper.buscar(term, dep, anio, quiero=quiero, carpeta=TMP); fallos = 0
            except Exception as e:
                fallos += 1; sb.log(f"[ERROR] {term} / {dep}: {str(e)[:110]}"); continue
            sb.log(f"[OK] {term} / {dep}: {len(rows)} procesos")
            for r in rows:
                try: procesar(r, dep, pf, kn, nuevos)
                except Exception as e: sb.log(f"[ERROR] {r.get('nom')}: {str(e)[:100]}")
    fu = {**scoring.DEFAULT["fuentes"], **(pf.get("fuentes") or {})}
    if fu["menores"]: _menores(pf, kn, nuevos)
    if fu["requerimientos"]: _requerimientos(pf, kn, nuevos, anio)
    avisos = 0; enviados = 0; modo = pf.get("bases", "telegram")
    for p, ia, gan, docs in sorted(nuevos, key=lambda x: -x[0]["sc"]):
        if p.get("etapa") == "adjudicado":
            ok = p["tipo"] == "sub" and notify.adjudicado(p, gan, pf)
        elif p.get("fuente") == "menor":
            ok = p["sc"] >= pf["umbral"] and notify.menor(p, pf)
        elif p.get("fuente") == "requerimiento":
            ok = p["sc"] >= pf["umbral"] and notify.temprana(p, pf)
        else:
            ok = p["sc"] >= pf["umbral"] and (not ia or ia.get("oportunidad") != "no") and notify.alerta(p, ia)
            if ok and modo == "telegram":
                for d in docs: enviados += notify.documento(d["ruta"], f"Bases · {p['nom']}")
        if ok: sb.actualizar(p["nom"], {"avisado": True}); avisos += 1
    sb.log(f"Bases: {enviados} enviadas a Telegram; el resto se eliminó")
    sb.log(f"Fin: {len(nuevos)} nuevos, {avisos} avisos a Telegram")
def vence(p):
    for c in p.get("cron") or []:
        if "oferta" in c[0].lower() or "cotiz" in c[0].lower():
            f = re.findall(r"\d{2}/\d{2}/\d{4}", " ".join(c[1:]))
            if f: return dt.datetime.strptime(f[-1], "%d/%m/%Y").date()
def resumen():
    ps = sb.listar(); hoy = dt.date.today(); L = []
    top = [p for p in ps if p["sc"] >= 60 and p["rev"] == 0 and p["etapa"] != "adjudicado"][:5]
    if top: L.append("☀️ Por revisar hoy\n\n" + "\n\n".join(f"{p['sc']} % · {p['obj'][:90]}\n{p['ent']} · {p['nom']}" for p in top))
    adj = [p for p in ps if p["etapa"] == "adjudicado" and p["rev"] == 0]
    if adj: L.append(f"🏁 {len(adj)} obras con Buena Pro sin revisar: entra a la pestaña Buena Pro")
    ur = [(vence(p), p) for p in ps if p["etapa"] != "adjudicado" and (p["sc"] >= 60 or p["crm"] is not None) and vence(p) and 0 <= (vence(p) - hoy).days <= 3]
    if ur: L.append("⏰ Presentan ofertas en 3 días o menos\n\n" + "\n".join(f"{d:%d/%m} · {p['obj'][:80]} ({p['nom']})" for d, p in sorted(ur, key=lambda x: x[0])))
    if L: notify.enviar("\n\n".join(L))
if __name__ == "__main__":
    {"scan": scan, "resumen": resumen}[sys.argv[1]]()
