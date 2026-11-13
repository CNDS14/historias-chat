"""Una corrida del sistema: toma el siguiente guion de la cola, produce el video y lo publica.

Lo llama GitHub Actions dos veces al día. Localmente:
  python ejecutar.py              # produce y publica (si hay credenciales y config lo permite)
  python ejecutar.py --prueba     # solo produce, no publica ni mueve nada
  python ejecutar.py --metricas   # actualiza registro/metricas.csv
"""
import csv, datetime as dt, glob, json, os, shutil, sys, traceback

RAIZ = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, RAIZ)
from motor import almacen, buffer, facebook, producir, telegram, tiktok  # noqa: E402

COLA = os.path.join(RAIZ, "guiones", "cola")
PUB = os.path.join(RAIZ, "guiones", "publicados")
FALLO = os.path.join(RAIZ, "guiones", "fallidos")
REG = os.path.join(RAIZ, "registro", "publicaciones.csv")
MET = os.path.join(RAIZ, "registro", "metricas.csv")
SAL = os.path.join(RAIZ, "salida")
DIAS_METRICAS = 7   # métricas de Buffer: solo se vuelven a pedir los posts de esta última semana
CAMPOS = ["fecha_utc", "archivo", "id", "serie", "parte", "genero", "duracion_s", "video_id", "url", "estado", "tiktok", "telegram", "buffer"]


def log(*a):
    print(*a, flush=True)


def config():
    return json.load(open(os.path.join(RAIZ, "config.json"), encoding="utf-8"))


def registros():
    if not os.path.exists(REG):
        return []
    return list(csv.DictReader(open(REG, encoding="utf-8")))


def anotar(fila):
    nuevo = not os.path.exists(REG)
    with open(REG, "a", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=CAMPOS)
        if nuevo:
            w.writeheader()
        w.writerow({k: fila.get(k, "") for k in CAMPOS})


def resumen(texto):
    """Escribe en el resumen visible de la corrida de GitHub Actions."""
    ruta = os.environ.get("GITHUB_STEP_SUMMARY")
    log(texto)
    if ruta:
        open(ruta, "a", encoding="utf-8").write(texto + "\n")


