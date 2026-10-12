"""Genera las piezas de marca de Noctexto en marca/salida/."""
import math, os, sys, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from motor.simbolo import buho, NOCHE, TINTA, LUNA, AMBAR, LEIDO

RAIZ = os.path.dirname(os.path.abspath(__file__))
SAL = os.path.join(RAIZ, "salida")
FUENTES = os.path.join(RAIZ, "..", "fuentes")
os.makedirs(SAL, exist_ok=True)


def unbounded(tam, peso=b"Bold"):
    f = ImageFont.truetype(os.path.join(FUENTES, "Unbounded.ttf"), tam)
    f.set_variation_by_name(peso)
    return f


def figtree(tam, peso=500):
    f = ImageFont.truetype(os.path.join(FUENTES, "Figtree.ttf"), tam)
    f.set_variation_by_axes([peso])
    return f


def cielo(w, h, seed=7):
    """Noche con degradado y estrellas tenues."""
    y = np.linspace(0, 1, h)[:, None]
    x = np.linspace(-1, 1, w)[None, :]
    top, bot = np.array(TINTA, float), np.array(NOCHE, float)
    k = np.clip(y * 1.1 + 0.15 * x ** 2, 0, 1)[..., None]
    arr = top * (1 - k) + bot * k
    im = Image.fromarray(arr.astype(np.uint8), "RGB")
    d = ImageDraw.Draw(im)
    r = np.random.default_rng(seed)
    for _ in range(int(w * h / 9000)):
        sx, sy = r.uniform(0, w), r.uniform(0, h * 0.85)
        a = int(r.uniform(60, 170))
        rr = r.choice([1, 1, 1.5, 2])
        d.ellipse([sx - rr, sy - rr, sx + rr, sy + rr], fill=(a, a, min(255, a + 25)))
    return im


def logotipo(tam=160, color=LUNA, puntos=True):
    f = unbounded(tam, b"SemiBold")
    txt = "noctexto"
    w = int(f.getlength(txt)) + (int(tam * 1.1) if puntos else 0) + 20
    im = Image.new("RGBA", (w, int(tam * 1.45)), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.text((0, 0), txt, font=f, fill=color)
    if puntos:   # "escribiendo…" en ámbar al final del nombre
        x0 = f.getlength(txt) + tam * 0.18
        yb = tam * 0.92
        for i in range(3):
            r = tam * 0.085
            cx = x0 + i * tam * 0.29
            d.ellipse([cx - r, yb - r, cx + r, yb + r], fill=AMBAR)
    return im.crop(im.getbbox())


def avatar(tam=1080):
    im = cielo(tam, tam, seed=3).convert("RGBA")
    g = Image.new("RGBA", (tam, tam), (0, 0, 0, 0))
    ImageDraw.Draw(g).ellipse([tam * .18, tam * .2, tam * .82, tam * .84], fill=AMBAR + (70,))
    im.alpha_composite(g.filter(ImageFilter.GaussianBlur(tam * .09)))
    b = buho(int(tam * 0.70))
    im.alpha_composite(b, (int(tam * 0.15), int(tam * 0.14)))
    return im.convert("RGB")


def portada(w=1640, h=624):
    im = cielo(w, h, seed=11).convert("RGBA")
    # burbujas de fondo, como un chat que se alcanza a ver
    capa = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(capa)
    f = figtree(30, 600)
    # decorativas, en las orillas: en el celular Facebook recorta los costados de la portada
    burbujas = [(1395, 70, "¿Quién eres?", True), (1420, 470, "•••", False), (40, 500, "Se eliminó…", False)]
    from motor import texto as tx  # noqa
    for x, y, t, mio in burbujas:
        tw = tx.ancho(t, f) + 52
        col = (LEIDO if mio else (52, 45, 86)) + (150,)
        d.rounded_rectangle([x, y, x + tw, y + 64], 30, fill=col)
        tx.dibujar(capa, (x + 26, y + 14), t, f, LUNA + (200,))
    im.alpha_composite(capa.filter(ImageFilter.GaussianBlur(1.2)))
    g = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(g).ellipse([260, 100, 680, 520], fill=AMBAR + (60,))
    im.alpha_composite(g.filter(ImageFilter.GaussianBlur(90)))
    im.alpha_composite(buho(360), (290, 130))
    lg = logotipo(80)
    im.alpha_composite(lg, (700, 222))
    d = ImageDraw.Draw(im)
    d.text((702, 330), "Los mensajes que llegan de madrugada.", font=figtree(38, 500), fill=LUNA)
    d.text((702, 388), "Historias nuevas cada día · Síguelas por partes", font=figtree(28, 600), fill=AMBAR)
    return im.convert("RGB")


def marca_agua(alto=64):
    from motor.marca import marca_agua as _m
    return _m(alto)


def _marca_agua_vieja(alto=64):
    b = buho(alto)
    f = figtree(int(alto * 0.55), 700)
    w = alto + 14 + int(f.getlength("@noctexto")) + 8
    im = Image.new("RGBA", (w, alto), (0, 0, 0, 0))
    im.alpha_composite(b, (0, 0))
    d = ImageDraw.Draw(im)
    d.text((alto + 12, alto * 0.5), "@noctexto", font=f, fill=LUNA, anchor="lm", stroke_width=2, stroke_fill=NOCHE)
    return im


def sonido(ruta, sr=44100):
    from motor.marca import sonido as _s
    out = _s(sr)
    with wave.open(ruta, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes((out * 32767).astype(np.int16).tobytes())


def _sonido_viejo(ruta, sr=44100):
    """Sonido de marca: tres notas de notificación tipo marimba (sol, re, si) con un eco corto."""
    notas = [(783.99, 0.0), (1174.66, 0.13), (987.77, 0.26)]
    n = int(sr * 1.1)
    out = np.zeros(n)
    t = np.arange(n) / sr
    for f0, t0 in notas:
        tt = t - t0
        m = tt >= 0
        env = np.where(m, np.exp(-np.clip(tt, 0, None) / 0.18) * np.minimum(1, np.clip(tt, 0, None) / 0.004), 0)
        tono = np.sin(2 * np.pi * f0 * tt) + 0.35 * np.sin(2 * np.pi * f0 * 4 * tt) * np.exp(-np.clip(tt, 0, None) / 0.05)
        out += tono * env
    eco = np.zeros(n)
    d = int(sr * 0.16)
    eco[d:] = out[:-d] * 0.3
    out = out + eco
    out = out / np.abs(out).max() * 0.8
    with wave.open(ruta, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes((out * 32767).astype(np.int16).tobytes())


if __name__ == "__main__":
    sys.path.insert(0, os.path.join(RAIZ, ".."))
    buho(1000).save(os.path.join(SAL, "noctexto-simbolo.png"))
    buho(1000, fondo=NOCHE).convert("RGB").save(os.path.join(SAL, "noctexto-simbolo-fondo.png"))
    avatar().save(os.path.join(SAL, "noctexto-perfil.png"))
    portada().save(os.path.join(SAL, "noctexto-portada-facebook.png"))
    logotipo(160).save(os.path.join(SAL, "noctexto-logotipo.png"))
    marca_agua().save(os.path.join(SAL, "noctexto-marca-agua.png"))
    sonido(os.path.join(SAL, "noctexto-sonido.wav"))
    print(sorted(os.listdir(SAL)))
