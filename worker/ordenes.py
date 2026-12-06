"""Órdenes de compra y de servicio: quién contrata maquinaria, a quién y a qué precio (incluye compras de hasta S/ 44,000)."""
import re
MAQ = re.compile(r"volquete|retroexcavadora|excavadora|cargador|maquinaria|motoniveladora|rodillo|tractor|camion|camión", re.I)
UN = [(r"(\d{1,3}(?:,\d{3})+|\d+(?:[.,]\d+)?)\s*(?:horas?|hrs?|h\.?\s?m\.?|hm)\b", "hora", (30, 1500)),
      (r"(\d{1,3}(?:,\d{3})+|\d+(?:[.,]\d+)?)\s*viajes?\b", "viaje", (20, 2000)),
      (r"(\d{1,3}(?:,\d{3})+|\d+(?:[.,]\d+)?)\s*d[ií]as?\b", "día", (200, 8000)),
      (r"(\d{1,3}(?:,\d{3})+|\d+(?:[.,]\d+)?)\s*(?:meses|mes)\b", "mes", (3000, 200000))]
def _num(s): return float(s.replace(",", "")) if re.fullmatch(r"\d{1,3}(?:,\d{3})+", s) else float(s.replace(",", "."))
def tarifa(desc, monto):
    """Tarifa implícita = monto / cantidad que aparece en la descripción. Es una estimación, no un precio publicado."""
    if not monto or monto <= 0: return None, None
    for rx, u, (lo, hi) in UN:
        m = re.search(rx, desc or "", re.I)
        if m:
            n = _num(m.group(1))
            if n > 0 and lo <= monto / n <= hi: return round(monto / n, 2), u
    return None, None
def _pick(row, *keys):
    for k, v in row.items():
        if any(x in k.lower() for x in keys): return v
    return ""
def _monto(s):
    m = re.sub(r"[^\d.]", "", (s or "").replace(",", ""))
    try: return float(m)
    except ValueError: return 0.0
def normalizar(row, dep):
    desc = _pick(row, "descrip", "objeto", "bien", "servicio"); txt = " ".join(str(v) for v in row.values())
    if not MAQ.search(desc or txt): return None
    ent = _pick(row, "entidad"); num = _pick(row, "orden", "número", "numero", "nro")
    if not num or not ent: return None
    monto = _monto(_pick(row, "monto", "total", "importe")); t, u = tarifa(desc, monto)
    ruc = re.search(r"\b\d{11}\b", txt)
    return {"ref": f"{ent[:40]}|{num}", "ent": ent[:200], "dep": dep, "proveedor": _pick(row, "proveedor", "razón", "razon", "contratista")[:200],
            "ruc": ruc.group(0) if ruc else None, "monto": monto, "fecha": _pick(row, "fecha")[:16], "descr": (desc or "")[:500],
            "tarifa": t, "unidad": u, "maq": (MAQ.search(desc or txt).group(0).lower())}
