"""Texto con emojis a color: medir, partir en líneas y dibujar."""
import os, re
from functools import lru_cache
from PIL import Image, ImageDraw, ImageFont

RAIZ = os.path.join(os.path.dirname(__file__), "..", "fuentes")
EMOJI_RE = re.compile(
    "((?:[\U0001F000-\U0001FAFF☀-➿⬀-⯿←-⇿⌀-⏿〰〽㊗㊙©®‼⁉™ℹ]"
    "[️\U0001F3FB-\U0001F3FF]?(?:‍[\U0001F000-\U0001FAFF☀-➿][️]?)*)+)"
)


@lru_cache(maxsize=None)
def fuente(peso, tam):
    return ImageFont.truetype(os.path.join(RAIZ, f"Inter-{peso}.otf"), tam)


@lru_cache(maxsize=None)
def _emoji_font():
    return ImageFont.truetype(os.path.join(RAIZ, "NotoColorEmoji.ttf"), 109)


@lru_cache(maxsize=512)
def emoji_img(e, tam):
    f = _emoji_font()
    im = Image.new("RGBA", (160, 160), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    try:
        d.text((10, 10), e, font=f, embedded_color=True)
    except Exception:
        return None
    bb = im.getbbox()
    if not bb:
        return None
    im = im.crop(bb)
    k = tam / max(im.size)
    return im.resize((max(1, int(im.width * k)), max(1, int(im.height * k))), Image.LANCZOS)


def segmentos(texto):
    """[(es_emoji, cadena)]"""
    out, pos = [], 0
    for m in EMOJI_RE.finditer(texto):
        if m.start() > pos:
            out.append((False, texto[pos:m.start()]))
        out.append((True, m.group(0)))
        pos = m.end()
    if pos < len(texto):
        out.append((False, texto[pos:]))
    return out


def sin_emojis(texto):
    return re.sub(r"\s+", " ", EMOJI_RE.sub("", texto)).strip()


def _ancho_palabra(p, f):
    w = 0
    for es, s in segmentos(p):
        w += f.size * 1.2 * len(_separar_emojis(s)) if es else f.getlength(s)
    return w


def partir(texto, f, ancho):
    lineas = []
    for parrafo in texto.split("\n"):
        actual = ""
        for palabra in parrafo.split(" "):
            prueba = palabra if not actual else actual + " " + palabra
            if _ancho_palabra(prueba, f) <= ancho or not actual:
                actual = prueba
            else:
                lineas.append(actual)
                actual = palabra
        lineas.append(actual)
    return lineas


def ancho(texto, f):
    return _ancho_palabra(texto, f)


def dibujar(img, xy, texto, f, color, stroke=0, stroke_color=None):
    """Dibuja una línea con emojis en img (RGBA) desde xy (arriba-izquierda)."""
    d = ImageDraw.Draw(img)
    x, y = xy
    asc, desc = f.getmetrics()
    for es, s in segmentos(texto):
        if es:
            for uno in _separar_emojis(s):
                em = emoji_img(uno, int(f.size * 1.05))
                if em is not None:
                    img.alpha_composite(em, (int(x + f.size * .07), int(y + (asc - em.height) * 0.75)))
                x += f.size * 1.2
        else:
            d.text((x, y), s, font=f, fill=color, stroke_width=stroke, stroke_fill=stroke_color)
            x += f.getlength(s)
    return x


def _separar_emojis(s):
    """Separa una corrida de emojis en emojis individuales (respeta ZWJ y modificadores)."""
    out, i = [], 0
    while i < len(s):
        j = i + 1
        while j < len(s) and (s[j] in "️‍" or "\U0001F3FB" <= s[j] <= "\U0001F3FF" or (s[j - 1] == "‍")):
            j += 1
        out.append(s[i:j])
        i = j
    return out
