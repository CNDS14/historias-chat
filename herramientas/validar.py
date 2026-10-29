"""Revisa los guiones de la cola antes de que entren a producción.

python herramientas/validar.py            # revisa toda la cola
python herramientas/validar.py archivo.json
Sale con código 1 si algo no pasa.
"""
import glob, json, os, re, sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COLA = os.path.join(RAIZ, "guiones", "cola")
PUB = os.path.join(RAIZ, "guiones", "publicados")
NOMBRE_RE = re.compile(r"^\d{4}_[a-z0-9-]+\.json$")
# regionalismos que no se entienden igual en todo el mundo hispano (la marca es internacional)
REGIONAL = re.compile(r"\b(neta|carnal|chelas?|g[üu]ey|wey|depa|refri|bur[óo]|ahorita|la libre|raspados?|licenciad[ao]|chamba|"
                      r"padr[íi]simo|no manches|chido|che|boludo|pibe|guay|mola|t[íi]o\b(?! [A-ZÁÉÍÓÚ])|vale,|parce|parcero|chimba|"
                      r"pesos|d[óo]lares|euros|soles|bol[íi]vares|enganche|quincena)\b", re.I)
CIUDADES = re.compile(r"\b(Durango|Monterrey|Guadalajara|CDMX|Torre[óo]n|Mazatl[áa]n|Bogot[áa]|Medell[íi]n|Lima|Madrid|"
                      r"Buenos Aires|Santiago|Caracas|Miami|Canc[úu]n|Puebla)\b")
LADA = re.compile(r"\+\d{1,3}\s?\d")
PROHIBIDO = re.compile(r"\b(whatsapp|messenger|instagram|tiktok|telegram|iphone|samsung|coca[- ]?cola|oxxo|bimbo)\b", re.I)


try:
    NATURAL = json.load(open(os.path.join(RAIZ, "config.json"), encoding="utf-8")).get("voces") == "natural"
except Exception:
    NATURAL = False


def estimar_duracion(g):
    t = 0.6 + len(g["gancho"]) / 15
    for m in g["mensajes"]:
        if m["de"] == "sistema":
            t += 1.1
        else:
            t += 1.15 + len(m["texto"]) / 15.5 + (0.7 if m.get("eliminar") else 0)
    return t + 3.3


