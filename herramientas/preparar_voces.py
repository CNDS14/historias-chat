"""Genera con anticipación las voces naturales de los próximos guiones de la cola (Chatterbox es lento en CPU).

python herramientas/preparar_voces.py [N]     # N = cuántos guiones de la cola preparar (por defecto 4 = dos días)
Deja el audio en cache_voz/; publicar lo usa y, si falta algo, ese video sale con Piper.
"""
import glob, os, sys, time
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
os.environ.pop("NOCTEXTO_VOZ_SOLO_CACHE", None)
import json
from motor import producir, voz_natural

n = int(sys.argv[1]) if len(sys.argv) > 1 else 4
if not producir._voces_naturales():
    sys.exit("Voces naturales desactivadas o Chatterbox no disponible.")
cola = sorted(glob.glob(os.path.join(RAIZ, "guiones", "cola", "*.json")))[:n]
fallos = 0
for ruta in cola:
    t0 = time.time()
    g = json.load(open(ruta, encoding="utf-8"))
    try:
        vel = 1.12
        for _ in range(4):               # mismas velocidades que producir(): así quedan en caché exactamente las mismas líneas
            L = producir.construir(g, vel)
            if L["dur"] <= producir.MAX_DUR:
                break
            vel *= min(1.25, L["dur"] / producir.MAX_DUR + 0.02)
        print(f"✅ {os.path.basename(ruta)} · {L['dur']:.1f} s de video · {time.time() - t0:.0f} s", flush=True)
    except Exception as e:               # un guion con problema no frena a los demás; ese video saldrá con Piper
        fallos += 1
        print(f"⚠️ {os.path.basename(ruta)}: {e}", flush=True)
# limpieza: lo que nadie ha usado en 12 días
viejo = time.time() - 12 * 86400
borrados = [f for f in glob.glob(os.path.join(voz_natural.CACHE, "*.npy")) if os.path.getmtime(f) < viejo]
for f in borrados:
    os.remove(f)
print(f"caché: {len(glob.glob(os.path.join(voz_natural.CACHE, '*.npy')))} líneas, {len(borrados)} borradas")
if fallos == len(cola) and cola:
    sys.exit("Ningún guion se pudo preparar.")
