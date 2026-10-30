"""Telenovela de golpe con personajes ilustrados por IA: "El boleto de los lunes", parte 1.
Uso: python personajes/montaje_boleto_p1.py [--prev]  (necesita las 7 escenas en personajes/escenas_boleto_p1/)
Escenas (PNG 9:16) + Ken Burns con easing + zoom triple con acorde + subtítulos + tarjeta de cierre."""
import math, os, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

RAIZ = "/home/claude/historias-chat"
sys.path.insert(0, RAIZ)
from motor import voz, audio, marca  # noqa: E402

W, H, FPS = 1080, 1920, 30
AQUI = os.path.join(RAIZ, "salida")
ESC = os.path.join(RAIZ, "personajes", "escenas_boleto_p1")
FUENTES = os.path.join(RAIZ, "fuentes")
ELLA, EL = "nat:sofia", "nat:andres"   # voces naturales con emoción
ORO = (255, 196, 92)


def fuente(n, s):
    return ImageFont.truetype(os.path.join(FUENTES, n), s)


def ease(x):
    x = min(1, max(0, x))
    return x * x * (3 - 2 * x)


# ---------------------------------------------------------------- guion
# (escena, voz, texto, palabras doradas, golpe)  — golpe = zoom triple + acorde al terminar la línea
GUION = [
    ("e1_sofia_ganamos", ELLA, "Nueve años jugando los mismos seis números con mi mejor amigo.", ["seis números"], False),
    ("e1_sofia_ganamos", ELLA, "Y el sábado… salieron.", ["salieron"], True),
    ("boleto", ELLA, "Los seis. Los de siempre.", ["Los seis"], False),
    ("e2_recuerdo", ELLA, "Él compraba el boleto el sábado. Yo le daba mi parte el lunes. Siempre.", ["el lunes"], False),
    ("e3_andres_celular", ELLA, "Le escribí veinte veces. Nada.", ["Nada"], False),
    ("e3_andres_celular", EL, "Ya vi, Sofía. Estoy pensando.", ["pensando"], False),
    ("e4_sofia_escribe", ELLA, "¿Pensando qué? Llevamos nueve años jugando juntos.", ["nueve años"], False),
    ("e4_sofia_escribe", EL, "Este sábado no pusiste tu parte.", ["no pusiste"], False),
    ("e3_andres_celular", EL, "Lucía dice que entonces el boleto es solo mío.", ["solo mío"], True),
    ("e5_lucia_maleta", ELLA, "Lucía. Su esposa.", ["Lucía"], False),
    ("e5_lucia_maleta", EL, "El boleto ya no lo tengo yo. Se fue a casa de su mamá con él.", ["ya no lo tengo"], False),
    ("e6_lucia_mesa", ELLA, "Atrás tiene mi letra, Andrés. Yo anoté los números.", ["mi letra"], False),
    ("e6_lucia_mesa", EL, "Ya no. Le pegó su nombre encima.", ["su nombre"], True),
]
FOCO = {  # punto de la cara (fracción del cuadro) para los acercamientos
    "e1_sofia_ganamos": (0.5, 0.27), "e2_recuerdo": (0.62, 0.3), "e3_andres_celular": (0.45, 0.38),
    "e4_sofia_escribe": (0.55, 0.33), "e5_lucia_maleta": (0.42, 0.14), "e6_lucia_mesa": (0.55, 0.22), "e7_sofia_furia": (0.5, 0.3),
}
GANCHO = "Ganamos la lotería con mi mejor amigo. Dejó de contestarme"


# ---------------------------------------------------------------- imágenes
def cargar(nombre):
    if nombre == "boleto":
        return boleto()
    im = Image.open(os.path.join(ESC, nombre + ".png")).convert("RGB")
    s = max(W / im.width, H / im.height) * 1.02   # cubre el cuadro
    im = im.resize((int(im.width * s), int(im.height * s)), Image.LANCZOS)
    x, y = (im.width - W) // 2, (im.height - H) // 2
    im = im.crop((x, y, x + W, y + H))
    if nombre == "e2_recuerdo":   # recuerdo: sepia suave
        g = np.array(im.convert("L"), float)[..., None]
        sep = np.clip(g * np.array([1.07, 0.92, 0.72]) + np.array([18, 8, 0]), 0, 255)
        im = Image.fromarray((np.array(im) * 0.35 + sep * 0.65).astype(np.uint8))
    return im


