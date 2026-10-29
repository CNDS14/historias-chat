"""Guion (JSON) -> video 9:16 listo para reel, portada y texto de publicación.

python -m motor.producir guiones/cola/xxx.json salida/
"""
import hashlib, json, os, random, subprocess, sys, time
from PIL import Image
from . import audio, chat, fondo, marca, voz

FPS = 30
MAX_DUR = 88.0           # la API de reels acepta hasta 90 s
VOCES = {
    "m": ["es_MX-claude-high", "es_MX-ald-medium", "es_ES-davefx-medium"],
    "f": ["es_AR-daniela-high", "es_ES-sharvard-medium:1"],
}


def _semilla(gid):
    return int(hashlib.md5(gid.encode()).hexdigest()[:8], 16)


NATURALES = {"f": ["sofia", "joven_f", "madura"], "m": ["andres", "joven_m", "grave"]}


_FORZAR_PIPER = False


def _voces_naturales():
    if _FORZAR_PIPER:
        return False
    try:
        cfg = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "config.json"), encoding="utf-8"))
    except Exception:
        cfg = {}
    if cfg.get("voces") != "natural":
        return False
    from . import voz_natural
    return voz_natural.disponible()


def _elegir_voces(g, r):
    gy = g.get("yo", {}).get("voz", "f")
    gc = g.get("contacto", {}).get("voz", "m")
    if _voces_naturales():
        # la misma voz en todas las partes de una serie; "timbre" en yo/contacto elige una voz del banco
        rs = random.Random(_semilla(g.get("serie") or g["id"]))
        ty, tc = g.get("yo", {}).get("timbre"), g.get("contacto", {}).get("timbre")
        vy = ty if ty in NATURALES.get(gy, []) else NATURALES[gy][0]
        if tc in NATURALES.get(gc, []) and tc != vy:
            vc = tc
        else:
            libres = [v for v in NATURALES[gc] if v != vy]
            vc = libres[0] if gc != gy else rs.choice(libres)
        return "nat:" + vy, "nat:" + vc
    vy = r.choice(VOCES[gy])
    opciones = [v for v in VOCES[gc] if v != vy] or VOCES[gc]
    return vy, r.choice(opciones)


