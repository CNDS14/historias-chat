"""Piloto de animación tipo serie con títeres recortados: enfrentamiento en la oficina (Lucía vs. Andrés).

Uso: python personajes/piloto_oficina.py <carpeta_con_lineas.json> <salida.mp4>
lineas.json: [{quien, texto, emocion, wav, dur}], voces naturales ya generadas.
"""
import json
import math
import os
import subprocess
import sys

import numpy as np
import soundfile as sf
from PIL import Image, ImageDraw, ImageFilter, ImageFont

RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, RAIZ)
from motor import audio, marca, titeres  # noqa: E402

W, H, FPS = 1080, 1920, 24
ESC = 1.5                      # el escenario se arma a 1.5× para poder acercar la cámara sin perder nitidez
SW, SH = int(W * ESC), int(H * ESC)
SR = 44100


def ease(x):
    x = min(1, max(0, x))
    return x * x * (3 - 2 * x)


def fuente(n, t):
    return ImageFont.truetype(os.path.join(RAIZ, "fuentes", n), t)


# ---------------- guion: líneas, gestos y planos ----------------
GESTOS = {   # ángulos (izq: negativo = abre hacia afuera; der: positivo = abre hacia afuera)
    "reposo": dict(),
    "senala": dict(hombro_der=62, codo_der=8, hombro_izq=-4),
    "manos_abiertas": dict(hombro_izq=-16, codo_izq=-38, hombro_der=16, codo_der=38),
    "grito": dict(hombro_izq=-38, codo_izq=-30, hombro_der=40, codo_der=34),
    "pecho": dict(hombro_der=-6, codo_der=-125, hombro_izq=-3),
    "miedo": dict(hombro_izq=4, codo_izq=118, hombro_der=-4, codo_der=-118),
    "brazos_tensos": dict(hombro_izq=-6, hombro_der=6),
}
LINEA_GESTO = [("lucia", "senala"), ("andres", "manos_abiertas"), ("lucia", "grito"), ("andres", "pecho"),
               ("lucia", "miedo")]


def armar_linea_tiempo(lineas):
    """Devuelve los tiempos de cada línea y la lista de planos (inicio, fin, tipo, sujeto)."""
    t = 1.0
    tiempos, planos = [], [(0, 1.0, "general", None)]
    pausas = [0.55, 0.45, 0.65, 0.75, 0.0]
    reaccion = [("andres", 0.55), None, ("andres", 0.6), None, None]
    for i, ln in enumerate(lineas):
        quien = ln["quien"]
        ini, fin = t, t + ln["dur"]
        tipo = "general_empuje" if ln["emocion"] == "grito" else "medio"
        planos.append((ini - 0.15, fin + 0.2, tipo, quien))
        tiempos.append((ini, fin))
        t = fin + 0.2
        if reaccion[i]:
            who, d = reaccion[i]
            planos.append((t, t + d, "primer", who))
            t += d
        t += pausas[i] - 0.2 if pausas[i] > 0.2 else 0
    planos.append((t, t + 2.4, "cierre", None))
    total = t + 2.4
    # que los planos queden contiguos
    for k in range(1, len(planos)):
        a = planos[k - 1]
        planos[k - 1] = (a[0], planos[k][0], a[2], a[3])
    return tiempos, planos, total


