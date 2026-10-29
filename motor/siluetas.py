"""Formato "novela de siluetas": el mismo guion de chat contado con escenas dibujadas.

Cada personaje vive en su escenario (cuarto, sala, cocina, calle, oficina, porche) como silueta a contraluz;
mientras habla se ve su escena con subtítulo, y el celular aparece en primer plano en los momentos de chat
(el inicio, las fotos, los mensajes borrados y el final). Usa la misma línea de tiempo y el mismo audio que el chat.

En el guion: "formato": "siluetas" y, opcional, "siluetas": {"yo": "cuarto", "contacto": "calle"}.
"""
import math, random
from functools import lru_cache
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps
from . import marca

W, H = 1080, 1920
K = 1.2                     # los escenarios se dibujan 20 % más grandes para mover la cámara sin perder nitidez
LUGARES = ("cuarto", "sala", "cocina", "calle", "oficina", "porche")
NEGRO = (5, 6, 11, 255)


def ease(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def lerp(a, b, x):
    return a + (b - a) * x


def curva(pts, n=8):
    """Catmull-Rom cerrada: contorno suave a partir de puntos de control."""
    out, m = [], len(pts)
    for i in range(m):
        p0, p1, p2, p3 = pts[(i - 1) % m], pts[i], pts[(i + 1) % m], pts[(i + 2) % m]
        for k in range(n):
            t = k / n
            t2, t3 = t * t, t * t * t
            out.append(tuple(0.5 * ((2 * p1[j]) + (-p0[j] + p2[j]) * t + (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * t2
                                    + (-p0[j] + 3 * p1[j] - 3 * p2[j] + p3[j]) * t3) for j in (0, 1)))
    return out


class Pen:
    """Lienzo RGBA en coordenadas base (1080x1920) dibujado a escala k."""

    def __init__(self, k, w=W, h=H):
        self.k = k
        self.im = Image.new("RGBA", (round(w * k), round(h * k)), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.im)

    def P(self, pts):
        return [(x * self.k, y * self.k) for x, y in pts]

    def poly(self, pts, fill):
        self.d.polygon(self.P(pts), fill=fill)

    def ell(self, x0, y0, x1, y1, fill):
        self.d.ellipse([x0 * self.k, y0 * self.k, x1 * self.k, y1 * self.k], fill=fill)

    def rect(self, x0, y0, x1, y1, fill, r=0):
        b = [x0 * self.k, y0 * self.k, x1 * self.k, y1 * self.k]
        (self.d.rounded_rectangle(b, radius=r * self.k, fill=fill) if r else self.d.rectangle(b, fill=fill))

    def trazo(self, pts, ancho, fill):
        q = self.P(pts)
        self.d.line(q, fill=fill, width=max(1, int(ancho * self.k)), joint="curve")
        r = ancho * self.k / 2
        for x, y in (q[0], q[-1]):
            self.d.ellipse([x - r, y - r, x + r, y + r], fill=fill)


def degradado(k, arriba, abajo, g=1.0):
    w, h = round(W * k), round(H * k)
    a, b = np.array(arriba, float), np.array(abajo, float)
    t = (np.linspace(0, 1, h) ** g)[:, None]
    return np.repeat((a * (1 - t) + b * t)[:, None, :], w, axis=1)


def luz(arr, k, cx, cy, r, color, fuerza=1.0, achatado=1.0):
    """Luz radial aditiva en coordenadas base."""
    cx, cy, r = cx * k, cy * k, r * k
    h, w = arr.shape[:2]
    x0, x1 = int(max(0, cx - 2.6 * r)), int(min(w, cx + 2.6 * r))
    y0, y1 = int(max(0, cy - 2.6 * r * achatado)), int(min(h, cy + 2.6 * r * achatado))
    if x1 > x0 and y1 > y0:
        yy, xx = np.mgrid[y0:y1, x0:x1]
        m = np.exp(-(((xx - cx) / r) ** 2 + ((yy - cy) / (r * achatado)) ** 2)) * fuerza
        arr[y0:y1, x0:x1] += m[..., None] * np.array(color, float)
    return arr


def componer(arr, pen):
    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).convert("RGBA")
    img.alpha_composite(pen.im.resize(img.size, Image.LANCZOS) if pen.im.size != img.size else pen.im)
    return np.asarray(img.convert("RGB"), float)


# ---------------------------------------------------------------- personajes
def figura(pen, x, y, u, tipo, mira=1, rim=None, celular=True):
    """Silueta de perfil, sentada, con el celular. (x, y) = centro del cráneo; u ≈ alto de la cabeza; mira = 1 derecha / -1 izquierda.
    tipo: mujer, hombre, madura (chongo), mayor (boina)."""
    capas = [(rim, 0.035 * mira, -0.015), (NEGRO, 0, 0)] if rim else [(NEGRO, 0, 0)]
    for col, dx, dy in capas:
        def T(pts):
            return [(x + (px * mira + dx) * u, y + (py + dy) * u) for px, py in pts]
        hombre = tipo in ("hombre", "mayor")
        ancho = 1.18 if hombre else 1.0
        pen.poly(T(curva([(-0.10 * ancho, 0.66), (0.24 * ancho, 0.70), (0.44 * ancho, 0.86), (0.54 * ancho, 1.12),
                          (0.54 * ancho, 1.6), (0.5 * ancho, 2.6), (-0.54 * ancho, 2.6), (-0.56 * ancho, 1.5),
                          (-0.5 * ancho, 1.0), (-0.34 * ancho, 0.76)])), col)                       # torso
        pen.poly(T([(0.00, 0.28), (0.25, 0.40), (0.25, 0.76), (-0.10, 0.78), (-0.12, 0.40)]), col)  # cuello
        cx0, cx1 = sorted((x + (-0.40 * mira + dx) * u, x + (0.38 * mira + dx) * u))
        pen.ell(cx0, y + (-0.53 + dy) * u, cx1, y + (0.43 + dy) * u, col)                            # cráneo
        rostro = [(0.08, -0.50), (0.29, -0.40), (0.39, -0.25), (0.41, -0.15), (0.38, -0.08), (0.47, 0.05),
                  (0.49, 0.09), (0.40, 0.12), (0.42, 0.17), (0.39, 0.205), (0.415, 0.25), (0.36, 0.29),
                  (0.36, 0.37), (0.28, 0.45), (0.12, 0.47), (0.00, 0.40), (-0.10, 0.0)]
        if hombre:   # mentón más cuadrado
            rostro[-4:-2] = [(0.33, 0.47), (0.12, 0.50)]
        pen.poly(T(rostro), col)
        if tipo == "mujer":          # cabello largo con fleco
            pen.poly(T(curva([(0.14, -0.58), (0.35, -0.44), (0.33, -0.31), (0.20, -0.37), (0.06, -0.30), (-0.03, -0.10),
                              (-0.04, 0.30), (-0.02, 0.72), (-0.14, 1.02), (-0.40, 1.08), (-0.56, 0.80), (-0.58, 0.30),
                              (-0.54, -0.18), (-0.38, -0.50), (-0.12, -0.63)])), col)
        elif tipo == "madura":       # chongo
            pen.poly(T(curva([(0.20, -0.58), (0.30, -0.42), (0.05, -0.40), (-0.30, -0.30), (-0.44, -0.05), (-0.42, -0.45),
                              (-0.20, -0.62)])), col)
            bx0, bx1 = sorted((x + (-0.78 * mira + dx) * u, x + (-0.36 * mira + dx) * u))
            pen.ell(bx0, y + (-0.38 + dy) * u, bx1, y + (0.02 + dy) * u, col)
        elif tipo == "hombre":       # cabello corto con copete
            pen.poly(T(curva([(0.30, -0.50), (0.18, -0.66), (-0.20, -0.66), (-0.46, -0.40), (-0.44, -0.05), (-0.30, -0.30),
                              (0.05, -0.42)])), col)
            ox0, ox1 = sorted((x + (-0.10 * mira + dx) * u, x + (0.06 * mira + dx) * u))
            pen.ell(ox0, y + (-0.10 + dy) * u, ox1, y + (0.14 + dy) * u, col)                         # oreja
        else:                         # mayor: boina
            pen.poly(T(curva([(0.42, -0.36), (0.34, -0.62), (-0.10, -0.74), (-0.52, -0.56), (-0.50, -0.34), (0.10, -0.40)])), col)
        if celular:
            pen.trazo(T([(0.02, 0.95), (0.06, 1.48), (0.38, 1.55), (0.70, 1.33)]), 0.21 * u * ancho, col)
            ex0, ex1 = sorted((x + (0.64 * mira + dx) * u, x + (0.86 * mira + dx) * u))
            pen.ell(ex0, y + (1.17 + dy) * u, ex1, y + (1.38 + dy) * u, col)
    if celular:
        T = lambda pts: [(x + px * mira * u, y + py * u) for px, py in pts]
        pen.poly(T([(0.69, 1.02), (0.83, 0.99), (0.89, 1.33), (0.75, 1.36)]), (20, 26, 38, 255))
        pen.poly(T([(0.705, 1.035), (0.82, 1.01), (0.87, 1.31), (0.76, 1.335)]), (150, 205, 255, 255))


def espaldas(pen, x, y, u, rim):
    """Figura de pie, de espaldas (para el porche)."""
    for col, dy in ((rim, -0.02), (NEGRO, 0)):
        T = lambda pts: [(x + px * u, y + (py + dy) * u) for px, py in pts]
        pen.poly(T(curva([(-0.62, 3.3), (-0.06, 3.3), (-0.10, 5.2), (-0.16, 7.0), (-0.58, 7.05), (-0.62, 5.2)])), col)
        pen.poly(T(curva([(0.06, 3.3), (0.62, 3.3), (0.62, 5.2), (0.58, 7.05), (0.16, 7.0), (0.10, 5.2)])), col)
        pen.poly(T(curva([(-0.30, 0.55), (0.30, 0.55), (0.95, 0.85), (1.05, 1.4), (0.85, 3.5), (-0.85, 3.5),
                          (-1.05, 1.4), (-0.95, 0.85)])), col)
        pen.trazo(T([(-0.92, 1.0), (-1.06, 2.2), (-0.98, 3.3)]), 0.36 * u, col)
        pen.trazo(T([(0.92, 1.0), (1.06, 2.2), (0.98, 3.3)]), 0.36 * u, col)
        pen.rect(x - 0.2 * u, y + (0.3 + dy) * u, x + 0.2 * u, y + (0.75 + dy) * u, col)
        pen.ell(x - 0.40 * u, y + (-0.50 + dy) * u, x + 0.40 * u, y + (0.48 + dy) * u, col)


# ---------------------------------------------------------------- escenarios
# cada uno devuelve (imagen RGB a escala K, foco de la cara (x, y) en base, lluvia sí/no)
def _cuarto(tipo):
    k = K
    arr = degradado(k, (16, 24, 52), (6, 8, 18), 1.2)
    p = Pen(k)
    p.rect(574, 274, 986, 886, (10, 13, 26, 255))
    p.rect(600, 300, 960, 860, (34, 54, 104, 255))
    arr = componer(arr, p)
    arr = luz(arr, k, 860, 420, 120, (150, 175, 235), 0.9)
    arr = luz(arr, k, 860, 420, 38, (230, 236, 255), 1.6)
    arr = luz(arr, k, 760, 900, 520, (40, 60, 120), 0.35, 1.4)
    p = Pen(k)
    p.rect(772, 300, 788, 860, (10, 13, 26, 255))
    p.rect(600, 568, 960, 584, (10, 13, 26, 255))
    p.rect(20, 1000, 900, 1240, (12, 14, 28, 255), r=40)
    p.rect(30, 1300, 1050, 1700, (14, 17, 32, 255), r=50)
    p.rect(30, 1640, 1050, 1920, (8, 9, 18, 255))
    p.ell(60, 1150, 420, 1290, (22, 26, 46, 255))
    p.ell(470, 1170, 830, 1300, (24, 28, 50, 255))
    figura(p, 300, 800, 280, tipo, 1, rim=(90, 150, 230, 255))
    arr = componer(arr, p)
    arr = luz(arr, k, 300 + 0.78 * 280, 800 + 1.2 * 280, 110, (110, 180, 255), 0.5)   # el celular le alumbra la cara
    return arr, (330, 820), False


def _sala(tipo):
    k = K
    arr = degradado(k, (34, 22, 26), (10, 8, 12), 1.1)
    p = Pen(k)
    p.rect(640, 260, 1000, 760, (12, 10, 16, 255))                     # ventana con ciudad
    p.rect(660, 280, 980, 740, (26, 30, 58, 255))
    rng = random.Random(3)
    for _ in range(40):
        x0, y0 = rng.uniform(670, 960), rng.uniform(470, 720)
        p.rect(x0, y0, x0 + 10, y0 + 14, (220, 180, 110, 255) if rng.random() < 0.6 else (60, 70, 110, 255))
    p.rect(814, 280, 826, 740, (12, 10, 16, 255))
    p.rect(110, 380, 300, 560, (24, 18, 22, 255), r=6)                 # cuadro en la pared
    p.rect(130, 400, 280, 540, (54, 40, 44, 255))
    arr = componer(arr, p)
    arr = luz(arr, k, 210, 820, 260, (255, 170, 90), 0.75)             # lámpara de pie
    arr = luz(arr, k, 210, 820, 70, (255, 220, 160), 1.4)
    p = Pen(k)
    p.rect(200, 830, 222, 1500, (14, 10, 12, 255))
    p.poly([(140, 840), (280, 840), (250, 740), (170, 740)], (60, 36, 26, 255))
    p.rect(330, 1180, 1080, 1520, (20, 14, 18, 255), r=60)            # sillón
    p.rect(300, 1080, 420, 1520, (24, 16, 20, 255), r=50)
    p.rect(0, 1520, 1080, 1920, (12, 9, 11, 255))
    figura(p, 720, 800, 280, tipo, -1, rim=(255, 170, 100, 255))
    arr = componer(arr, p)
    arr = luz(arr, k, 720 - 0.78 * 280, 800 + 1.2 * 280, 110, (110, 180, 255), 0.45)
    return arr, (690, 820), False


def _cocina(tipo):
    k = K
    arr = degradado(k, (14, 26, 30), (6, 10, 12), 1.0)
    p = Pen(k)
    for x0 in (40, 330, 620, 910):                                     # alacenas
        p.rect(x0, 200, x0 + 250, 560, (10, 18, 20, 255), r=8)
    p.rect(0, 860, 1080, 900, (18, 30, 32, 255))                       # barra
    arr = componer(arr, p)
    arr = luz(arr, k, 540, 640, 300, (255, 190, 110), 0.7, 1.4)        # lámpara colgante
    arr = luz(arr, k, 540, 560, 60, (255, 230, 170), 1.6)
    p = Pen(k)
    p.rect(536, 0, 544, 520, (8, 12, 14, 255))
    p.poly([(470, 560), (610, 560), (580, 510), (500, 510)], (40, 30, 20, 255))
    p.rect(200, 1260, 1000, 1310, (16, 24, 26, 255))                   # mesa
    p.rect(240, 1310, 270, 1920, (10, 16, 18, 255))
    p.rect(930, 1310, 960, 1920, (10, 16, 18, 255))
    p.rect(0, 1700, 1080, 1920, (8, 12, 14, 255))
    p.ell(700, 1180, 800, 1260, (30, 40, 44, 255))                     # taza
    figura(p, 330, 760, 290, tipo, 1, rim=(255, 190, 120, 255))
    arr = componer(arr, p)
    arr = luz(arr, k, 330 + 0.78 * 290, 760 + 1.2 * 290, 110, (110, 180, 255), 0.5)
    return arr, (360, 780), False


def _calle(tipo):
    k = K
    arr = degradado(k, (12, 14, 34), (30, 22, 44), 0.9)
    p = Pen(k)
    rng = random.Random(7)
    x = -20
    while x < 1100:                                                    # edificios
        w, h = rng.uniform(140, 260), rng.uniform(500, 900)
        p.rect(x, 1250 - h, x + w, 1250, (16, 15, 30, 255))
        for _ in range(int(w * h / 9000)):
            wx, wy = rng.uniform(x + 10, x + w - 30), rng.uniform(1260 - h, 1200)
            if rng.random() < 0.35:
                p.rect(wx, wy, wx + 18, wy + 24, (190, 150, 90, 255))
        x += w + 10
    p.rect(-20, 1250, 1100, 1940, (14, 13, 22, 255))                   # banqueta mojada
    arr = componer(arr, p)
    arr = luz(arr, k, 860, 700, 300, (255, 175, 95), 0.8)              # farol
    arr = luz(arr, k, 860, 700, 60, (255, 225, 170), 1.5)
    arr = luz(arr, k, 860, 1600, 240, (200, 130, 70), 0.4, 0.3)
    p = Pen(k)
    p.rect(852, 700, 868, 1500, (10, 10, 16, 255))
    p.poly([(800, 700), (920, 700), (900, 660), (820, 660)], (40, 30, 20, 255))
    p.rect(120, 1250, 760, 1290, (12, 11, 18, 255))                    # banca
    p.rect(140, 1290, 170, 1480, (10, 9, 15, 255))
    p.rect(710, 1290, 740, 1480, (10, 9, 15, 255))
    p.rect(120, 1080, 760, 1110, (12, 11, 18, 255))
    figura(p, 360, 820, 270, tipo, 1, rim=(255, 180, 110, 255))
    arr = componer(arr, p)
    arr = luz(arr, k, 360 + 0.78 * 270, 820 + 1.2 * 270, 100, (110, 180, 255), 0.45)
    return arr, (390, 840), True


def _oficina(tipo):
    k = K
    arr = degradado(k, (10, 14, 30), (4, 6, 12), 1.0)
    p = Pen(k)
    p.rect(0, 160, 1080, 1060, (14, 20, 44, 255))                      # ventanal
    rng = random.Random(11)
    x = 0
    while x < 1080:
        w, h = rng.uniform(80, 180), rng.uniform(300, 760)
        p.rect(x, 1060 - h, x + w, 1060, (20, 26, 52, 255))
        for _ in range(int(w * h / 6000)):
            wx, wy = rng.uniform(x + 6, x + w - 14), rng.uniform(1070 - h, 1040)
            if rng.random() < 0.45:
                p.rect(wx, wy, wx + 10, wy + 12, (200, 210, 255, 255) if rng.random() < 0.5 else (230, 190, 120, 255))
        x += w + 6
    for xm in (270, 540, 810):
        p.rect(xm - 6, 160, xm + 6, 1060, (8, 10, 20, 255))
    arr = componer(arr, p)
    p = Pen(k)
    p.rect(0, 1240, 1080, 1290, (16, 18, 28, 255))                     # escritorio
    p.rect(0, 1290, 1080, 1920, (8, 9, 14, 255))
    p.rect(700, 880, 1000, 1080, (12, 14, 22, 255), r=10)              # monitor
    p.rect(716, 896, 984, 1064, (60, 110, 190, 255))
    p.rect(840, 1080, 860, 1240, (12, 14, 22, 255))
    figura(p, 360, 800, 280, tipo, 1, rim=(110, 170, 255, 255))
    arr = componer(arr, p)
    arr = luz(arr, k, 850, 980, 280, (70, 120, 220), 0.55)
    arr = luz(arr, k, 360 + 0.78 * 280, 800 + 1.2 * 280, 100, (110, 180, 255), 0.45)
    return arr, (390, 820), False


def _porche(tipo):
    k = K
    arr = degradado(k, (12, 14, 36), (34, 24, 52), 0.9)
    p = Pen(k)
    for x0, w, h in ((-40, 260, 380), (230, 220, 300), (860, 300, 420)):
        p.poly([(x0, 1150), (x0, 1150 - h + 80), (x0 + w / 2, 1150 - h), (x0 + w, 1150 - h + 80), (x0 + w, 1150)], (18, 16, 34, 255))
    p.rect(150, 560, 930, 1360, (26, 22, 36, 255))
    p.poly([(110, 580), (540, 330), (970, 580)], (20, 17, 30, 255))
    p.rect(390, 760, 690, 1300, (44, 32, 36, 255))
    p.rect(415, 785, 665, 1300, (72, 50, 46, 255))
    p.ell(612, 1090, 640, 1118, (230, 190, 110, 255))
    p.rect(470, 650, 610, 700, (230, 200, 150, 255), r=10)
    p.rect(150, 1300, 930, 1380, (30, 24, 34, 255))
    p.rect(-20, 1380, 1100, 1940, (16, 14, 24, 255))
    arr = componer(arr, p)
    arr = luz(arr, k, 540, 690, 330, (255, 180, 100), 0.85)
    arr = luz(arr, k, 540, 690, 90, (255, 230, 180), 1.2)
    arr = luz(arr, k, 540, 1560, 260, (200, 130, 70), 0.45, 0.35)
    p = Pen(k)
    espaldas(p, 540, 850, 175, (255, 190, 120, 255))
    arr = componer(arr, p)
    return arr, (540, 900), True


ESCENARIOS = {"cuarto": _cuarto, "sala": _sala, "cocina": _cocina, "calle": _calle, "oficina": _oficina, "porche": _porche}


@lru_cache(maxsize=16)
def escenario(lugar, tipo):
    arr, foco, lluvia = ESCENARIOS[lugar](tipo)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)), foco, lluvia