def _horas(inicio, n, r):
    h, m = map(int, inicio.split(":"))
    out = []
    for i in range(n):
        out.append(f"{h:02d}:{m:02d}")
        if r.random() < 0.35:
            m += r.choice([1, 1, 2, 3])
            h, m = (h + m // 60) % 24, m % 60
    return out


def construir(g, velocidad=1.12):
    """Arma la línea de tiempo y el audio. Devuelve (items, eventos, mezcla, duración)."""
    r = random.Random(_semilla(g["id"]))
    vy, vc = _elegir_voces(g, r)
    vis = g.get("visual", {})
    # el celular se ve igual en todas las partes de una serie (mismo chat); el fondo sí cambia en cada video
    rs = random.Random(_semilla(g.get("serie") or g["id"]))
    tema = vis.get("tema") or rs.choice(["noche", "rosa"] if g.get("genero") == "drama" else ["noche", "verde", "claro"])
    tel = chat.Telefono(tema, g["contacto"]["nombre"], g.get("hora", "23:4" + str(r.randint(0, 9))), g["gancho"], g.get("parte"))
    msgs = g["mensajes"]
    horas = _horas(g.get("hora", "21:15"), len(msgs), r)
    pistas = []                     # (t, señal, vol)
    items, typing_iv, entradas, finales = [], [], [], []
    # sonido de marca: tres notas que abren cada video (se aprende a reconocer el canal de oído)
    pistas.append((0.0, marca.sonido(), 0.42))
    t = 0.5
    avance = None
    pico = _pico(g)
    if pico is not None:
        # avance: el momento más fuerte de la historia abre el video (los primeros 3 s deciden si la gente se queda);
        # luego "Minutos antes…" y el chat empieza desde el principio
        k, m = pico
        mio = m["de"] == "yo"
        a = voz.nivelar(voz.sintetizar(m["texto"], vy if mio else vc, velocidad * 1.02, m.get("emocion")))
        fin = 0.3 + len(a) / voz.SR + 0.55
        av_items = [dict(t_in=0.25, tipo="msg", lado=m["de"], mio=mio, h0=0, texto=m["texto"], voz_fin=0.3 + len(a) / voz.SR,
                         img=(lambda tt, m=m, mio=mio: tel.burbuja(-1, m["texto"], mio, horas[k])))]
        pistas.append((0.25, audio.sfx_enviar() if mio else audio.sfx_recibir(), 0.9))
        pistas.append((0.3, a, 1.0))
        pistas.append((fin - 0.35, audio.sfx_rebobinar(), 0.55))
        avance = dict(items=av_items, fin=fin)
        t = fin + 0.45
    else:
        # gancho narrado
        a = voz.nivelar(voz.sintetizar(g.get("gancho_voz", g["gancho"]), vy, velocidad))
        pistas.append((t, a, 1.0))
        t += len(a) / voz.SR + 0.3
    # cada personaje habla a su propio ritmo
    vel_de = {"yo": velocidad * r.uniform(0.97, 1.03), "ellos": velocidad * r.uniform(0.97, 1.05)}
    # con voces naturales la voz ya llena el tiempo: se escribe más rápido y se respira menos entre mensajes
    nat = vy.startswith("nat:")
    k_esc, k_pausa = (0.6, 0.5) if nat else (1.0, 1.0)
    prev = None
    for i, m in enumerate(msgs):
        de = m["de"]
        txt = m["texto"]
        if de == "sistema":
            items.append(dict(t_in=t, tipo="sis", lado="sis", mio=False, texto=txt, img=(lambda tt, s=txt: tel.sistema(s))))
            pistas.append((t, audio.sfx_recibir() * 0.4, 1.0))
            t += 0.95
            prev = "sistema"
            continue
        mio = de == "yo"
        rafaga = prev == de                       # varios mensajes seguidos de la misma persona
        if mio:
            ti = min(1.1, max(0.4, 0.25 + 0.022 * len(txt))) * (0.7 if rafaga else 1.0) * k_esc
            entradas.append((t, t + ti, txt))
            pistas.append((t, audio.sfx_teclas(ti, i), 1.0))
            t += ti
            h0 = 0
        else:
            if rafaga:
                tt = r.uniform(0.3, 0.5) + 0.006 * len(txt)
            else:
                tt = min(1.6, max(0.6, 0.55 + 0.011 * len(txt) + r.uniform(-0.1, 0.25)))
            tt = max(0.35, tt * k_esc)
            # empieza a escribir mientras aún se escucha el mensaje anterior, como en un chat real
            inicio = t - (0.3 if prev is not None else 0)
            items.append(dict(t_in=inicio, t_out=inicio + tt, tipo="typing", lado="ellos", mio=False,
                              img=(lambda x: tel.escribiendo())))
            typing_iv.append((inicio, inicio + tt))
            t = inicio + tt
            h0 = tel.escribiendo().height
        factor = 1.0
        if "!" in txt or (sum(c.isupper() for c in txt) > 0.5 * max(1, sum(c.isalpha() for c in txt))):
            factor = 1.07                          # grito o emoción: más rápido
        elif "..." in txt or "…" in txt:
            factor = 0.95                          # duda: más lento
        a = voz.nivelar(voz.sintetizar(txt, vy if mio else vc, vel_de[de] * factor, m.get("emocion")))
        dur_voz = len(a) / voz.SR
        t_del = t + dur_voz + 0.6 if m.get("eliminar") else None
        items.append(dict(t_in=t, tipo="msg", lado=de, mio=mio, h0=h0, texto=txt, eliminar=bool(m.get("eliminar")), voz_fin=t + 0.1 + dur_voz,
                          img=(lambda tt, i=i, m=m, mio=mio, td=t_del:
                               tel.burbuja(i, m["texto"], mio, horas[i], eliminado=(td is not None and tt >= td)))))
        pistas.append((t, audio.sfx_enviar() if mio else audio.sfx_recibir(), 0.8 if rafaga else 0.9))
        pistas.append((t + 0.1, a, 1.0))
        pausa = (0.18 if rafaga else 0.26) * k_pausa
        if txt.rstrip().endswith(("...", "…")):
            pausa += 0.3
        t += 0.1 + dur_voz + pausa + (0.9 if m.get("eliminar") else 0)
        if m.get("pausa"):
            t += float(m["pausa"])
        prev = de
    # cierre: termina en el punto más alto, con una sola acción concreta
    c = cierre_de(g)
    continua = c["continua"]
    if continua:   # el contacto vuelve a escribir: la respuesta queda para la siguiente parte
        items.append(dict(t_in=t - 0.2, tipo="typing", lado="ellos", mio=False, img=(lambda x: tel.escribiendo())))
        typing_iv.append((t - 0.2, 1e9))
    t_final = t + 0.3
    a = voz.nivelar(voz.sintetizar(c["voz"], vy, velocidad))
    pistas.append((t_final + 0.35, a, 1.0))
    dur = t_final + max(2.6, 0.35 + len(a) / voz.SR + 0.8)
    estado_base = g["contacto"].get("estado", "en línea")
    return dict(tel=tel, items=items, typing=typing_iv, entradas=entradas, pistas=pistas, dur=dur,
                t_final=t_final, cierre=c, estado=estado_base, voces=(vy, vc), tema=tema, r=r, avance=avance)


def _pico(g):
    """Mensaje que abre el video como avance: el campo "avance" del guion (número de mensaje, desde 1, o false)
    o, si no hay, el último mensaje de una persona (el pico donde termina la parte)."""
    av = g.get("avance", True)
    if av is False:
        return None
    msgs = g["mensajes"]
    personas = [k for k, m in enumerate(msgs) if m["de"] in ("yo", "ellos") and len(m["texto"]) <= 90]
    if not personas:
        return None
    if isinstance(av, int) and not isinstance(av, bool) and 1 <= av <= len(msgs) and msgs[av - 1]["de"] != "sistema":
        return av - 1, msgs[av - 1]
    if int(g.get("parte") or 1) < int(g.get("de_partes") or 1):
        k = personas[-1]                     # parte intermedia: el cliffhanger con que termina
    else:                                    # última parte: un giro de en medio, sin regalar el final
        borr = [k for k in personas if msgs[k].get("eliminar")]
        k = borr[0] if borr else min(personas, key=lambda j: abs(j - len(msgs) * 0.6))
    return k, msgs[k]


def efecto_avance(cuadro, t, av):
    """Avance: el mensaje pico en grande sobre el celular apagado y desaturado; al final, destello y "Minutos antes…"."""
    from PIL import ImageDraw, ImageEnhance, ImageFilter
    fin = av["fin"]
    if t < fin:
        k = min(1, t / 0.25)
        cuadro = ImageEnhance.Color(cuadro).enhance(1 - 0.45 * k)
        cuadro = Image.blend(cuadro, Image.new("RGB", cuadro.size, (40, 0, 8)), 0.3 * k)
        it = av["items"][0]
        u = (t - it["t_in"]) / 0.35
        if u > 0:
            b = it["img"](t)
            esc = 1.75 * (0.6 + 0.4 * min(1, u)) * (1 + 0.03 * max(0, t - it["t_in"] - 0.35))
            esc = min(esc, 990 / b.width)
            bb = b.resize((int(b.width * esc), int(b.height * esc)), Image.LANCZOS)
            x, y = (cuadro.width - bb.width) // 2, 900 - bb.height // 2
            sombra = Image.new("RGBA", cuadro.size, (0, 0, 0, 0))
            ImageDraw.Draw(sombra).rounded_rectangle([x + 10, y + 18, x + bb.width + 10, y + bb.height + 18], 40, fill=(0, 0, 0, 160))
            cuadro = Image.alpha_composite(cuadro.convert("RGBA"), sombra.filter(ImageFilter.GaussianBlur(18)))
            cuadro.alpha_composite(bb, (x, y))
            cuadro = cuadro.convert("RGB")
    u = t - (fin - 0.25)
    if u > 0:
        if u < 0.25:   # destello de rebobinado
            cuadro = Image.blend(cuadro, Image.new("RGB", cuadro.size, (255, 255, 255)), 0.55 * (1 - abs(u - 0.12) / 0.13))
        a = min(1, u / 0.15) * min(1, max(0, (1.15 - u) / 0.3))
        if a > 0:
            capa = Image.new("RGBA", cuadro.size, (0, 0, 0, 0))
            d = ImageDraw.Draw(capa)
            f = marca.display(70, b"Black")
            txt = "Minutos antes…"
            w = d.textlength(txt, font=f)
            x, y = (cuadro.width - w) / 2, 880
            d.rounded_rectangle([x - 46, y - 30, x + w + 46, y + 110], 30, fill=(13, 11, 24, int(225 * a)))
            d.text((x, y), txt, font=f, fill=marca.AMBAR + (int(255 * a),))
            cuadro = Image.alpha_composite(cuadro.convert("RGBA"), capa).convert("RGB")
    return cuadro


def aviso_parte(cuadro, g, t):
    """Partes 2+: "Parte N · la parte 1 está en el perfil", para quien llega a la mitad de la serie."""
    from PIL import ImageDraw
    a = min(1, max(0, (t - 0.2) / 0.3)) * min(1, max(0, (4.5 - t) / 0.4))
    if a <= 0:
        return cuadro
    capa = Image.new("RGBA", cuadro.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(capa)
    f = marca.display(34, b"Bold")
    txt = f"Parte {g['parte']} · la parte 1 está en el perfil"
    w = d.textlength(txt, font=f)
    x, y = (cuadro.width - w) / 2, 610
    d.rounded_rectangle([x - 30, y - 18, x + w + 30, y + 56], 37, fill=marca.AMBAR + (int(240 * a),))
    d.text((x, y), txt, font=f, fill=(13, 11, 24, int(255 * a)))
    return Image.alpha_composite(cuadro.convert("RGBA"), capa).convert("RGB")


def cierre_de(g):
    """Normaliza el bloque "final" del guion (acepta el formato viejo titulo/sub)."""
    f = g.get("final", {})
    parte, total = int(g.get("parte") or 1), int(g.get("de_partes") or g.get("parte") or 1)
    continua = parte < total
    opciones = f.get("opciones") or []
    accion = f.get("accion") or ("comentar" if len(opciones) >= 2 else "seguir")
    pregunta = f.get("pregunta") or f.get("titulo") or "¿Tú qué harías?"
    siguiente = f.get("siguiente") or (f"Parte {parte + 1}, mañana" if continua else "")
    if f.get("voz"):
        dicho = f["voz"]
    elif accion == "comentar":
        dicho = f"{pregunta} Comenta uno o dos."
    else:
        dicho = f"{pregunta} {siguiente}." if siguiente else pregunta
    return dict(pregunta=pregunta, accion=accion, opciones=opciones, siguiente=siguiente, voz=dicho,
                continua=continua, parte=parte, total=total)


def texto_publicacion(g):
    """Texto del post (Facebook, Instagram, YouTube). La primera línea es lo único que se ve sin tocar
    "ver más", así que va el gancho; luego la intriga y una pregunta concreta que invite a comentar."""
    c = cierre_de(g)
    partes = [g["gancho"], g.get("descripcion", "")]
    if c["accion"] == "comentar" and len(c["opciones"]) >= 2:
        partes.append(f"{c['pregunta']} 👇 Comenta 1 si: {c['opciones'][0]} · 2 si: {c['opciones'][1]}")
    else:
        partes.append(f"{c['pregunta']} Te leo en los comentarios 👇")
    if c["total"] > 1:
        linea = f"Parte {c['parte']} de {c['total']} · {g.get('serie', '')}".strip(" ·")
        if c["parte"] > 1:
            linea += "\n📌 ¿Llegaste a la mitad? La parte 1 está en el perfil."
        if c["continua"]:
            linea += f"\n👉 La parte {c['parte'] + 1} sale mañana a esta misma hora. Sigue a {marca.usuario()} para no perdértela."
        partes.append(linea)
    tags = " ".join([marca.hashtag()] + [h for h in g.get("hashtags", []) if h.lower() != marca.hashtag().lower()][:5])
    return "\n\n".join([p for p in partes if p] + ([tags] if tags else []))


def texto_foto(g, url_reel=""):
    """Post de foto en la página de Facebook (la portada del reel): la pregunta abierta y el enlace al reel."""
    c = cierre_de(g)
    lineas = [g["gancho"], g.get("descripcion", "")]
    if url_reel:
        lineas.append(f"El chat completo, aquí 👉 {url_reel}")
    lineas.append(f"{c['pregunta']} 👇")
    return "\n\n".join(x for x in lineas if x)


def producir(ruta_guion, salida, avisar=print):
    g = json.load(open(ruta_guion, encoding="utf-8"))
    os.makedirs(salida, exist_ok=True)
    global _FORZAR_PIPER
    _FORZAR_PIPER = False
    for _intento in range(2):
        try:
            vel = 1.12
            for _ in range(4):
                L = construir(g, vel)
                if L["dur"] <= MAX_DUR:
                    break
                vel *= min(1.25, L["dur"] / MAX_DUR + 0.02)
            break
        except Exception as e:
            if type(e).__name__ != "FaltaVoz" or _FORZAR_PIPER:
                raise
            avisar(f"voces naturales sin preparar ({e}); este video sale con Piper")
            _FORZAR_PIPER = True
    if L["dur"] > MAX_DUR:
        raise ValueError(f"Guion demasiado largo: {L['dur']:.1f}s aun acelerando la voz")
    r = L["r"]
    vis = g.get("visual", {})
    estilo = vis.get("fondo") or r.choice(list(fondo.ESTILOS))
    paleta = vis.get("paleta") or r.choice(list(fondo.PALETAS))
    bg = fondo.crear(estilo, _semilla(g["id"]), paleta)
    sil = None
    if g.get("formato") == "siluetas":   # novela de siluetas: escenas dibujadas + el chat en primer plano
        from . import siluetas
        sil = siluetas.Render(g, L)
        estilo, paleta = "siluetas", sil.descripcion
    base = g["id"]
    wav = os.path.join(salida, base + ".wav")
    mp4 = os.path.join(salida, base + ".mp4")
    # audio
    mz = audio.Mezcla(L["dur"])
    amb = "suspenso" if g.get("genero") == "suspenso" else "drama"
    mz.poner(audio.base_musical(L["dur"], amb, _semilla(g["id"])), 0, 0.075)
    for (t, s, v) in L["pistas"]:
        mz.poner(s, t, v)
    mz.poner(audio.sfx_enviar(), L["t_final"] + 0.25, 0.5)
    mz.guardar(wav, L["dur"])
    # video
    n = int(L["dur"] * FPS)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "1080x1920", "-r", str(FPS),
           "-i", "-", "-i", wav, "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-maxrate", "5M", "-bufsize", "10M", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", mp4]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    t0 = time.time()
    portada = None
    t_portada = min(L["t_final"] * 0.45, 25)
    for i in range(n):
        t = i / FPS
        estado = L["estado"]
        if any(a <= t < b for a, b in L["typing"]):
            estado = "escribiendo…"
        entrada = ""
        for (a, b, txt) in L["entradas"]:
            if a <= t < b:
                entrada = txt[: max(1, int(len(txt) * (t - a) / (b - a)))]
        final = None
        if t >= L["t_final"]:
            final = (min(1, (t - L["t_final"]) / 0.35), L["cierre"])
        av = L.get("avance")
        def capa_chat(t=t, estado=estado, entrada=entrada, final=final, av=av):
            if av and t < av["fin"]:
                return L["tel"].render(t, [], L["estado"], "", None)
            return L["tel"].render(t, L["items"], estado, entrada, final)
        if sil is not None:
            cuadro = sil.cuadro(t, capa_chat)
        else:
            capa = capa_chat()
            cuadro = bg.frame(t).resize((1080, 1920), Image.BILINEAR)
            cuadro.paste(capa, (0, 0), capa)
        if av and t < av["fin"] + 0.9:
            cuadro = efecto_avance(cuadro, t, av)
        if g.get("parte", 1) > 1 and t < 4.5:
            cuadro = aviso_parte(cuadro, g, t)
        p.stdin.write(cuadro.tobytes())
        if portada is None and t >= t_portada:
            portada = cuadro.copy()
    p.stdin.close()
    if p.wait() != 0:
        raise RuntimeError("ffmpeg falló")
    os.remove(wav)
    portada.convert("RGB").save(os.path.join(salida, base + ".jpg"), quality=88)
    desc = texto_publicacion(g)
    meta = dict(id=g["id"], serie=g.get("serie"), parte=g.get("parte"), genero=g.get("genero"), duracion=round(L["dur"], 1),
                descripcion=desc, voces=L["voces"], tema=L["tema"], fondo=f"{estilo}/{paleta}",
                render_s=round(time.time() - t0, 1), portada_ms=int(t_portada * 1000))
    json.dump(meta, open(os.path.join(salida, base + ".json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    avisar(f"OK {mp4} · {L['dur']:.1f}s · render {meta['render_s']}s · {estilo}/{paleta}/{L['tema']}")
    return mp4, meta


if __name__ == "__main__":
    producir(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "salida")


def texto_tiktok(g):
    """Texto para TikTok: corto, con la pregunta del cierre y hashtags de búsqueda del formato."""
    c = cierre_de(g)
    lineas = [g["gancho"]]
    if c["total"] > 1:
        lineas.append(f"Parte {c['parte']}/{c['total']} · {g.get('serie', '')}" + (" · la parte 1 está en el perfil" if c["parte"] > 1 else ""))
    if c["accion"] == "comentar" and len(c["opciones"]) >= 2:
        lineas.append(f"{c['pregunta']} 1: {c['opciones'][0]} · 2: {c['opciones'][1]}")
    else:
        lineas.append(f"{c['pregunta']} La parte {c['parte'] + 1} sale mañana.")
    genero = "#suspenso #terror" if g.get("genero") == "suspenso" else "#drama #chisme"
    lineas.append(f"{marca.hashtag()} #historiasdechat #historias {genero}")      # TikTok vía Buffer: máx 5 hashtags
    return "\n".join(lineas)


def titulo_youtube(g):
    """Título para YouTube Shorts: el gancho sin emojis, con la parte si es serie."""
    from .texto import sin_emojis
    c = cierre_de(g)
    t = sin_emojis(g["gancho"])
    if c["total"] > 1:
        t += f" (Parte {c['parte']}/{c['total']})"
    return (t + " #shorts")[:100]