class Piloto:
    def __init__(self, carpeta):
        self.lineas = json.load(open(os.path.join(carpeta, "lineas.json"), encoding="utf-8"))
        self.tiempos, self.planos, self.total = armar_linea_tiempo(self.lineas)
        self.T = titeres.cargar(os.path.join(RAIZ, "personajes", "titeres", "rig.json"))
        # audio y envolventes
        n = int(self.total * SR) + SR
        self.voz = np.zeros(n, np.float32)
        self.env = {k: np.zeros(int(self.total * FPS) + FPS) for k in self.T}
        for ln, (ini, fin) in zip(self.lineas, self.tiempos):
            a, sr = sf.read(ln["wav"], dtype="float32")
            if a.ndim > 1:
                a = a.mean(1)
            i0 = int(ini * SR)
            self.voz[i0:i0 + len(a)] += a[: n - i0]
            e = titeres.envolvente(a, sr, FPS)
            f0 = int(round(ini * FPS))
            self.env[ln["quien"]][f0:f0 + len(e)] = np.maximum(self.env[ln["quien"]][f0:f0 + len(e)], e[: len(self.env[ln["quien"]]) - f0])
        # fondo del escenario
        f = Image.open(os.path.join(RAIZ, "personajes", "fondos_piloto", "fondo_oficina.png")).convert("RGB")
        f = f.resize((SW, int(f.height * SW / f.width)), Image.LANCZOS)
        self.fondo = f.crop((0, 0, SW, SH)).filter(ImageFilter.GaussianBlur(2.2))
        # posiciones en el escenario (pies)
        self.esc_t = 1.18
        self.pos = {"lucia": (SW * 0.31, SH * 0.955), "andres": (SW * 0.71, SH * 0.955)}
        self._luz = self._mapa_luz()
        self._sombras()
        self.f_sub = fuente("Inter-Bold.otf", 56)
        self.f_quien = fuente("Inter-Bold.otf", 30)
        self.f_gancho = fuente("Inter-Black.otf", 54)
        self._subs = {}
        r = np.random.default_rng(7)
        self.parpadeos = {k: np.cumsum(r.uniform(2.2, 4.2, 20)) - r.uniform(0, 2) for k in self.T}
        self.grano = [r.normal(0, 5, (H // 2, W // 2)).repeat(2, 0).repeat(2, 1) for _ in range(4)]
        yy, xx = np.mgrid[0:H, 0:W]
        d = np.sqrt(((xx - W / 2) / (W * 0.62)) ** 2 + ((yy - H / 2) / (H * 0.6)) ** 2)
        self.vin = np.clip(1.1 - 0.55 * d ** 2, 0.3, 1)[..., None].astype(np.float32)

    def _mapa_luz(self):
        """Luz de la escena para los personajes: ambiente azulado de noche + la lámpara cálida de la derecha."""
        yy, xx = np.mgrid[0:SH:4, 0:SW:4].astype(np.float32)
        base = np.dstack([np.full_like(xx, 0.70), np.full_like(xx, 0.76), np.full_like(xx, 0.90)])
        lx, ly = SW * 0.80, SH * 0.60
        d = np.sqrt((xx - lx) ** 2 + ((yy - ly) * 0.7) ** 2) / (SW * 0.55)
        k = np.clip(1 - d, 0, 1) ** 1.6
        calida = np.dstack([k * 0.42, k * 0.26, k * 0.02])
        m = np.clip(base + calida, 0, 1.15)
        return np.asarray(Image.fromarray((m / 1.15 * 255).astype(np.uint8)).resize((SW, SH), Image.BILINEAR),
                          dtype=np.float32) / 255 * 1.15

    def _sombras(self):
        s = Image.new("L", (SW, SH), 0)
        d = ImageDraw.Draw(s)
        for k, (x, y) in self.pos.items():
            d.ellipse((x - 230, y - 34, x + 230, y + 30), fill=150)
        s = s.filter(ImageFilter.GaussianBlur(18))
        negro = Image.new("RGB", (SW, SH), (4, 4, 8))
        self.fondo = Image.composite(negro, self.fondo, s)

    # --------- estado de cada personaje en el tiempo t ---------
    def _gesto(self, quien, t):
        e = {}
        for (q, g), (ini, fin), ln in zip(LINEA_GESTO, self.tiempos, self.lineas):
            if q != quien:
                continue
            a = ease((t - (ini - 0.25)) / 0.4) * (1 - ease((t - (fin + 0.35)) / 0.5))
            if g == "miedo":   # el miedo se queda: no baja las manos
                a = ease((t - (ini - 0.25)) / 0.5)
            for k, v in GESTOS[g].items():
                e[k] = e.get(k, 0) + v * a
        return e

    def estado(self, quien, t):
        f = int(t * FPS)
        env = self.env[quien]
        b = float(env[f]) if f < len(env) else 0.0
        fase = 0.0 if quien == "lucia" else 1.7
        e = self._gesto(quien, t)
        e["aliento"] = 0.5 + 0.5 * math.sin(2 * math.pi * t / 3.3 + fase)
        e["boca"] = b
        e["gesto_boca"] = {"triste": -1, "miedo": -0.6, "grito": -0.4}.get(self._emocion(quien, t), -0.35)
        # movimiento de reposo: nunca quieto del todo
        e["hombro_izq"] = e.get("hombro_izq", 0) - 1.2 - 1.2 * math.sin(t * 1.3 + fase)
        e["hombro_der"] = e.get("hombro_der", 0) + 1.2 + 1.2 * math.sin(t * 1.1 + fase + 1)
        e["codo_izq"] = e.get("codo_izq", 0) - 3 * b * math.sin(t * 7 + fase)
        e["codo_der"] = e.get("codo_der", 0) + 3 * b * math.sin(t * 6 + fase)
        hacia = 1 if quien == "lucia" else -1          # mira al otro
        cab = -hacia * 2.2 + 1.3 * math.sin(t * 0.9 + fase) + 2.2 * b * math.sin(t * 8.5 + fase)
        emo = self._emocion(quien, t)
        if emo == "grito":
            cab += 3.2 * math.sin(t * 13)
        if emo in ("triste", "miedo"):
            cab += hacia * 3.5
        e["cabeza"] = cab
        e["cabeza_dx"] = hacia * 5
        p = 0
        for tb in self.parpadeos[quien]:
            if 0 <= t - tb < 0.16:
                p = 1 - abs((t - tb) / 0.08 - 1)
        e["parpadeo"] = p
        return e

    def _emocion(self, quien, t):
        for ln, (ini, fin) in zip(self.lineas, self.tiempos):
            if ln["quien"] == quien and ini - 0.2 <= t <= fin + 0.4:
                return ln["emocion"]
        return None

    # --------- cámara ---------
    def camara(self, t):
        for ini, fin, tipo, quien in self.planos:
            if ini <= t < fin:
                break
        p = (t - ini) / max(0.01, fin - ini)
        if tipo in ("general", "cierre"):
            z, cx, cy = 1.0 + 0.05 * p, SW / 2, SH / 2
        elif tipo == "general_empuje":
            z = 1.0 + 0.45 * ease(p * 1.6)
            x, _ = self.pos[quien]
            cx, cy = SW / 2 + (x - SW / 2) * 0.45 * ease(p * 1.6), SH * 0.5 - SH * 0.08 * ease(p * 1.6)
        elif tipo == "primer":   # reacción: primer plano de la cara
            z = 2.7 + 0.1 * p
            x, y = self.pos[quien]
            cx, cy = x, y - 1300 * self.esc_t * 0.86
        else:   # medio: de la cintura para arriba, con un acercamiento lento
            z = 1.85 + 0.08 * p
            x, y = self.pos[quien]
            cx, cy = x, y - 1300 * self.esc_t * 0.62
        # temblor leve en el grito
        if self._emocion("lucia", t) == "grito" and tipo == "general_empuje":
            cx += 6 * math.sin(t * 37)
            cy += 5 * math.sin(t * 29)
        return z, cx, cy, tipo

    # --------- cuadro ---------
    def cuadro(self, t):
        z, cx, cy, tipo = self.camara(t)
        cw, ch = SW / z, SH / z
        x0 = min(max(0, cx - cw / 2), SW - cw)
        y0 = min(max(0, cy - ch / 2), SH - ch)
        caja = (x0, y0, x0 + cw, y0 + ch)
        # personajes en una capa (para iluminarlos aparte del fondo)
        capa = Image.new("RGBA", (SW, SH), (0, 0, 0, 0))
        orden = ["andres", "lucia"]
        for q in orden:
            e = self.estado(q, t)
            im = self.T[q].cuadro(e)
            tt = self.T[q]
            esc = self.esc_t
            avance = 0
            if self._emocion(q, t) == "grito":   # da un paso hacia él
                ini = [a for (a, b), ln in zip(self.tiempos, self.lineas) if ln["emocion"] == "grito"][0]
                avance = ease((t - ini + 0.2) / 0.5)
            elif q == "lucia" and t > [a for (a, b), ln in zip(self.tiempos, self.lineas) if ln["emocion"] == "grito"][0]:
                avance = 1
            esc *= 1 + 0.035 * avance
            im = im.resize((int(im.width * esc), int(im.height * esc)), Image.BICUBIC)
            px, py = self.pos[q]
            px += 55 * avance * (1 if q == "lucia" else -1)
            ax = (titeres.MARGEN + tt.centro_x) * esc
            ay = (titeres.MARGEN + tt.pies_y) * esc
            capa.alpha_composite(im, (int(px - ax), int(py - ay)))
        # recorte de cámara antes de iluminar (más rápido)
        cap = capa.crop(tuple(int(v) for v in caja)).resize((W, H), Image.BICUBIC)
        luz = self._luz[int(y0):int(y0 + ch), int(x0):int(x0 + cw)]
        luz = np.asarray(Image.fromarray(np.clip(luz / 1.15 * 255, 0, 255).astype(np.uint8)).resize((W, H)),
                         np.float32) / 255 * 1.15
        rgb = np.asarray(cap.convert("RGB"), np.float32) * luz
        a = np.asarray(cap.getchannel("A"), np.float32)[..., None] / 255
        fondo = self.fondo.crop(tuple(int(v) for v in caja)).resize((W, H), Image.BICUBIC)
        fb = np.asarray(fondo, np.float32)
        if tipo in ("medio", "primer"):   # profundidad de campo: el fondo más desenfocado y oscuro en planos cerrados
            fb = np.asarray(fondo.filter(ImageFilter.GaussianBlur(6)), np.float32) * 0.82
        out = fb * (1 - a) + rgb * a
        out = out * self.vin + self.grano[int(t * 12) % 4][..., None]
        if tipo == "cierre":
            p = (t - [pl for pl in self.planos if pl[2] == "cierre"][0][0]) / 2.4
            out *= 1 - 0.8 * ease((p - 0.15) / 0.45)
        img = Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))
        img = self._textos(img, t, tipo)
        return img

    def _textos(self, img, t, tipo):
        d = ImageDraw.Draw(img)
        ma = marca.marca_agua(48)
        if t < 3.2:   # gancho
            a = int(255 * min(1, (3.2 - t) / 0.4) * min(1, t / 0.25 + 0.2))
            capa = Image.new("RGBA", img.size, (0, 0, 0, 0))
            dc = ImageDraw.Draw(capa)
            for i, txt in enumerate(["Encontró su nombre", "en el cajón de él…"]):
                dc.text((W / 2, 230 + i * 72), txt, font=self.f_gancho, fill=(255, 255, 255, a), anchor="mm",
                        stroke_width=8, stroke_fill=(0, 0, 0, int(a * 0.85)))
            img = img.convert("RGBA")
            img.alpha_composite(capa)
            img = img.convert("RGB")
            d = ImageDraw.Draw(img)
        for ln, (ini, fin) in zip(self.lineas, self.tiempos):
            if ini - 0.05 <= t < fin + 0.3:
                quien = "LUCÍA" if ln["quien"] == "lucia" else "ANDRÉS"
                palabras, lineas, l = ln["texto"].split(), [], ""
                for p in palabras:
                    pr = (l + " " + p).strip()
                    if d.textlength(pr, font=self.f_sub) > 900 and l:
                        lineas.append(l)
                        l = p
                    else:
                        l = pr
                lineas.append(l)
                y = 1500 - (len(lineas) - 1) * 36
                d.text((W / 2, y - 58), quien, font=self.f_quien, fill=marca.AMBAR, anchor="mm", stroke_width=5,
                       stroke_fill=(0, 0, 0))
                for li in lineas:
                    d.text((W / 2, y), li, font=self.f_sub, fill=(255, 255, 255), anchor="mm", stroke_width=8,
                           stroke_fill=(8, 6, 10))
                    y += 72
        if tipo == "cierre":
            p = (t - [pl for pl in self.planos if pl[2] == "cierre"][0][0]) / 2.4
            if p > 0.3:
                a = int(255 * ease((p - 0.3) / 0.25))
                capa = Image.new("RGBA", img.size, (0, 0, 0, 0))
                dc = ImageDraw.Draw(capa)
                dc.text((W / 2, 820), "¿Protegerla de quién?", font=self.f_gancho, fill=(255, 255, 255, a), anchor="mm",
                        stroke_width=8, stroke_fill=(0, 0, 0, a))
                dc.text((W / 2, 905), "Parte 2 mañana", font=fuente("Inter-Bold.otf", 40),
                        fill=marca.AMBAR + (a,), anchor="mm", stroke_width=6, stroke_fill=(0, 0, 0, a))
                img = img.convert("RGBA")
                img.alpha_composite(capa)
                img = img.convert("RGB")
        img.paste(ma, ((W - ma.width) // 2, 1640), ma)
        return img

    def render(self, salida):
        tmp = salida + ".wav"
        n = int(self.total * SR)
        mus = audio.base_musical(self.total, "suspenso", 3)
        if len(mus) < n:
            mus = np.pad(mus, (0, n - len(mus)))
        mezcla = self.voz[:n] + 0.09 * mus[:n] / (np.abs(mus).max() + 1e-6)
        mezcla = mezcla / max(1, np.abs(mezcla).max() / 0.95)
        sf.write(tmp, mezcla, SR)
        p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                              "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", tmp, "-c:v", "libx264",
                              "-preset", "medium", "-crf", "20", "-maxrate", "6M", "-bufsize", "12M",
                              "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-shortest",
                              "-movflags", "+faststart", salida], stdin=subprocess.PIPE)
        nf = int(self.total * FPS)
        for i in range(nf):
            p.stdin.write(self.cuadro(i / FPS).tobytes())
            if i % 48 == 0:
                print(f"{i}/{nf}", flush=True)
        p.stdin.close()
        p.wait()
        os.remove(tmp)


if __name__ == "__main__":
    pil = Piloto(sys.argv[1])
    if len(sys.argv) > 3:   # cuadros de prueba
        for t in map(float, sys.argv[3].split(",")):
            pil.cuadro(t).save(sys.argv[2].replace(".mp4", f"_{t:.1f}.png"))
    else:
        pil.render(sys.argv[2])
