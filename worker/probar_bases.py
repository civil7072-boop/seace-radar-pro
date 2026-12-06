"""Lee un PDF de bases/TDR y muestra lo que la IA entiende de él.
Uso:  py -3.12 probar_bases.py "debug\\descargas\\NOMBRE_DEL_ARCHIVO.pdf"
Necesita al menos una clave de IA en el archivo .env (por ejemplo GEMINI_API_KEY)."""
import sys, json, os
from dotenv import load_dotenv
load_dotenv()
import analyzer, scoring
if len(sys.argv) < 2: sys.exit(__doc__)
txt = analyzer.texto([sys.argv[1]])
print("Texto leído:", len(txt), "caracteres |", analyzer.STATS)
if not txt: sys.exit("El PDF no tiene texto legible (¿escaneado? el OCR hace falta: en GitHub se instala solo).")
ias = analyzer.disponibles(); print("IA configuradas:", ias or "ninguna (solo habrá lectura básica)")
try:
    r = analyzer.analizar(txt, {"nom": "PRUEBA", "ent": "ENTIDAD DE PRUEBA", "obj": "ALQUILER DE VOLQUETE"}, {**scoring.DEFAULT})
except Exception as e:
    sys.exit(f"Todas las IA fallaron: {e}")
print("\nIA que respondió:", r.get("proveedor", "lectura básica")); print(json.dumps(r, ensure_ascii=False, indent=1))