def boleto():
    """Plano del boleto: fondo de cortina roja y el boleto grande con los seis números."""
    y = np.linspace(0, 1, H)[:, None]
    x = np.linspace(0, 1, W)[None, :]
    plieg = 0.55 + 0.45 * np.cos(x * math.pi * 14) ** 2
    plieg = np.broadcast_to(plieg, (H, W))
    base = np.stack([150 * plieg * (1 - .5 * y), 18 * plieg, 30 * plieg], -1)
    im = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(im)
    cx, cy, bw, bh = W // 2, 860, 860, 470
    sombra = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(sombra).rounded_rectangle([cx - bw // 2 + 20, cy - bh // 2 + 30, cx + bw // 2 + 20, cy + bh // 2 + 30], 30, fill=(0, 0, 0, 150))
    im = Image.alpha_composite(im.convert("RGBA"), sombra.filter(ImageFilter.GaussianBlur(24))).convert("RGB")
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([cx - bw // 2, cy - bh // 2, cx + bw // 2, cy + bh // 2], 26, fill=(252, 245, 230))
    d.rounded_rectangle([cx - bw // 2, cy - bh // 2, cx + bw // 2, cy - bh // 2 + 110], 26, fill=(196, 40, 52))
    d.rectangle([cx - bw // 2, cy - bh // 2 + 80, cx + bw // 2, cy - bh // 2 + 110], fill=(196, 40, 52))
    f = fuente("Unbounded.ttf", 50)
    d.text((cx, cy - bh // 2 + 55), "SORTEO DEL SÁBADO", font=f, fill=(255, 240, 220), anchor="mm")
    fn = fuente("Inter-Black.otf", 58)
    for k, n in enumerate(("07", "12", "19", "23", "31", "44")):
        x0 = cx - 330 + k * 132
        d.ellipse([x0 - 56, cy + 10 - 56, x0 + 56, cy + 10 + 56], fill=(244, 184, 58), outline=(150, 90, 10), width=5)
        d.text((x0, cy + 12), n, font=fn, fill=(60, 30, 10), anchor="mm")
    for k in range(60):
        xx = cx - 360 + k * 12
        d.rectangle([xx, cy + 120, xx + (3 if k % 3 else 6), cy + 190], fill=(40, 30, 30))
    d.text((cx - 360, cy + 205), "Nº 004719 · LUNES", font=fuente("Inter-Bold.otf", 30), fill=(120, 90, 80))
    return im


# ---------------------------------------------------------------- texto
def envolver(d, texto, f, ancho):
    lineas, l = [], ""
    for p in texto.split():
        prueba = (l + " " + p).strip()
        if d.textlength(prueba, font=f) > ancho and l:
            lineas.append(l)
            l = p
        else:
            l = prueba
    return lineas + [l]


def subtitulo(img, texto, oro, quien, a):
    """Subtítulo grande con palabras clave en dorado; quien = 'SOFÍA' o 'ANDRÉS'."""
    if a <= 0:
        return img
    capa = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(capa)
    f = fuente("Inter-Black.otf", 64)
    lineas = envolver(d, texto, f, 860)
    y = 1330 - (len(lineas) - 1) * 40
    d.text((W // 2, y - 64), quien, font=fuente("Inter-Bold.otf", 30), fill=ORO + (int(255 * a),), anchor="mm")
    marcas = set()
    for o in oro:
        i = texto.find(o)
        if i >= 0:
            marcas.update(range(i, i + len(o)))
    pos = 0
    for l in lineas:
        i0 = texto.find(l, pos)
        pos = i0 + len(l)
        x = W / 2 - d.textlength(l, font=f) / 2
        for j, ch in enumerate(l):
            col = ORO if (i0 + j) in marcas else (255, 255, 255)
            d.text((x, y), ch, font=f, fill=col + (int(255 * a),), stroke_width=7, stroke_fill=(10, 4, 6, int(230 * a)))
            x += d.textlength(ch, font=f)
        y += 80
    return Image.alpha_composite(img.convert("RGBA"), capa).convert("RGB")


def gancho(img, a):
    capa = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(capa)
    f = marca.display(60, b"Black") if hasattr(marca, "display") else fuente("Unbounded.ttf", 60)
    y = 250
    for k, l in enumerate(envolver(d, GANCHO, f, 940)):
        col = (255, 255, 255) if k == 0 else ORO
        d.text((W // 2, y), l, font=f, fill=col + (int(255 * a),), anchor="mm", stroke_width=8, stroke_fill=(0, 0, 0, int(220 * a)))
        y += 78
    return Image.alpha_composite(img.convert("RGBA"), capa).convert("RGB")


def tarjeta(img, a):
    """Cierre de marca: tarjeta ámbar con la pregunta, lo de mañana y 'Sigue a @noctexto'."""
    base = Image.blend(img, Image.new("RGB", (W, H), (12, 6, 10)), 0.55 * a)
    if a <= 0:
        return base
    capa = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(capa)
    s = 0.92 + 0.08 * ease(a)
    cw, ch = int(820 * s), int(560 * s)
    x0, y0 = (W - cw) // 2, 600 - (ch - 560) // 2
    al = int(255 * ease(a))
    d.rounded_rectangle([x0, y0, x0 + cw, y0 + ch], 44, fill=marca.AMBAR + (al,))
    b = marca.buho(110).convert("RGBA")
    b.putalpha(Image.eval(b.getchannel("A"), lambda v: v * al // 255))
    capa.alpha_composite(b, (W // 2 - 55, y0 + 34))
    f1 = marca.display(64, b"Black")
    yy = y0 + 200
    for l in envolver(d, "¿Andrés va a defenderla?", f1, cw - 100):
        d.text((W // 2, yy), l, font=f1, fill=(30, 18, 10, al), anchor="mm")
        yy += 78
    d.line([W // 2 - 160, yy - 10, W // 2 + 160, yy - 10], fill=(30, 18, 10, al), width=3)
    d.text((W // 2, yy + 40), "Mañana: lo que pide Lucía", font=fuente("Inter-Bold.otf", 40), fill=(30, 18, 10, al), anchor="mm")
    pw = 420
    d.rounded_rectangle([W // 2 - pw // 2, yy + 100, W // 2 + pw // 2, yy + 176], 38, fill=marca.NOCHE + (al,))
    d.text((W // 2, yy + 138), "Sigue a @noctexto", font=fuente("Inter-Bold.otf", 38), fill=marca.AMBAR + (al,), anchor="mm")
    return Image.alpha_composite(base.convert("RGBA"), capa).convert("RGB")


# ---------------------------------------------------------------- audio
def acorde(dur=2.4):
    """Golpe de órgano + timbal: el sello de la telenovela."""
    n = int(audio.SR * dur)
    t = np.arange(n) / audio.SR
    out = np.zeros(n)
    for f0 in (65.4, 98.0, 130.8, 155.6, 196.0):   # do menor con bajo
        for arm, amp in ((1, 1), (2, .5), (3, .3), (4, .18)):
            out += amp * np.sin(2 * math.pi * f0 * arm * t + arm)
    env = np.minimum(1, t / 0.02) * np.exp(-t / 1.1)
    out = out * env
    out += np.sin(2 * math.pi * 55 * t) * np.exp(-t / 0.25) * 4   # timbal
    return (out / np.abs(out).max() * 0.9).astype(np.float32)


def whoosh(dur=0.5, seed=3):
    n = int(audio.SR * dur)
    r = np.random.default_rng(seed)
    x = r.normal(0, 1, n)
    x = np.convolve(x, np.ones(30) / 30, "same")
    env = np.sin(np.linspace(0, math.pi, n)) ** 2
    return (x * env / np.abs(x * env).max() * 0.5).astype(np.float32)


# ---------------------------------------------------------------- línea de tiempo
def construir():
    t = 1.2                      # deja respirar el sonido de marca y el gancho
    lineas, golpes = [], []
    for esc, v, txt, oro, golpe in GUION:
        a = voz.nivelar(voz.sintetizar(txt, v, 1.12))
        d = len(a) / audio.SR
        lineas.append(dict(esc=esc, voz=v, txt=txt, oro=oro, t0=t, t1=t + d, audio=a))
        t += d + (0.35 if v == ELLA else 0.3)
        if golpe:
            golpes.append(dict(t=t - 0.1, esc=esc))
            t += 1.0
    t += 0.4
    furia = (t, t + 2.4)         # plano final de Sofía con zoom triple y silencio antes
    golpes.append(dict(t=t + 0.6, esc="e7_sofia_furia"))
    t_card = furia[1]
    dur = t_card + 3.6
    # tramos de escena: cada escena dura desde su primera línea hasta la siguiente escena
    tramos = []
    for ln in lineas:
        if tramos and tramos[-1]["esc"] == ln["esc"]:
            tramos[-1]["t1"] = ln["t1"]
        else:
            tramos.append(dict(esc=ln["esc"], t0=ln["t0"] - (1.2 if not tramos else 0.25), t1=ln["t1"]))
    for k in range(len(tramos) - 1):
        tramos[k]["t1"] = tramos[k + 1]["t0"]
    tramos[-1]["t1"] = furia[0]
    tramos.append(dict(esc="e7_sofia_furia", t0=furia[0], t1=dur))
    tramos[0]["t0"] = 0
    return lineas, golpes, tramos, t_card, dur


def zoom_en(img, z, fx, fy):
    w, h = W / z, H / z
    cx, cy = fx * W, fy * H
    x0, y0 = min(max(0, cx - w / 2), W - w), min(max(0, cy - h / 2), H - h)
    return img.resize((W, H), Image.BICUBIC, box=(x0, y0, x0 + w, y0 + h))


def main(prev=False):
    lineas, golpes, tramos, t_card, dur = construir()
    imgs = {tr["esc"]: cargar(tr["esc"]) for tr in tramos}
    print(f"duración {dur:.1f} s · {len(tramos)} planos")
    # audio
    mz = audio.Mezcla(dur)
    mz.poner(marca.sonido(), 0, 0.8)
    musica = audio.base_musical(dur, "drama", 11)
    duck = np.ones(len(musica))
    for ln in lineas:
        i0, i1 = int((ln["t0"] - 0.15) * audio.SR), int((ln["t1"] + 0.2) * audio.SR)
        duck[max(0, i0):i1] = 0.45
    duck = np.convolve(duck, np.ones(4000) / 4000, "same")
    silencio = (golpes[-1]["t"] - 0.9, golpes[-1]["t"])
    duck[int(silencio[0] * audio.SR):int(silencio[1] * audio.SR)] *= 0.05
    mz.poner((musica * duck[:len(musica)]).astype(np.float32), 0, 0.22)
    for ln in lineas:
        mz.poner(ln["audio"], ln["t0"], 1.0)
    for g in golpes:
        mz.poner(acorde(), g["t"], 0.55)
    for tr in tramos[1:]:
        mz.poner(whoosh(), tr["t0"] - 0.25, 0.35)
    wav = os.path.join(AQUI, "audio.wav")
    mz.guardar(wav, dur)
    # video
    salida = os.path.join(AQUI, "preview.mp4" if prev else "final.mp4")
    esc_w, esc_h = (540, 960) if prev else (W, H)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
           "-i", "-", "-i", wav, "-vf", f"scale={esc_w}:{esc_h}", "-c:v", "libx264", "-preset", "medium", "-crf", "19",
           "-maxrate", "12M", "-bufsize", "24M", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest",
           "-movflags", "+faststart", salida]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    yy, xx = np.mgrid[0:H, 0:W]
    vin = (1 - 0.5 * np.clip(np.hypot((xx - W / 2) / (W / 2), (yy - H / 2) / (H / 2)) - 0.55, 0, 1))[..., None]
    rng = np.random.default_rng(1)
    grano = [rng.normal(0, 7, (H // 2, W // 2, 1)).repeat(2, 0).repeat(2, 1) for _ in range(6)]
    marca_agua = marca.marca_agua(48)
    n = int(dur * FPS)
    hoja = []
    for i in range(n):
        t = i / FPS
        k = max(j for j, tr in enumerate(tramos) if tr["t0"] <= t)
        tr = tramos[k]
        fx, fy = FOCO.get(tr["esc"], (0.5, 0.4))
        u = (t - tr["t0"]) / max(0.1, tr["t1"] - tr["t0"])
        z = 1.04 + 0.10 * ease(u)                              # Ken Burns lento
        sh = (0, 0)
        for g in golpes:                                     # zoom triple: tres saltos con temblor
            if g["esc"] == tr["esc"] and g["t"] <= t < g["t"] + 1.0:
                paso = min(2, int((t - g["t"]) / 0.16))
                z = [1.25, 1.55, 1.95][paso] + 0.03 * ((t - g["t"]) - paso * 0.16)
                amp = 10 * max(0, 1 - (t - g["t"]) / 0.6)
                sh = (amp * math.sin(t * 90), amp * math.cos(t * 77))
            elif g["esc"] == tr["esc"] and t >= g["t"] + 1.0 and tr["esc"] == "e7_sofia_furia":
                z = 1.95 + 0.04 * (t - g["t"] - 1.0)
        img = zoom_en(imgs[tr["esc"]], z, fx + sh[0] / W, fy + sh[1] / H)
        # fundido entre planos
        if k > 0 and t - tr["t0"] < 0.3:
            prev_tr = tramos[k - 1]
            pf = zoom_en(imgs[prev_tr["esc"]], 1.14, *FOCO.get(prev_tr["esc"], (0.5, 0.4)))
            img = Image.blend(pf, img, ease((t - tr["t0"]) / 0.3))
        # destello rojo en los golpes
        arr = np.array(img, float)
        for g in golpes:
            dt = t - g["t"]
            if 0 <= dt < 1.0:
                fl = [0.0, 0.16, 0.32][min(2, int(dt / 0.16))] if dt < 0.48 else 0
                rojo = 0.22 * math.exp(-dt * 2.5)
                arr = arr * (1 - rojo) + np.array([170, 10, 30]) * rojo
                arr += 255 * max(0, 0.35 - (dt % 0.16) * 2.2) * (dt < 0.48)
        arr = arr * vin + grano[i % 6]
        img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
        if t < 3.2:
            img = gancho(img, min(1, t / 0.3) * min(1, (3.2 - t) / 0.4))
        for ln in lineas:
            if ln["t0"] - 0.1 <= t < ln["t1"] + 0.25:
                a = min(1, (t - ln["t0"] + 0.1) / 0.15) * min(1, (ln["t1"] + 0.25 - t) / 0.15)
                img = subtitulo(img, ln["txt"], ln["oro"], "SOFÍA" if ln["voz"] == ELLA else "ANDRÉS", a)
        if t >= t_card:
            img = tarjeta(img, min(1, (t - t_card) / 0.45))
        else:
            img.paste(marca_agua, ((W - marca_agua.width) // 2, 1560), marca_agua)
        p.stdin.write(img.tobytes())
        if i % int(FPS * 7) == 15:
            hoja.append(img.resize((270, 480)))
        if i % (FPS * 10) == 0:
            print(f"{t:5.1f}/{dur:.1f} s", flush=True)
    p.stdin.close()
    p.wait()
    os.remove(wav)
    c = Image.new("RGB", (270 * len(hoja), 480))
    for k, h in enumerate(hoja):
        c.paste(h, (k * 270, 0))
    c.save(os.path.join(AQUI, "hoja.jpg"), quality=88)
    print("OK", salida)


if __name__ == "__main__":
    main(prev="--prev" in sys.argv)
