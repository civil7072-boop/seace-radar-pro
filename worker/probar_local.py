"""Prueba TODO el radar en tu laptop, sin Supabase: guarda en el archivo local_db.json y muestra los avisos en pantalla
(o los manda a tu Telegram si pusiste las claves en .env).
Uso:  py -3.12 probar_local.py sel         (procesos de selección)
      py -3.12 probar_local.py menores     (compras menores)
      py -3.12 probar_local.py req         (alertas tempranas)
      py -3.12 probar_local.py sel menores (varias a la vez)
Para volver a empezar de cero, borra el archivo local_db.json."""
import sys, os, json
from dotenv import load_dotenv
load_dotenv()
import sb, scoring, scraper, notify, run
scraper.URL = os.getenv("SEACE_URL", scraper.URL)
ARCH = "local_db.json"
DB = json.load(open(ARCH, encoding="utf-8")) if os.path.exists(ARCH) else {"procesos": {}, "ordenes": {}}
def guardar(): json.dump(DB, open(ARCH, "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
fuentes = {"seleccion": "sel" in sys.argv, "menores": "menores" in sys.argv, "requerimientos": "req" in sys.argv, "mercado": "sel" in sys.argv}
if not any(fuentes.values()): sys.exit(__doc__)
PF = {"deptos": ["Cusco"], "terminos": ["alquiler de volquete", "alquiler de retroexcavadora", "movimiento de tierras"], "fuentes": fuentes, "razon": "Mi empresa", "umbral": 75}
sb.perfil = lambda: PF
sb.conocidos = lambda: {k: {"nom": k, "etapa": v.get("etapa", "convocado"), "tipo": v.get("tipo"), "cron": v.get("cron"), "fuente": v.get("fuente", "seleccion")} for k, v in DB["procesos"].items()}
def insertar(p):
    if p["nom"] in DB["procesos"]: return False
    DB["procesos"][p["nom"]] = p; guardar(); return True
sb.insertar = insertar
sb.actualizar = lambda n, d: (DB["procesos"][n].update(d), guardar())
def orden(o):
    if o["ref"] in DB["ordenes"]: return False
    DB["ordenes"][o["ref"]] = o; guardar(); return True
sb.insertar_orden = orden
sb.log = lambda m: print("  ·", m)
sb.estado = sb.limpiar_logs = sb.compactar = lambda *a, **k: None
_env = notify.enviar
def enviar(t):
    if notify.activo(): return _env(t)
    print("\n========== AVISO QUE LLEGARÍA A TELEGRAM ==========\n" + t + "\n===================================================\n"); return True
notify.enviar = enviar
run.scan()
print(f"\nGuardado en {ARCH}: {len(DB['procesos'])} procesos y {len(DB['ordenes'])} contratos para el Mercado.")
for p in sorted(DB["procesos"].values(), key=lambda x: -x.get("sc", 0))[:12]:
    print(f"  {p.get('sc', 0):>3} % | {p.get('fuente', 'seleccion'):<14} | {p.get('etapa', 'convocado'):<11} | {p['nom']} | {p['obj'][:60]}")
