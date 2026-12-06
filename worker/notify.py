import os, httpx
def _ids(): return [x.strip() for x in os.getenv("TELEGRAM_CHAT_ID", "").split(",") if x.strip()]
def activo(): return bool(os.getenv("TELEGRAM_TOKEN") and _ids())
def enviar(texto):
    if not activo(): return False
    ok = False
    for cid in _ids():
        try:
            r = httpx.post(f"https://api.telegram.org/bot{os.getenv('TELEGRAM_TOKEN')}/sendMessage",
                           json={"chat_id": cid, "text": texto[:4000], "disable_web_page_preview": True}, timeout=20)
            ok = ok or r.status_code == 200
        except Exception: pass
    return ok
def _url(): return os.getenv("PUBLIC_URL", "")
def alerta(p, ia=None):
    tipo = "Alquiler directo" if p["tipo"] == "directo" else "Subcontrato"
    ia = ia or {}; L = [f"🚜 Oportunidad {p['sc']} % · {tipo}", "", p["obj"][:300], f"{p['ent']} · {p['dep']}"]
    if ia.get("motivo"): L += ["", f"👉 {ia['motivo']}"]
    for k, t in (("cantidad", "Piden"), ("lugar", "Lugar"), ("plazo", "Plazo"), ("pago", "Pago")):
        if ia.get(k): L.append(f"{t}: {ia[k]}")
    for r in ia.get("riesgos", [])[:3]: L.append({"er": "🔴", "wa": "🟠", "ok": "🟢"}[r["nivel"]] + " " + r["texto"])
    if p["nom"].upper().startswith("DIRECTA"): L += ["", "⚠️ Contratación directa: la entidad suele elegir al proveedor. Confirma en las bases si reciben otras ofertas."]
    L += ["", f"Monto: S/ {p['monto']:,.0f}", f"Proceso: {p['nom']}", f"Ver en el sistema: {_url()}"]
    return enviar("\n".join(L))
def adjudicado(p, gan, pf):
    gan = gan or {}; eq = ", ".join(pf["equipos"].keys())
    L = ["🏁 Buena Pro en tu zona: ofrece tu maquinaria", "", p["obj"][:300], f"{p['ent']} · {p['dep']}",
         f"Ganador: {gan.get('nombre') or 'no se pudo leer, míralo en el SEACE'}" + (f" · RUC {gan['ruc']}" if gan.get("ruc") else ""),
         f"Monto: S/ {(gan.get('monto') or p['monto']):,.0f}", *([("También contrató a: " + ", ".join(c["nombre"] for c in gan["contratos"][1:4]))] if len(gan.get("contratos") or []) > 1 else []), f"Proceso: {p['nom']}", "",
         "Mensaje listo para enviarle:",
         f"Buenos días. Soy de {pf['empresa']}, alquiler de maquinaria pesada en Cusco. Vimos que obtuvieron la Buena Pro de {p['nom']}. "
         f"Contamos con {eq} disponibles de inmediato. ¿Podemos enviarles una cotización?", "", f"Ver en el sistema: {_url()}"]
    return enviar("\n".join(L))
def documento(ruta, pie):
    """Manda un PDF al Telegram (límite de 50 MB de Telegram)."""
    if not activo() or os.path.getsize(ruta) > 49 * 1024 * 1024: return False
    data = open(ruta, "rb").read(); ok = False
    for cid in _ids():
        try:
            r = httpx.post(f"https://api.telegram.org/bot{os.getenv('TELEGRAM_TOKEN')}/sendDocument", data={"chat_id": cid, "caption": pie[:900]},
                           files={"document": (os.path.basename(ruta), data)}, timeout=120)
            ok = ok or r.status_code == 200
        except Exception: pass
    return ok
def menor(p, pf):
    L = [f"⏱️ Compra menor para cotizar · {p['sc']} %", "", p["obj"][:300], f"{p['ent']} · {p.get('dep') or ''}", f"Cotizaciones hasta: {p['fin'] or 'ver en el SEACE'}", f"Proceso: {p['nom']}"]
    if pf.get("rnp") != "si": L += ["", "⚠️ Para cotizar necesitas RNP vigente. Confirma que cubra servicios."]
    L += ["", "Cotiza dentro del SEACE: busca el número y pulsa «Cotizar»", "https://prod6.seace.gob.pe/buscador-publico/", f"Ver en el sistema: {_url()}"]
    return enviar("\n".join(L))
def temprana(p, pf):
    return enviar("\n".join(["🔭 Alerta temprana: una entidad publicó un requerimiento", "", p["obj"][:300], f"{p['ent']} · {p.get('dep') or ''}", f"Número: {p['nom']}", "",
                            "Aún no es convocatoria. Es buen momento para preparar documentos y formular consultas.", f"Ver en el sistema: {_url()}"]))
