"""Títeres recortados (cut-out) a partir de un dibujo en pose A.

Todo corre en local: se recorta al personaje del fondo, se separan cabeza, brazos (brazo y antebrazo) y cuerpo,
y en cada cuadro se arman de nuevo con giros en hombro, codo y cuello, respiración, parpadeo y boca según el volumen
de la voz. Los puntos de articulación de cada personaje van en un JSON (personajes/<elenco>/rig.json).
"""
import json
import math
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage

MARGEN = 260   # espacio alrededor para que los brazos puedan levantarse sin salirse del lienzo


def _mascara(rgb, umbral=22, minimo=250):
    a = rgb.astype(int)
    fondo = np.median(a[:6].reshape(-1, 3), 0)
    d = np.abs(a - fondo).sum(2)
    lab, k = ndimage.label(d < umbral)
    tam = ndimage.sum(np.ones_like(lab), lab, range(1, k + 1))
    grandes = [i + 1 for i, s in enumerate(tam) if s > minimo]
    fig = ~np.isin(lab, grandes)
    fig = ndimage.binary_opening(fig, iterations=2)
    # fuera la sombra gris del piso que a veces dibuja el modelo bajo los pies
    h = fig.shape[0]
    sat = a.max(2) - a.min(2)
    sombra = (sat < 14) & (a.mean(2) > 120) & (np.arange(h)[:, None] > h * 0.85)
    fig &= ~sombra
    fig = ndimage.binary_opening(fig, iterations=1)
    lab, k = ndimage.label(fig)               # solo la figura más grande (fuera manchas y sombra suelta)
    if k > 1:
        tam = ndimage.sum(np.ones_like(lab), lab, range(1, k + 1))
        fig = lab == (int(np.argmax(tam)) + 1)
    return ndimage.binary_erosion(fig, iterations=1)


def _rot(p, c, ang):
    """Gira el punto p alrededor de c (grados, sentido de PIL: positivo = antihorario en pantalla)."""
    r = math.radians(ang)
    x, y = p[0] - c[0], p[1] - c[1]
    return (c[0] + x * math.cos(r) + y * math.sin(r), c[1] - x * math.sin(r) + y * math.cos(r))


class Pieza:
    def __init__(self, rgba, mask):
        ys, xs = np.where(mask)
        self.x0, self.y0 = int(xs.min()) - 2, int(ys.min()) - 2
        x1, y1 = int(xs.max()) + 3, int(ys.max()) + 3
        arr = np.array(rgba)
        arr[..., 3] = np.where(mask, arr[..., 3], 0)
        self.img = Image.fromarray(arr).crop((self.x0, self.y0, x1, y1))
        # borde suave de 1 px para que los cortes no se vean dentados
        a = self.img.getchannel("A").filter(ImageFilter.GaussianBlur(0.6))
        self.img.putalpha(a)

    def pegar(self, lienzo, pivote, ang, destino):
        """Gira la pieza alrededor de `pivote` (coords del dibujo) y la pone con ese pivote en `destino`."""
        px, py = pivote[0] - self.x0, pivote[1] - self.y0
        if abs(ang) < 0.05:
            lienzo.alpha_composite(self.img, (int(round(destino[0] - px)), int(round(destino[1] - py))))
            return
        w, h = self.img.size
        R = int(math.ceil(max(math.hypot(x - px, y - py) for x, y in ((0, 0), (w, 0), (0, h), (w, h))))) + 2
        c = Image.new("RGBA", (2 * R, 2 * R), (0, 0, 0, 0))
        c.paste(self.img, (int(R - px), int(R - py)))
        c = c.rotate(ang, resample=Image.BICUBIC, center=(R, R))
        x, y = int(round(destino[0] - R)), int(round(destino[1] - R))
        # recorte si se sale del lienzo
        X0, Y0 = max(0, -x), max(0, -y)
        X1, Y1 = min(2 * R, lienzo.width - x), min(2 * R, lienzo.height - y)
        if X1 > X0 and Y1 > Y0:
            lienzo.alpha_composite(c.crop((X0, Y0, X1, Y1)), (x + X0, y + Y0))