def corrida(prueba=False, respaldo=False):
    cfg = config()
    if not cfg.get("activo", True):
        resumen("⏸️ Sistema en pausa (config.json → activo: false). No se hizo nada.")
        return 0
    publicar = cfg.get("modo", "publicar") == "publicar" and not prueba
    if publicar:
        # Turnos fijos (UTC). Cada turno publica una sola vez, aunque el disparo llegue tarde
        # (GitHub retrasa sus horarios) o llegue dos veces (reloj de Supabase + respaldo de GitHub).
        ahora = dt.datetime.utcnow()
        turnos = []
        for hm in cfg.get("turnos_utc", ["19:05", "02:05"]):
            h, m = map(int, hm.split(":"))
            t = ahora.replace(hour=h, minute=m, second=0, microsecond=0)
            turnos.append(t if t <= ahora else t - dt.timedelta(days=1))
        turno = max(turnos) - dt.timedelta(minutes=10)
        fechas = [dt.datetime.fromisoformat(r["fecha_utc"]) for r in registros() if r["estado"] in ("publicado", "sin facebook")]
        if any(f > turno for f in fechas):
            resumen(f"Este turno (desde {turno:%d/%m %H:%M} UTC) ya se publicó. Se omite.")
            return 0
        # Un disparo que llega muy tarde (respaldo de GitHub, horas después) ya no publica: soltaría el video
        # a deshoras (p. ej. 2–3 a. m. en México) y además empujaría al turno siguiente.
        if ahora - turno > dt.timedelta(hours=cfg.get("tolerancia_turno_h", 3)):
            resumen(f"Disparo tardío ({ahora:%H:%M} UTC, turno {turno + dt.timedelta(minutes=10):%H:%M}). Se omite.")
            return 0
        # Separación mínima entre dos videos (antes era «máx. 2 en 20 h», que con un video tardío
        # bloqueaba el turno de las 02:05 y dejaba todo corrido para siempre).
        if any(f > ahora - dt.timedelta(hours=4) for f in fechas):
            resumen("Hubo una publicación hace menos de 4 h. Se omite.")
            return 0
    cola = sorted(glob.glob(os.path.join(COLA, "*.json")))
    if not cola:
        resumen("⚠️ La cola de guiones está vacía. Falta que corra la escritura semanal.")
        return 1
    for ruta in cola[:2]:          # si el primero falla, intenta con el siguiente
        nombre = os.path.basename(ruta)
        try:
            mp4, meta = producir.producir(ruta, SAL, avisar=log)
            if not publicar:
                resumen(f"🎬 Producido (sin publicar): {nombre} · {meta['duracion']} s")
                return 0
            g = json.load(open(ruta, encoding="utf-8"))
            # destinos: cada uno se usa si tiene sus secretos; el guion se consume si al menos uno funcionó
            vid = url = ""
            fb_ok = tt = tg = None
            if os.environ.get("FB_PAGE_TOKEN"):
                try:
                    vid, url, est = facebook.publicar_reel(mp4, meta["descripcion"], avisar=log)
                    fb_ok = True
                    jpg = os.path.splitext(mp4)[0] + ".jpg"
                    if cfg.get("facebook_foto", True) and os.path.exists(jpg):
                        try:   # la portada como foto en el muro: da actividad a la página y lleva al reel
                            post = facebook.publicar_foto(jpg, producir.texto_foto(g, url))
                            log(f"foto en el muro de Facebook: {post}")
                        except Exception as e:
                            resumen(f"⚠️ Facebook no aceptó la foto de portada de {nombre}: {e}")
                except facebook.ErrorFacebook as e:
                    fb_ok = False
                    resumen(f"❌ Facebook respondió con error en {nombre}: {e}")
            bf = {}
            if buffer.configurado() and almacen.configurado():
                try:
                    url_pub = almacen.subir(mp4)
                    textos = {"tiktok": producir.texto_tiktok(g), "instagram": meta["descripcion"],
                              "youtube": meta["descripcion"]}
                    bf, err = buffer.publicar(url_pub, textos, producir.titulo_youtube(g), avisar=log, portada_ms=meta.get("portada_ms", 1500))
                    for x in err:
                        resumen(f"⚠️ Buffer: {x}")
                    pendiente_buffer(nombre, url_pub, textos, producir.titulo_youtube(g), bf, meta.get("portada_ms", 1500))
                except Exception as e:
                    resumen(f"⚠️ Buffer no recibió {nombre}: {e}")
            if tiktok.configurado() and "tiktok" not in bf:   # borradores solo si Buffer no publicó en TikTok
                try:
                    tt = tiktok.subir_borrador(mp4, avisar=log)
                except Exception as e:
                    resumen(f"⚠️ TikTok no recibió {nombre}: {e}")
            if telegram.configurado():
                try:
                    telegram.enviar(mp4, producir.texto_tiktok(g) + (f"\n\nFacebook: {url}" if url else ""))
                    tg = "enviado"
                except Exception as e:
                    resumen(f"⚠️ Telegram no recibió {nombre}: {e}")
            if not (fb_ok or tt or tg or bf):
                if fb_ok is None and not tiktok.configurado() and not telegram.configurado() and not buffer.configurado():
                    resumen("⚠️ No hay ningún destino configurado (Facebook, TikTok o Telegram). Revisa los secretos.")
                return 2
            g["_publicacion"] = dict(video_id=vid, url=url, tiktok=tt, fecha_utc=dt.datetime.utcnow().isoformat(timespec="seconds"),
                                     voces=meta["voces"], fondo=meta["fondo"], tema=meta["tema"])
            os.makedirs(PUB, exist_ok=True)
            json.dump(g, open(os.path.join(PUB, nombre), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            os.remove(ruta)
            anotar(dict(fecha_utc=g["_publicacion"]["fecha_utc"], archivo=nombre, id=meta["id"], serie=meta["serie"],
                        parte=meta["parte"], genero=meta["genero"], duracion_s=meta["duracion"], video_id=vid, url=url,
                        estado="publicado" if fb_ok else "sin facebook", tiktok=tt or bf.get("tiktok", ""), telegram=tg or "",
                        buffer=" ".join(f"{k}:{v}" for k, v in bf.items())))
            destinos = ", ".join([x for x, ok in (("Facebook", fb_ok), ("TikTok (borradores)", tt), ("Telegram", tg)) if ok]
                                 + [f"{k} (Buffer)" for k in bf])
            resumen(f"✅ **{meta['serie']}** parte {meta['parte']} · {meta['duracion']} s → {destinos} {url}")
            return 0
        except facebook.ErrorFacebook as e:
            # problema de cuenta/token: no tiene caso quemar más guiones
            resumen(f"❌ Facebook respondió con error y no se publicó {nombre}: {e}")
            return 2
        except Exception as e:
            os.makedirs(FALLO, exist_ok=True)
            shutil.move(ruta, os.path.join(FALLO, nombre))
            open(os.path.join(FALLO, nombre + ".error.txt"), "w").write(traceback.format_exc())
            anotar(dict(fecha_utc=dt.datetime.utcnow().isoformat(timespec="seconds"), archivo=nombre, estado=f"fallo: {e}"[:120]))
            resumen(f"⚠️ {nombre} falló al producirse ({e}); se movió a guiones/fallidos y se intenta el siguiente.")
    return 1


def pendiente_buffer(nombre, url_video, textos, titulo, posts, portada_ms=1500):
    """Deja anotado lo que se mandó a Buffer para que herramientas/revisar_buffer.py confirme y reintente."""
    ruta = os.path.join(RAIZ, "registro", "buffer.json")
    datos = json.load(open(ruta, encoding="utf-8")) if os.path.exists(ruta) else []
    datos.append(dict(archivo=nombre, fecha_utc=dt.datetime.utcnow().isoformat(timespec="seconds"), url_video=url_video,
                      textos=textos, titulo=titulo, posts=posts, intentos={}, listo={}, portada_ms=portada_ms))
    json.dump(datos, open(ruta, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def limpiar_almacen():
    if almacen.configurado():
        try:
            n = almacen.limpiar(avisar=log)
            if n:
                log(f"Almacén: {n} videos viejos borrados")
        except Exception as e:
            log(f"aviso: limpieza del almacén falló: {e}")


def comentarios_facebook(filas):
    """Anota los comentarios de los reels de Facebook para que Adrian los conteste a mano (sin bots).
    Columna respuestas = 0 significa que nadie le ha contestado todavía."""
    salida, pendientes = [], 0
    for r in filas:
        try:
            cs = facebook.comentarios(r["video_id"])
        except Exception as e:
            log(f"aviso: comentarios de {r['id']}: {e}")
            continue
        for c in cs:
            salida.append({"fecha_utc": c.get("created_time", ""), "serie": r["serie"], "parte": r["parte"],
                           "comentario": (c.get("message") or "").replace("\n", " ")[:300],
                           "respuestas": c.get("comment_count", 0), "enlace": c.get("permalink_url") or r.get("url", "")})
            pendientes += not c.get("comment_count")
    campos = ["fecha_utc", "serie", "parte", "comentario", "respuestas", "enlace"]
    with open(os.path.join(RAIZ, "registro", "comentarios_facebook.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=campos)
        w.writeheader()
        w.writerows(sorted(salida, key=lambda x: x["fecha_utc"], reverse=True))
    resumen(f"💬 Facebook: {len(salida)} comentarios, {pendientes} sin respuesta (registro/comentarios_facebook.csv).")


def actualizar_metricas():
    filas = [r for r in registros() if r["estado"] == "publicado" and r["video_id"]]
    if not filas:
        log("Sin publicaciones todavía.")
        return 0
    datos, claves = [], set()
    for r in filas[-120:]:
        m = facebook.metricas(r["video_id"])
        fila = {"fecha_utc": r["fecha_utc"], "id": r["id"], "serie": r["serie"], "parte": r["parte"], "genero": r["genero"],
                "duracion_s": r["duracion_s"], "video_id": r["video_id"], **m}
        claves.update(m)
        datos.append(fila)
    campos = ["fecha_utc", "id", "serie", "parte", "genero", "duracion_s", "video_id"] + sorted(claves)
    with open(MET, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=campos)
        w.writeheader()
        w.writerows(datos)
    resumen(f"📊 Métricas de Facebook actualizadas de {len(datos)} reels.")
    comentarios_facebook(filas[-30:])
    for d in datos[-5:]:
        resumen("Facebook · " + d["serie"] + f" p{d['parte']}: " + ", ".join(f"{k}={v}" for k, v in d.items() if k not in campos[:7]))
    if buffer.configurado():
        # Cada post es una llamada a la API de Buffer y el límite es por cliente: si se piden todos los posts en cada
        # corrida, la cuenta se queda sin cupo y las publicaciones de las 19:05 y 02:05 fallan con "Too many requests".
        # Solo se refrescan los posts de los últimos DIAS_METRICAS días; los demás conservan su última lectura buena.
        ruta_redes = os.path.join(RAIZ, "registro", "metricas_redes.csv")
        previas = {}
        if os.path.exists(ruta_redes):
            with open(ruta_redes, encoding="utf-8") as fh:
                for x in csv.DictReader(fh):
                    if not x.get("error"):
                        previas[x["post_id"]] = {k: v for k, v in x.items()
                                                 if k not in ("fecha_utc", "id", "serie", "parte", "genero", "red", "post_id") and v != ""}
        limite = (dt.datetime.utcnow() - dt.timedelta(days=DIAS_METRICAS)).isoformat()
        sin_cupo = False
        bfilas, bclaves = [], set()
        for r in registros()[-120:]:
            for par in (r.get("buffer") or "").split():
                red, pid = par.split(":", 1)
                if sin_cupo or (r["fecha_utc"] < limite and pid in previas):
                    m = previas.get(pid) or {"error": "sin leer (Buffer sin cupo)"}
                else:
                    try:
                        m = buffer.metricas(pid)
                    except Exception as e:
                        if "too many requests" in str(e).lower():
                            sin_cupo = True       # no seguir gastando: se queda la última lectura buena
                            resumen("⚠️ Buffer sin cupo de API: se dejan las métricas anteriores.")
                        m = previas.get(pid) or {"error": str(e)[:200]}
                fila = {"fecha_utc": r["fecha_utc"], "id": r["id"], "serie": r["serie"], "parte": r["parte"], "genero": r["genero"],
                        "red": red, "post_id": pid, **m}
                bclaves.update(m)
                bfilas.append(fila)
                resumen(f"{red} · {r['serie']} p{r['parte']}: " + ", ".join(f"{k}={v}" for k, v in m.items()))
        if bfilas:
            bc = ["fecha_utc", "id", "serie", "parte", "genero", "red", "post_id"] + sorted(bclaves)
            with open(os.path.join(RAIZ, "registro", "metricas_redes.csv"), "w", newline="", encoding="utf-8") as fh:
                w = csv.DictWriter(fh, fieldnames=bc)
                w.writeheader()
                w.writerows(bfilas)
    return 0


if __name__ == "__main__":
    if "--metricas" in sys.argv:
        sys.exit(actualizar_metricas())
    codigo = corrida(prueba="--prueba" in sys.argv, respaldo="--respaldo" in sys.argv)
    limpiar_almacen()
    sys.exit(codigo)
