"""Revisa que lo que se mandó a Buffer sí haya salido en TikTok, Instagram y YouTube, y reintenta lo que falló.

Lo corre el flujo "Revisar Buffer" 40 minutos después de cada publicación (y a mano cuando quieras).
- Lee registro/buffer.json (lo llena ejecutar.py).
- Por cada red: si Buffer dice "sent" → listo. Si dice "error" o la red nunca recibió el post → lo vuelve a mandar
  (hasta 2 reintentos, mientras el video siga en el almacén, que dura 3 días).
- Si algo sigue fallando después de los reintentos, el flujo termina en rojo y GitHub te avisa por correo.
"""
import datetime as dt, json, os, sys

RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, RAIZ)
from motor import buffer  # noqa: E402

RUTA = os.path.join(RAIZ, "registro", "buffer.json")
MAX_REINTENTOS = 2
lineas = []


def out(t):
    print(t, flush=True)
    lineas.append(t)


def main():
    if not buffer.configurado():
        out("⚪ Falta BUFFER_API_KEY; nada que revisar.")
        return 0
    datos = json.load(open(RUTA, encoding="utf-8")) if os.path.exists(RUTA) else []
    if not datos:
        out("Sin publicaciones pendientes de revisar.")
        return 0
    quiero = [s.lower() for s in buffer._cfg().get("canales", ["tiktok", "instagram", "youtube"])]
    ahora = dt.datetime.utcnow()
    graves, conservar = [], []
    for e in datos:
        edad = ahora - dt.datetime.fromisoformat(e["fecha_utc"])
        e.setdefault("intentos", {}); e.setdefault("listo", {})
        for red in quiero:
            if e["listo"].get(red):
                continue
            pid = e["posts"].get(red)
            st, err, link = ("faltante", "Buffer no recibió el post", None)
            if pid:
                try:
                    st, err, link = buffer.estado(pid)
                except Exception as ex:
                    out(f"⚠️ {e['archivo']} · {red}: no pude consultar el post ({ex})")
                    if "post" in str(ex).lower() and "input" in str(ex).lower():
                        out(f"   esquema PostInput: {buffer.esquema('PostInput')}")
                    continue
            if st == "sent":
                e["listo"][red] = link or pid
                out(f"✅ {e['archivo']} · {red}: publicado {link or ''}")
            elif st in ("error", "faltante"):
                n = e["intentos"].get(red, 0)
                if n < MAX_REINTENTOS and e.get("url_video") and edad < dt.timedelta(days=3):
                    hechos, errores = buffer.publicar(e["url_video"], e["textos"], e.get("titulo", ""), avisar=out, solo=[red], portada_ms=e.get("portada_ms", 1500))
                    e["intentos"][red] = n + 1
                    if red in hechos:
                        e["posts"][red] = hechos[red]
                        out(f"🔁 {e['archivo']} · {red}: falló ({err}); reintento {n + 1} enviado")
                    else:
                        out(f"🔁 {e['archivo']} · {red}: falló ({err}); reintento {n + 1} rechazado: {'; '.join(errores)}")
                else:
                    e["listo"][red] = "fallo"
                    graves.append(f"{e['archivo']} · {red}: {err}")
                    out(f"❌ {e['archivo']} · {red}: sigue fallando ({err}). Revísalo en Buffer.")
            else:
                if edad > dt.timedelta(hours=6):
                    out(f"⚠️ {e['archivo']} · {red}: lleva {int(edad.total_seconds() // 3600)} h en estado '{st}'")
                else:
                    out(f"⏳ {e['archivo']} · {red}: {st}")
        terminado = all(e["listo"].get(r) for r in quiero)
        if not terminado or edad < dt.timedelta(days=3):
            conservar.append(e)
    json.dump(conservar, open(RUTA, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    if graves:
        out("### ❌ Requiere atención\n" + "\n".join(f"- {g}" for g in graves))
    return 1 if graves else 0


if __name__ == "__main__":
    try:
        cod = main()
    finally:
        if os.environ.get("GITHUB_STEP_SUMMARY"):
            open(os.environ["GITHUB_STEP_SUMMARY"], "a").write("\n\n".join(lineas) + "\n")
    sys.exit(cod)