class Titere:
    def __init__(self, imagen, rig):
        self.rig = rig
        rgb = np.asarray(Image.open(imagen).convert("RGB"))
        fig = _mascara(rgb)
        h, w = fig.shape
        rgba = np.dstack([rgb, (fig * 255).astype(np.uint8)])
        self.size = (w, h)
        yy, xx = np.mgrid[0:h, 0:w]

        def brazo(lado):
            """Arriba de la axila: lo que queda del lado de afuera de la costura. Abajo: se sigue el brazo
            renglón por renglón (así no se pega con la cadera aunque la mano roce el pantalón)."""
            b = rig[lado]
            sx, y_ini, y_axila = b["costura_x"], b["costura_y"][0], b["costura_y"][1]
            afuera = (xx < sx) if lado == "izq" else (xx > sx)
            m = fig & afuera & (yy >= y_ini - 160) & (yy <= y_axila)
            lab, _ = ndimage.label(m)
            ids = set(np.unique(lab[y_axila][m[y_axila]])) - {0}
            m = np.isin(lab, list(ids)) if ids else m
            ren = fig[y_axila][afuera[y_axila]]
            xs_ = np.where(fig[y_axila] & afuera[y_axila])[0]
            c, ancho = float(xs_.mean()), float(xs_.max() - xs_.min() + 1)
            for y in range(y_axila + 1, h):
                lab1, k1 = ndimage.label(fig[y])
                mejor = None
                for i in range(1, k1 + 1):
                    xi = np.where(lab1 == i)[0]
                    if xi.min() - 3 <= c <= xi.max() + 3:
                        mejor = xi
                        break
                if mejor is None:
                    break
                if len(mejor) > max(ancho * 1.7, ancho + 40):   # se juntó con el cuerpo: ahí termina
                    break
                m[y, mejor] = True
                c = 0.7 * c + 0.3 * float(mejor.mean())
                ancho = 0.8 * ancho + 0.2 * len(mejor)
            return m

        self.brazos = {}
        resto = fig.copy()
        mascaras = {lado: brazo(lado) for lado in ("izq", "der")}
        # dedos y pedazos sueltos que quedaron fuera: al brazo más cercano (el cuerpo es la pieza más grande)
        suelto = fig & ~mascaras["izq"] & ~mascaras["der"]
        lab, k = ndimage.label(suelto)
        if k > 1:
            tam = ndimage.sum(np.ones_like(lab), lab, range(1, k + 1))
            mayor = int(np.argmax(tam)) + 1
            dist = {l: ndimage.distance_transform_edt(~mascaras[l]) for l in mascaras}
            for i in range(1, k + 1):
                if i == mayor:
                    continue
                zona = lab == i
                d = {l: dist[l][zona].min() for l in mascaras}
                l = min(d, key=d.get)
                if d[l] < 25:
                    mascaras[l] |= zona
        for lado in ("izq", "der"):
            m = mascaras[lado]
            resto &= ~m
            ey = rig[lado]["codo"][1]
            sup = m & (yy < ey + 14)
            inf = m & (yy >= ey - 4)
            self.brazos[lado] = (Pieza(rgba, sup), Pieza(rgba, inf))
        cy = rig["cuello"][1]
        cab = resto & (yy < cy + rig.get("traslape_cuello", 6))
        cuerpo = resto & (yy >= cy - 10)
        self.cabeza = Pieza(rgba, cab)
        self.cuerpo = Pieza(rgba, cuerpo)
        self.pies_y = int(np.where(fig.any(1))[0].max())
        self.centro_x = int(np.mean(np.where(fig.any(0))[0][[0, -1]]))
        # colores para párpados y boca
        def muestra(x, y, r=3):
            return tuple(int(v) for v in rgb[y - r:y + r, x - r:x + r].reshape(-1, 3).mean(0))
        self.piel = [muestra(*p) for p in rig.get("piel", [])] or [(200, 150, 120)]

    # ---------- dibujo de un cuadro ----------
    def cuadro(self, e):
        """e: dict con cabeza (grados), cabeza_dx, hombro_izq, codo_izq, hombro_der, codo_der, aliento (0..1),
        boca (0..1), parpadeo (0..1). Devuelve RGBA con margen; el punto de los pies queda en (MARGEN+centro, MARGEN+pies)."""
        w, h = self.size
        L = Image.new("RGBA", (w + 2 * MARGEN, h + 2 * MARGEN), (0, 0, 0, 0))
        M = MARGEN
        sube = -2.2 * e.get("aliento", 0)
        # brazos detrás del cuerpo no: van encima, pero el de atrás primero
        orden = ("izq", "der") if e.get("frente", "der") == "der" else ("der", "izq")
        self.cuerpo.pegar(L, (0, 0), 0, (M, M))
        for lado in orden:
            b = self.rig[lado]
            hombro, codo = b["hombro"], b["codo"]
            a1 = e.get("hombro_" + lado, 0)
            a2 = e.get("codo_" + lado, 0)
            dest_h = (hombro[0] + M, hombro[1] + M + sube)
            nuevo_codo = _rot(codo, hombro, a1)
            sup, inf = self.brazos[lado]
            sup.pegar(L, hombro, a1, dest_h)
            inf.pegar(L, codo, a1 + a2, (nuevo_codo[0] + M, nuevo_codo[1] + M + sube))
        cuello = self.rig["cuello"]
        ang = e.get("cabeza", 0)
        cab = Image.new("RGBA", L.size, (0, 0, 0, 0))
        self.cabeza.pegar(cab, (0, 0), 0, (M, M))
        self._cara(cab, e)
        dx = e.get("cabeza_dx", 0)
        if abs(ang) > 0.05:
            cab = cab.rotate(ang, resample=Image.BICUBIC, center=(cuello[0] + M, cuello[1] + M))
        L.alpha_composite(cab, (int(dx), int(round(sube * 1.3))))
        return L

    def _cara(self, im, e):
        M = MARGEN
        d = ImageDraw.Draw(im)
        r = self.rig
        p = e.get("parpadeo", 0)
        if p > 0.05:
            for i, (ox, oy, rx, ry) in enumerate(r["ojos"]):
                col = self.piel[min(i + 1, len(self.piel) - 1)] if len(self.piel) > 1 else self.piel[0]
                cy = oy + M - ry + 2 * ry * p * 0.5
                top = oy + M - ry - 2
                d.ellipse((ox + M - rx, top, ox + M + rx, top + 2 * ry * p + 4), fill=col)
                y_l = top + 2 * ry * p + 1
                d.arc((ox + M - rx, y_l - ry * 0.6, ox + M + rx, y_l + ry * 0.6), 10, 170, fill=(30, 18, 16), width=3)
        b = e.get("boca", 0)
        if r["boca"].get("propia"):
            # boca dibujada siempre (tapa la del dibujo original) para poder cambiar la expresión
            mx, my, mw = r["boca"]["x"] + M, r["boca"]["y"] + M, r["boca"]["ancho"]
            piel = self.piel[0]
            d.ellipse((mx - mw * 0.75, my - 11, mx + mw * 0.75, my + 12), fill=piel)
            if b <= 0.06:
                k = e.get("gesto_boca", 0) * 8           # negativo = comisuras hacia abajo (∩), positivo = sonrisa
                if abs(k) < 1:
                    d.line([(mx - mw / 2, my), (mx + mw / 2, my)], fill=(70, 30, 25), width=3)
                elif k < 0:
                    d.arc((mx - mw / 2, my - k * 0.5 + k, mx + mw / 2, my - k * 0.5 - k), 195, 345, fill=(70, 30, 25), width=3)
                else:
                    d.arc((mx - mw / 2, my - k, mx + mw / 2, my + k), 15, 165, fill=(70, 30, 25), width=3)
                return
        if b > 0.06:
            mx, my, mw = r["boca"]["x"] + M, r["boca"]["y"] + M, r["boca"]["ancho"]
            ab = 3 + b * mw * 0.5
            an = mw * (0.82 + 0.12 * b)
            labio = tuple(r["boca"].get("labio", (120, 50, 45)))
            d.ellipse((mx - an / 2 - 2, my - ab * 0.35 - 2, mx + an / 2 + 2, my + ab * 0.65 + 2), fill=labio)
            d.ellipse((mx - an / 2 + 2, my - ab * 0.35 + 1, mx + an / 2 - 2, my + ab * 0.65 - 1), fill=(58, 18, 22))
            if b > 0.35:
                d.chord((mx - an / 2 + 5, my - ab * 0.35 + 1, mx + an / 2 - 5, my + ab * 0.2), 180, 360,
                        fill=(236, 230, 222))


def envolvente(audio, sr, fps):
    """Volumen por cuadro, normalizado 0..1, para mover la boca."""
    n = int(len(audio) / sr * fps) + 1
    paso = sr / fps
    v = np.array([np.sqrt(np.mean(audio[int(i * paso):int((i + 1) * paso)] ** 2) + 1e-9) for i in range(n)])
    v = v / (np.percentile(v, 95) + 1e-6)
    v = np.clip((v - 0.12) / 0.88, 0, 1)
    # la boca no aletea: se suaviza y se cierra en pausas cortas
    v = np.convolve(v, [0.25, 0.5, 0.25], mode="same")
    return v


def cargar(ruta_rig):
    rig = json.load(open(ruta_rig, encoding="utf-8"))
    base = os.path.dirname(ruta_rig)
    return {k: Titere(os.path.join(base, "..", "..", v["imagen"]) if not os.path.isabs(v["imagen"]) else v["imagen"], v)
            for k, v in rig.items()}
