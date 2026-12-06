"""Cliente mínimo de Supabase (REST). El worker usa la clave de servicio, que NUNCA va en la página web."""
import os, httpx, datetime as dt
from urllib.parse import quote
def _u(): return os.environ["SUPABASE_URL"].rstrip("/")
def _h(extra=None):
    k = os.environ["SUPABASE_SERVICE_KEY"]
    return {"apikey": k, "Authorization": f"Bearer {k}", "Content-Type": "application/json", **(extra or {})}
def _r(m, path, **kw):
    h = _h(kw.pop("h", None)); r = httpx.request(m, f"{_u()}/rest/v1/{path}", headers=h, timeout=40, **kw); r.raise_for_status(); return r
def perfil():
    rows = _r("GET", "perfil?id=eq.1&select=data").json(); return rows[0]["data"] if rows else {}
def conocidos():
    out = {}; n = 0
    while True:
        rows = _r("GET", f"procesos?select=nom,est,etapa,tipo,sc,cron,fuente&order=nom&limit=1000&offset={n}").json()
        out.update({r["nom"]: r for r in rows}); n += 1000
        if len(rows) < 1000: return out
def insertar(p):
    return bool(_r("POST", "procesos", json=p, h={"Prefer": "resolution=ignore-duplicates,return=representation"}).json())
def actualizar(nom, d): _r("PATCH", f"procesos?nom=eq.{quote(nom, safe='')}", json=d)
def listar(): return _r("GET", "procesos?select=nom,obj,ent,sc,rev,crm,etapa,cron&rev=lt.2&order=sc.desc&limit=400").json()
def log(m):
    print(m)
    try: _r("POST", "logs", json={"msg": m[:300]})
    except Exception: pass
def limpiar_logs():
    f = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=3)).isoformat()
    try: _r("DELETE", f"logs?ts=lt.{quote(f, safe='')}")
    except Exception: pass
def estado(corriendo):
    d = {"id": 1, "corriendo": corriendo}
    if not corriendo: d["ultima"] = dt.datetime.now(dt.timezone.utc).isoformat()
    try: _r("POST", "estado", json=d, h={"Prefer": "resolution=merge-duplicates"})
    except Exception: pass
def subir(ruta, destino):
    k = os.environ["SUPABASE_SERVICE_KEY"]
    with open(ruta, "rb") as f:
        r = httpx.post(f"{_u()}/storage/v1/object/bases/{destino}", content=f.read(), timeout=120,
                       headers={"apikey": k, "Authorization": f"Bearer {k}", "Content-Type": "application/pdf", "x-upsert": "true"})
    r.raise_for_status()
def compactar(dias=45):
    """Libera espacio: a los procesos viejos sin seguimiento les quita lo pesado, pero conserva el número para no repetirlos."""
    f = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=dias)).isoformat()
    try: _r("PATCH", f"procesos?visto=lt.{quote(f, safe='')}&crm=is.null&ia=not.is.null", json={"ia": None, "res": None, "cron": [], "docs": [], "rk": []})
    except Exception: pass
def insertar_orden(o):
    return bool(_r("POST", "ordenes", json=o, h={"Prefer": "resolution=ignore-duplicates,return=representation"}).json())
def mercado_hace_horas():
    r = _r("GET", "estado?id=eq.1&select=mercado").json(); m = r and r[0].get("mercado")
    return None if not m else (dt.datetime.now(dt.timezone.utc) - dt.datetime.fromisoformat(m.replace("Z", "+00:00"))).total_seconds() / 3600
def set_mercado():
    try: _r("POST", "estado", json={"id": 1, "mercado": dt.datetime.now(dt.timezone.utc).isoformat()}, h={"Prefer": "resolution=merge-duplicates"})
    except Exception: pass
def entidades_objetivo(n=8):
    """Entidades que han publicado procesos relevantes para ti: ahí se mira qué órdenes de maquinaria emiten."""
    rows = _r("GET", "procesos?select=ent&sc=gte.60&etapa=eq.convocado&order=visto.desc&limit=80").json(); out = []
    for r in rows:
        if r.get("ent") and r["ent"] not in out: out.append(r["ent"])
    return out[:n]
