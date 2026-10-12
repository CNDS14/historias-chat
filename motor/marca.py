"""Marca Noctexto dentro del video: colores, usuario, marca de agua y sonido de marca."""
import json, os
from functools import lru_cache
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from .simbolo import buho, NOCHE, TINTA, LUNA, AMBAR, LEIDO  # noqa: F401

RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")


@lru_cache(maxsize=None)
def datos():
    try:
        return json.load(open(os.path.join(RAIZ, "config.json"), encoding="utf-8")).get("marca", {})
    except Exception:
        return {}


def usuario():
    return datos().get("usuario", "@noctexto")


def hashtag():
    return datos().get("hashtag", "#noctexto")


@lru_cache(maxsize=None)
def display(tam, peso=b"Bold"):
    f = ImageFont.truetype(os.path.join(RAIZ, "fuentes", "Unbounded.ttf"), tam)
    f.set_variation_by_name(peso)
    return f


@lru_cache(maxsize=None)
def marca_agua(alto=54):
    b = buho(alto)
    f = ImageFont.truetype(os.path.join(RAIZ, "fuentes", "Figtree.ttf"), int(alto * 0.6))
    f.set_variation_by_axes([700])
    txt = usuario()
    w = alto + 14 + int(f.getlength(txt)) + 10
    im = Image.new("RGBA", (w, alto + 6), (0, 0, 0, 0))
    im.alpha_composite(b, (0, 0))
    ImageDraw.Draw(im).text((alto + 12, alto * 0.52), txt, font=f, fill=LUNA, anchor="lm", stroke_width=3, stroke_fill=NOCHE)
    return im


@lru_cache(maxsize=None)
def sonido(sr=44100):
    """Tres notas de notificación tipo marimba (sol, re, si) con un eco corto: abre cada video."""
    notas = [(783.99, 0.0), (1174.66, 0.13), (987.77, 0.26)]
    n = int(sr * 1.1)
    t = np.arange(n) / sr
    out = np.zeros(n)
    for f0, t0 in notas:
        tt = np.clip(t - t0, 0, None)
        env = (t >= t0) * np.exp(-tt / 0.18) * np.minimum(1, tt / 0.004)
        out += (np.sin(2 * np.pi * f0 * tt) + 0.35 * np.sin(2 * np.pi * f0 * 4 * tt) * np.exp(-tt / 0.05)) * env
    d = int(sr * 0.16)
    out[d:] += out[:-d] * 0.3
    return (out / np.abs(out).max() * 0.8).astype(np.float32)