def tipo_de(g, quien):
    """Figura según la voz del personaje: mujer/hombre, o madura/mayor si su timbre es de alguien mayor."""
    d = g.get("yo" if quien == "yo" else "contacto", {})
    if d.get("timbre") == "madura":
        return "madura"
    if d.get("timbre") == "grave":
        return "mayor"
    return "hombre" if d.get("voz", "f") == "m" else "mujer"


# ---------------------------------------------------------------- render
class Render:
    def __init__(self, g, L):
        self.g, self.L = g, L
        r = random.Random(g.get("serie") or g["id"])
        pref = g.get("siluetas", {})
        sus = g.get("genero") == "suspenso"
        cand_yo = ["cuarto", "sala"] if sus else ["sala", "cocina", "cuarto"]
        cand_c = ["calle", "oficina", "cocina"] if sus else ["oficina", "calle", "cocina"]
        self.lugar = {"yo": pref.get("yo") or r.choice(cand_yo), "ellos": pref.get("contacto") or r.choice(cand_c)}
        if self.lugar["ellos"] == self.lugar["yo"]:
            self.lugar["ellos"] = next(l for l in cand_c + list(LUGARES) if l != self.lugar["yo"])
        self.tipo = {"yo": tipo_de(g, "yo"), "ellos": tipo_de(g, "contacto")}
        self.descripcion = f'{self.lugar["yo"]}/{self.lugar["ellos"]}'
        self.planos = self._planos()
        self._lluvia = None
        self._grano = None
        yy, xx = np.mgrid[0:H, 0:W]
        rr = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2)
        self._vin = np.clip(1 - 0.6 * np.clip(rr - 0.42, 0, 1) ** 1.3, 0, 1)[..., None].astype(np.float32)
        self._f_sub = ImageFont.truetype(_fuente("Inter-Bold.otf"), 58)
        self._f_quien = ImageFont.truetype(_fuente("Inter-Bold.otf"), 30)
        self._subs = {}
        self._fondo_cel = {}
        self.msgs = sorted([it for it in L["items"] if it["tipo"] == "msg"], key=lambda it: it["t_in"])

    # ---- plan de planos: (t0, t1, clase, lado)
    def _planos(self):
        L = self.L
        items = sorted([it for it in L["items"] if it["tipo"] in ("msg", "sis")], key=lambda it: it["t_in"])
        av = L.get("avance")
        planos = []
        if av:
            planos.append([0, av["fin"] + 0.45, "escena", "yo" if av["items"][0]["mio"] else "ellos"])
        inicio = planos[-1][1] if planos else 0
        primero = items[0]["t_in"] if items else inicio
        planos.append([inicio, max(primero + 1.1, inicio + 1.2), "celular", None])   # se establece el chat
        for i, it in enumerate(items):
            t0 = it["t_in"]
            t1 = items[i + 1]["t_in"] if i + 1 < len(items) else L["t_final"]
            if t1 <= planos[-1][1]:
                continue
            t0 = max(t0, planos[-1][1])
            if it["tipo"] == "sis" or it.get("eliminar"):
                clase, lado = "celular", None
            else:
                clase, lado = "escena", ("yo" if it["mio"] else "ellos")
            planos.append([t0, t1, clase, lado])
        planos.append([max(planos[-1][1], L["t_final"] - 0.4), L["dur"] + 1, "celular", None])   # final con la tarjeta
        # unir planos iguales seguidos y absorber los muy cortos
        out = []
        for p in planos:
            if p[1] <= p[0]:
                continue
            if out and (out[-1][2:] == p[2:] or (p[1] - p[0] < 0.5 and p[2] == "celular")):
                out[-1][1] = p[1]
            else:
                out.append(p)
        for a, b in zip(out, out[1:]):
            b[0] = a[1]
        return out

    def _plano(self, t):
        for k, p in enumerate(self.planos):
            if p[0] <= t < p[1]:
                return k, p
        return len(self.planos) - 1, self.planos[-1]

    # ---- capas
    def _escena(self, t, plano, k):
        lado = plano[3]
        img, foco, lluvia = escenario(self.lugar[lado], self.tipo[lado])
        u = ease((t - plano[0]) / max(0.5, plano[1] - plano[0]))
        modo = k % 3                       # cámara: acercamiento, paneo o alejamiento, alternados
        z = {0: lerp(1.0, 1.12, u), 1: 1.08, 2: lerp(1.14, 1.02, u)}[modo]
        cx = foco[0] + (lerp(-40, 40, u) if modo == 1 else 0)
        cy = lerp(H / 2, foco[1] + 260, 0.45)
        vw, vh = W / z, H / z
        x0 = min(max(0, cx - vw / 2), W - vw)
        y0 = min(max(0, cy - vh / 2), H - vh)
        cuadro = img.resize((W, H), Image.BILINEAR, box=(x0 * K, y0 * K, (x0 + vw) * K, (y0 + vh) * K))
        if lluvia:
            cuadro = Image.alpha_composite(cuadro.convert("RGBA"), self._capa_lluvia(t)).convert("RGB")
        return cuadro

    def _capa_lluvia(self, t):
        if self._lluvia is None:
            rng = random.Random(4)
            gotas = [(rng.uniform(-300, W), rng.uniform(0, H), rng.uniform(1500, 2300), rng.uniform(40, 90), rng.randint(50, 120))
                     for _ in range(220)]
            self._lluvia = []
            for f in range(24):
                capa = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                d = ImageDraw.Draw(capa)
                tt = f / 24
                for x0, y0, v, largo, al in gotas:
                    y = (y0 + v * tt) % (H + 300) - 150
                    x = x0 + (y - y0) * 0.13
                    d.line([(x, y), (x + largo * 0.13, y + largo)], fill=(160, 172, 210, al), width=3)
                self._lluvia.append(capa)
        return self._lluvia[int(t * 24) % 24]

    def _celular(self, t, capa):
        """Primer plano del chat: la escena del que habló al último, desenfocada y oscura, con el celular encima."""
        lado = "yo"
        for it in self.msgs:
            if it["t_in"] <= t:
                lado = "yo" if it["mio"] else "ellos"
        if lado not in self._fondo_cel:
            img, foco, _ = escenario(self.lugar[lado], self.tipo[lado])
            f = img.resize((W // 4, H // 4), Image.BILINEAR).filter(ImageFilter.GaussianBlur(6)).resize((W, H), Image.BILINEAR)
            self._fondo_cel[lado] = Image.blend(f, Image.new("RGB", (W, H), (6, 6, 12)), 0.45)
        cuadro = self._fondo_cel[lado].copy()
        cuadro.paste(capa, (0, 0), capa)
        return cuadro

    def _subtitulo(self, img, t):
        it = None
        for m in self.msgs:
            if m["t_in"] - 0.05 <= t < m.get("voz_fin", m["t_in"] + 2) + 0.25:
                it = m
        if it is None:
            return img
        clave = id(it)
        if clave not in self._subs:
            capa = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            d = ImageDraw.Draw(capa)
            palabras, lineas, l = _texto(it["texto"]).split(), [], ""
            for p in palabras:
                prueba = (l + " " + p).strip()
                if d.textlength(prueba, font=self._f_sub) > 900 and l:
                    lineas.append(l)
                    l = p
                else:
                    l = prueba
            lineas.append(l)
            y = 1330 - (len(lineas) - 1) * 36
            quien = _nombre(self.g, "yo" if it["mio"] else "ellos")
            d.text((W / 2, y - 58), quien.upper(), font=self._f_quien, fill=marca.AMBAR + (255,), anchor="mm",
                   stroke_width=5, stroke_fill=(0, 0, 0, 200))
            for li in lineas:
                d.text((W / 2, y), li, font=self._f_sub, fill=(255, 255, 255, 255), anchor="mm", stroke_width=8,
                       stroke_fill=(8, 6, 10, 230))
                y += 74
            self._subs[clave] = capa
        a = min(1, (t - it["t_in"] + 0.05) / 0.12)
        capa = self._subs[clave] if a >= 1 else Image.fromarray(
            (np.asarray(self._subs[clave]) * np.array([1, 1, 1, a])).astype(np.uint8), "RGBA")
        out = img.convert("RGBA")
        out.alpha_composite(capa)
        return out.convert("RGB")

    def _acabado(self, img, t):
        from PIL import ImageChops
        if self._grano is None:
            g = np.random.default_rng(1)
            self._vin_img = Image.fromarray((np.repeat(self._vin, 3, axis=2) * 255).astype(np.uint8), "RGB")
            self._grano = []
            for _ in range(4):
                ruido = g.normal(0, 6, (H // 2, W // 2)).repeat(2, 0).repeat(2, 1)
                mas = Image.fromarray(np.clip(ruido, 0, 255).astype(np.uint8)).convert("RGB")
                menos = Image.fromarray(np.clip(-ruido, 0, 255).astype(np.uint8)).convert("RGB")
                self._grano.append((mas, menos))
        img = ImageChops.multiply(img, self._vin_img)
        mas, menos = self._grano[int(t * 30) % 4]
        return ImageChops.subtract(ImageChops.add(img, mas), menos)

    def _cuadro_plano(self, t, k, plano, capa):
        if plano[2] == "celular":
            return self._celular(t, capa() if callable(capa) else capa)
        img = self._escena(t, plano, k)
        img = self._acabado(img, t)
        img = self._subtitulo(img, t)
        if t < 3.4:   # el gancho arriba los primeros segundos, como en el chat
            img = self._gancho(img, min(1, (3.4 - t) / 0.4))
        ma = marca.marca_agua(48)
        img.paste(ma, ((W - ma.width) // 2, 1590), ma)
        return img

    def _gancho(self, img, a):
        base = self.L["tel"].base()   # el gancho ya está dibujado en la base del celular: se toma de ahí la franja de arriba
        franja = base.crop((0, 0, W, 300))
        alfa = franja.getchannel("A").point(lambda v: int(v * a))
        franja.putalpha(alfa)
        out = img.convert("RGBA")
        out.alpha_composite(franja, (0, 0))
        return out.convert("RGB")

    def cuadro(self, t, capa):
        k, plano = self._plano(t)
        img = self._cuadro_plano(t, k, plano, capa)
        dt = t - plano[0]
        if k > 0 and dt < 0.3:   # fundido corto entre planos
            previo = self._cuadro_plano(t, k - 1, self.planos[k - 1], capa)
            img = Image.blend(previo, img, ease(dt / 0.3))
        return img


def _fuente(n):
    import os
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "fuentes", n)


def _texto(t):
    from .texto import sin_emojis
    return sin_emojis(t).strip()


def _nombre(g, lado):
    from .texto import sin_emojis
    if lado == "ellos":
        return sin_emojis(g["contacto"].get("nombre", "")).strip() or "Contacto"
    yo = g.get("yo", {})
    return yo.get("nombre") or ("Él" if yo.get("voz") == "m" else "Ella")