def revisar(ruta, ids_usados):
    e = []
    nombre = os.path.basename(ruta)
    if not NOMBRE_RE.match(nombre):
        e.append("nombre de archivo: debe ser NNNN_id.json (minúsculas, guiones)")
    try:
        g = json.load(open(ruta, encoding="utf-8"))
    except Exception as x:
        return [f"JSON inválido: {x}"], None
    for k in ("id", "serie", "parte", "genero", "gancho", "contacto", "yo", "mensajes", "final", "descripcion", "hashtags"):
        if k not in g:
            e.append(f"falta '{k}'")
    if e:
        return e, g
    if g["id"] in ids_usados:
        e.append(f"id repetido: {g['id']}")
    if g["genero"] not in ("drama", "suspenso"):
        e.append("genero debe ser drama o suspenso")
    if len(g["gancho"]) > 70:
        e.append(f"gancho de {len(g['gancho'])} caracteres (máx 70)")
    if g["contacto"].get("voz") not in ("m", "f") or g["yo"].get("voz") not in ("m", "f"):
        e.append("voz de contacto y yo: 'm' o 'f'")
    msgs = g["mensajes"]
    if not 10 <= len(msgs) <= 26:
        e.append(f"{len(msgs)} mensajes (entre 10 y 26)")
    for i, m in enumerate(msgs):
        if m.get("de") not in ("yo", "ellos", "sistema"):
            e.append(f"mensaje {i + 1}: 'de' inválido")
        if len(m.get("texto", "")) > 140:
            e.append(f"mensaje {i + 1}: {len(m['texto'])} caracteres (máx 140)")
        if PROHIBIDO.search(m.get("texto", "")):
            e.append(f"mensaje {i + 1}: menciona una marca o app real")
        for rx, que in ((REGIONAL, "regionalismo o moneda"), (CIUDADES, "ciudad real"), (LADA, "lada de país")):
            hallado = rx.search(m.get("texto", ""))
            if hallado:
                e.append(f"mensaje {i + 1}: {que} '{hallado.group(0)}' (la marca es para todo el mundo hispano)")
    if msgs and msgs[0]["de"] == "sistema":
        e.append("el primer mensaje no puede ser de sistema")
    textos = " ".join([g["gancho"], g["descripcion"], g["contacto"].get("nombre", "")])
    for rx, que in ((REGIONAL, "regionalismo o moneda"), (CIUDADES, "ciudad real"), (LADA, "lada de país")):
        hallado = rx.search(textos)
        if hallado:
            e.append(f"gancho, descripción o contacto: {que} '{hallado.group(0)}'")
    if PROHIBIDO.search(g["gancho"] + " " + g["descripcion"]):
        e.append("gancho o descripción mencionan una marca o app real")
    d = estimar_duracion(g)
    tope = 76 if NATURAL else 84     # con voces naturales el video real dura ~1.14 × lo estimado
    if d > tope:
        e.append(f"duración estimada {d:.0f} s (máx {tope}): recorta mensajes")
    f = g["final"]
    if not isinstance(g.get("de_partes"), int) or not 1 <= g["parte"] <= g["de_partes"] <= 4:
        e.append("de_partes: entero de 1 a 4, y parte <= de_partes")
    elif not f.get("pregunta"):
        e.append("final.pregunta es obligatoria")
    else:
        if len(f["pregunta"]) > 36:
            e.append(f"final.pregunta de {len(f['pregunta'])} caracteres (máx 36)")
        if re.search(r"qué harías t[uú]", f["pregunta"], re.I):
            e.append("final.pregunta genérica: pregunta algo concreto de esta historia")
        if g["parte"] < g["de_partes"]:
            if not f.get("siguiente") or len(f["siguiente"]) > 38:
                e.append("parte intermedia: final.siguiente obligatorio (máx 38) que anuncie qué se verá mañana")
        else:
            ops = f.get("opciones", [])
            if f.get("accion") != "comentar" or len(ops) != 2 or any(len(o) > 16 for o in ops):
                e.append("parte final: accion 'comentar' con 2 opciones de máx 16 caracteres")
    if g.get("formato", "chat") not in ("chat", "siluetas"):
        e.append("formato: 'chat' o 'siluetas'")
    for quien, lugar in (g.get("siluetas") or {}).items():
        if quien not in ("yo", "contacto") or lugar not in ("cuarto", "sala", "cocina", "calle", "oficina", "porche"):
            e.append(f"siluetas.{quien}: lugar '{lugar}' no existe (cuarto, sala, cocina, calle, oficina, porche)")
    if len(g["hashtags"]) > 6:
        e.append("máximo 6 hashtags")
    return e, g


def main(rutas=None):
    usados = set()
    for p in glob.glob(os.path.join(PUB, "*.json")):
        try:
            usados.add(json.load(open(p, encoding="utf-8"))["id"])
        except Exception:
            pass
    rutas = rutas or sorted(glob.glob(os.path.join(COLA, "*.json")))
    malos = 0
    for r in rutas:
        errores, g = revisar(r, usados)
        if g:
            usados.add(g.get("id"))
        if errores:
            malos += 1
            print(f"✗ {os.path.basename(r)}")
            for x in errores:
                print(f"   - {x}")
        else:
            d = estimar_duracion(g)
            print(f"✓ {os.path.basename(r)} · ~{d:.0f} s" + (f" (video real ~{d * 1.14:.0f} s con voces naturales)" if NATURAL else ""))
    print(f"\n{len(rutas) - malos}/{len(rutas)} guiones listos")
    return 1 if malos else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
