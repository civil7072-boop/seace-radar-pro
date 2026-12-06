import json, re, unicodedata
ADJ_RE = re.compile(r"adjudic|buena pro|consentid|contratad", re.I)
DEFAULT = {"empresa": "Mi empresa", "deptos": ["Cusco", "Apurímac"],
           "equipos": {"volquete": 25, "retroexcavadora": 25, "excavadora": 15, "cargador frontal": 15, "movimiento de tierras": 15, "material excedente": 15},
           "terminos": ["alquiler de volquete", "alquiler de retroexcavadora", "alquiler de maquinaria pesada", "movimiento de tierras", "material excedente",
                        "descolmatación", "mantenimiento camino vecinal", "defensa ribereña", "trocha carrozable", "mejoramiento carretera"], "umbral": 75, "bases": "telegram", "razon": "", "ruc": "", "tel": "", "correo": "", "rnp": "", "fuentes": {"seleccion": True, "menores": True, "requerimientos": True, "mercado": True}}
def norm(s):
    return "".join(c for c in unicodedata.normalize("NFD", (s or "").lower()) if unicodedata.category(c) != "Mn")
OBRA = ["mejoramiento", "construccion", "defensa ribereña", "defensa ribere", "carretera", "trocha", "saneamiento",
        "camino vecinal", "rehabilitacion", "pavimentacion", "puente"]
def evaluar(r, dep, pf):
    t = norm(f"{r['obj']} {r['ent']}")
    pts = sum(w for k, w in pf["equipos"].items() if norm(k) in t)
    alquiler = any(x in t for x in ("alquiler", "arrendamiento", "servicio de maquinaria", "servicio de transporte"))
    obra = any(norm(x) in t for x in OBRA)
    if alquiler: pts += 40
    tipo = "directo" if alquiler or not obra else "sub"
    if tipo == "sub" and obra: pts = int(pts * 0.6) + 30
    if dep in pf["deptos"]: pts += 15
    sc = min(100, pts)
    if sc < 30: return None
    rk = []
    if "emergencia" in t or "24 horas" in t: rk.append(["er", "Posible disponibilidad inmediata o 24 horas"])
    if "combustible" in t: rk.append(["wa", "Menciona combustible: revisa quién lo asume"])
    if not rk: rk.append(["ok", "Sin alertas en el título. Revisa las bases en el SEACE"])
    maq = ", ".join(k.capitalize() for k in pf["equipos"] if norm(k) in t) or "Por confirmar en las bases"
    return {"nom": r["nom"], "ent": r["ent"], "dep": dep, "prov": "", "tipo": tipo, "obj": r["obj"],
            "monto": r["monto"], "fin": r["fecha"], "sc": sc, "est": r.get("est") or "Convocado", "maq": maq,
            "res": r["desc"] or r["obj"], "rk": rk}
