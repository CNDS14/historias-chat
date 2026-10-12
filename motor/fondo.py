"""Fondos de "gameplay" generados por código: únicos por semilla y sin derechos de terceros.

Se dibujan a media resolución (540x960) y se escalan al componer.
Estilos:
  carrera  — corredor en 3 carriles visto desde atrás, en perspectiva.
  salto    — cubo que salta obstáculos en desplazamiento lateral con paralaje.
"""
import math, random
from PIL import Image, ImageDraw

W, H = 540, 960

PALETAS = {
    "atardecer": dict(cielo=[(255, 140, 90), (120, 60, 140)], suelo=(70, 45, 70), via=(52, 34, 58), durmiente=(95, 70, 95),
                      borde=(255, 200, 120), obst=[(255, 90, 90), (90, 200, 255), (255, 210, 70)], moneda=(255, 215, 60),
                      jugador=(40, 220, 170), gorra=(255, 80, 120), lejos=(70, 40, 90)),
    "neon":      dict(cielo=[(20, 10, 45), (60, 20, 90)], suelo=(18, 14, 34), via=(26, 20, 48), durmiente=(70, 40, 140),
                      borde=(0, 240, 255), obst=[(255, 40, 160), (0, 240, 255), (180, 255, 60)], moneda=(255, 230, 80),
                      jugador=(255, 255, 255), gorra=(255, 40, 160), lejos=(40, 20, 80)),
    "dia":       dict(cielo=[(120, 200, 255), (200, 235, 255)], suelo=(110, 170, 90), via=(150, 150, 160), durmiente=(120, 110, 100),
                      borde=(255, 255, 255), obst=[(240, 80, 60), (60, 120, 240), (250, 190, 40)], moneda=(255, 200, 0),
                      jugador=(250, 120, 40), gorra=(40, 60, 200), lejos=(90, 140, 200)),
    "nieve":     dict(cielo=[(170, 200, 230), (235, 240, 250)], suelo=(225, 232, 242), via=(190, 200, 215), durmiente=(150, 160, 180),
                      borde=(90, 160, 230), obst=[(220, 60, 80), (60, 90, 170), (40, 160, 120)], moneda=(250, 190, 20),
                      jugador=(220, 50, 60), gorra=(30, 30, 40), lejos=(150, 175, 210)),
}


def _gradiente(c1, c2, h):
    img = Image.new("RGB", (1, h))
    for y in range(h):
        k = y / max(1, h - 1)
        img.putpixel((0, y), tuple(int(c1[i] + (c2[i] - c1[i]) * k) for i in range(3)))
    return img.resize((W, h))


class Carrera:
    HOR = 640          # horizonte (escondido detrás del celular)
    C = H - HOR        # escala vertical: z=1 llega al borde inferior
    SX = 170           # px por unidad lateral a z=1
    ZJ = 1.35          # profundidad del jugador
    VEL = 7.0          # unidades por segundo

    def __init__(self, seed, paleta):
        self.r = random.Random(seed)
        self.p = PALETAS[paleta]
        self.cielo = _gradiente(*self.p["cielo"], self.HOR + 4)
        # pista pregenerada: filas de obstáculos con al menos un carril libre
        self.filas = []
        z = 6.0
        for _ in range(900):
            z += self.r.uniform(2.2, 4.2)
            bloq = self.r.sample([-1, 0, 1], self.r.choice([1, 1, 2]))
            libres = [l for l in (-1, 0, 1) if l not in bloq]
            self.filas.append(dict(z=z, bloq=bloq, libres=libres, tipo=[self.r.randrange(3) for _ in bloq],
                                   moneda=self.r.choice(libres) if self.r.random() < 0.7 else None))
        # plan del jugador: carril objetivo por fila (el libre más cercano)
        lane = 0
        for f in self.filas:
            lane = min(f["libres"], key=lambda l: (abs(l - lane), self.r.random()))
            f["obj"] = lane
        self.edificios = []
        z = 1.0
        for _ in range(1600):
            z += self.r.uniform(0.9, 2.0)
            self.edificios.append((z, self.r.choice([-1, 1]), self.r.uniform(0.8, 2.6), self.r.choice(self.p["obst"])))

    def _sy(self, z):
        return self.HOR + self.C / z

    def _sx(self, x, z):
        return W / 2 + x * self.SX / z

    def lane_en(self, d):
        """Posición lateral suave del jugador cuando la cámara va en d."""
        prev = 0.0
        for f in self.filas:
            rel = f["z"] - d
            if rel > self.ZJ - 0.3:
                k = min(1.0, max(0.0, (3.2 - rel) / (3.2 - self.ZJ - 0.2)))
                k = k * k * (3 - 2 * k)
                return prev + (f["obj"] - prev) * k
            prev = f["obj"]
        return prev

    def frame(self, t):
        d = t * self.VEL
        img = Image.new("RGB", (W, H), self.p["suelo"])
        img.paste(self.cielo, (0, 0))
        dr = ImageDraw.Draw(img)
        # silueta lejana
        for i in range(12):
            x = (i * 61 + int(d * 2)) % (W + 80) - 40
            h = 40 + (i * 37) % 90
            dr.rectangle([x, self.HOR - h, x + 46, self.HOR], fill=self.p["lejos"])
        dr.rectangle([0, self.HOR, W, H], fill=self.p["suelo"])
        # vía
        zn, zf = 0.95, 40
        poly = [(self._sx(-1.6, zf), self._sy(zf)), (self._sx(1.6, zf), self._sy(zf)),
                (self._sx(1.6, zn), self._sy(zn)), (self._sx(-1.6, zn), self._sy(zn))]
        dr.polygon(poly, fill=self.p["via"])
        # durmientes en movimiento
        paso = 0.45
        z0 = paso - (d % paso)
        z = z0 + 0.6
        while z < 30:
            y1, y2 = self._sy(z + 0.12), self._sy(z)
            dr.polygon([(self._sx(-1.6, z + .12), y1), (self._sx(1.6, z + .12), y1),
                        (self._sx(1.6, z), y2), (self._sx(-1.6, z), y2)], fill=self.p["durmiente"])
            z += paso
        for x in (-1.6, -0.5, 0.5, 1.6):
            dr.line([(self._sx(x, zf), self._sy(zf)), (self._sx(x, zn), self._sy(zn))], fill=self.p["borde"], width=3)
        # objetos de lejos a cerca
        objs = []
        for (ze, lado, alto, col) in self.edificios:
            rel = ze - d
            if 0.7 < rel < 30:
                objs.append((rel, "edif", lado, alto, col))
        for f in self.filas:
            rel = f["z"] - d
            if rel < 0.6:
                continue
            if rel > 30:
                break
            for l, tp in zip(f["bloq"], f["tipo"]):
                objs.append((rel, "obst", l, tp, None))
            if f["moneda"] is not None and rel > self.ZJ + 0.05:
                objs.append((rel, "moneda", f["moneda"], 0, None))
        objs.sort(key=lambda o: -o[0])
        jug_dibujado = False
        for o in objs:
            rel = o[0]
            if not jug_dibujado and rel < self.ZJ:
                self._jugador(dr, t, d)
                jug_dibujado = True
            s = self.SX / rel
            yb = self._sy(rel)
            if o[1] == "edif":
                x0 = self._sx(o[2] * 2.2, rel)
                w = 1.2 * s
                h = o[3] * self.C / rel
                xa, xb = (x0 - w, x0) if o[2] < 0 else (x0, x0 + w)
                dr.rectangle([xa, yb - h, xb, yb], fill=tuple(int(c * 0.55) for c in o[4]))
                for vy in range(int(yb - h + 8), int(yb - 6), max(6, int(h / 7))):
                    dr.rectangle([xa + w * .2, vy, xb - w * .2, vy + max(2, h / 18)], fill=tuple(min(255, int(c * 0.9) + 40) for c in o[4]))
            elif o[1] == "obst":
                col = self.p["obst"][o[3]]
                cx = self._sx(o[2], rel)
                w = 0.8 * s
                h = (0.55 if o[3] != 1 else 0.9) * self.C / rel
                dr.rounded_rectangle([cx - w / 2, yb - h, cx + w / 2, yb], radius=max(1, w * .08), fill=col)
                dr.rectangle([cx - w / 2, yb - h * .62, cx + w / 2, yb - h * .45], fill=(255, 255, 255))
            else:
                cx = self._sx(o[2], rel)
                r = 0.16 * s
                cy = yb - 0.35 * self.C / rel
                dr.ellipse([cx - r, cy - r, cx + r, cy + r], fill=self.p["moneda"], outline=(255, 255, 255), width=max(1, int(r * .15)))
        if not jug_dibujado:
            self._jugador(dr, t, d)
        return img

    def _jugador(self, dr, t, d):
        lane = self.lane_en(d)
        s = self.SX / self.ZJ
        cx = self._sx(lane, self.ZJ)
        yb = self._sy(self.ZJ)
        salto = max(0.0, math.sin(t * 2.1)) ** 8 * 0.35
        yb -= salto * self.C / self.ZJ
        u = s / 170
        fase = math.sin(t * 16)
        p = self.p
        # sombra
        dr.ellipse([cx - 40 * u, self._sy(self.ZJ) - 10 * u, cx + 40 * u, self._sy(self.ZJ) + 6 * u], fill=(0, 0, 0))
        # piernas
        for lado, f in ((-1, fase), (1, -fase)):
            lx = cx + lado * 16 * u
            dr.rounded_rectangle([lx - 9 * u, yb - 70 * u + f * 10 * u, lx + 9 * u, yb - 4 * u + f * 10 * u], radius=6 * u, fill=(40, 40, 60))
        # cuerpo
        dr.rounded_rectangle([cx - 34 * u, yb - 150 * u, cx + 34 * u, yb - 62 * u], radius=18 * u, fill=p["jugador"])
        # brazos
        for lado, f in ((-1, -fase), (1, fase)):
            ax = cx + lado * 40 * u
            dr.rounded_rectangle([ax - 8 * u, yb - 140 * u + f * 12 * u, ax + 8 * u, yb - 85 * u + f * 12 * u], radius=6 * u, fill=p["jugador"])
        # cabeza y gorra (vista de espaldas)
        dr.ellipse([cx - 26 * u, yb - 205 * u, cx + 26 * u, yb - 150 * u], fill=(230, 180, 140))
        dr.chord([cx - 28 * u, yb - 210 * u, cx + 28 * u, yb - 160 * u], 180, 360, fill=p["gorra"])
        # mochila
        dr.rounded_rectangle([cx - 22 * u, yb - 140 * u, cx + 22 * u, yb - 90 * u], radius=10 * u, fill=p["gorra"])


class Salto:
    SUELO = 900
    VEL = 260  # px/s

    def __init__(self, seed, paleta):
        self.r = random.Random(seed)
        self.p = PALETAS[paleta]
        self.cielo = _gradiente(*self.p["cielo"], H)
        self.obst = []
        x = 500
        for _ in range(700):
            x += self.r.uniform(170, 330)
            self.obst.append((x, self.r.choice(["pico", "pico2", "bloque"])))
        self.nubes = [(self.r.uniform(0, 4000), self.r.uniform(80, 760), self.r.uniform(30, 80)) for _ in range(40)]
        self.montes = [(i * 140 + self.r.uniform(-40, 40), self.r.uniform(120, 260)) for i in range(200)]

    def _altura(self, xw):
        """El cubo salta cada obstáculo con una parábola centrada en él."""
        for (ox, tp) in self.obst:
            dx = xw - ox
            if dx < -90:
                return 0.0
            if dx <= 90:
                k = 1 - (dx / 90) ** 2
                return k * (130 if tp == "bloque" else 105)
        return 0.0

    def frame(self, t):
        img = self.cielo.copy()
        dr = ImageDraw.Draw(img)
        cam = t * self.VEL
        for (nx, ny, nr) in self.nubes:
            x = (nx - cam * 0.2) % 4000 - 200
            if -100 < x < W + 100:
                dr.ellipse([x - nr, ny - nr * .5, x + nr, ny + nr * .5], fill=tuple(min(255, c + 40) for c in self.p["cielo"][1]))
        for (mx, mh) in self.montes:
            x = mx - cam * 0.45
            if -200 < x < W + 200:
                dr.polygon([(x - 120, self.SUELO), (x, self.SUELO - mh), (x + 120, self.SUELO)], fill=self.p["lejos"])
        dr.rectangle([0, self.SUELO, W, H], fill=self.p["suelo"])
        for i in range(-1, 12):
            x = i * 60 - (cam % 60)
            dr.rectangle([x, self.SUELO, x + 30, self.SUELO + 14], fill=self.p["durmiente"])
        dr.line([(0, self.SUELO), (W, self.SUELO)], fill=self.p["borde"], width=4)
        px = 150
        for (ox, tp) in self.obst:
            x = ox - cam + px
            if x < -60:
                continue
            if x > W + 60:
                break
            col = self.p["obst"][{"pico": 0, "pico2": 1, "bloque": 2}[tp]]
            if tp == "bloque":
                dr.rounded_rectangle([x - 26, self.SUELO - 52, x + 26, self.SUELO], radius=6, fill=col)
            else:
                n = 1 if tp == "pico" else 2
                for k in range(n):
                    bx = x - 18 * n + 36 * k
                    dr.polygon([(bx, self.SUELO), (bx + 18, self.SUELO - 46), (bx + 36, self.SUELO)], fill=col)
        h = self._altura(cam)
        ang = (cam / 180 * 90) if h > 0 else 0
        self._cubo(dr, px, self.SUELO - 22 - h, ang)
        # monedas en el aire
        for (ox, tp) in self.obst:
            x = ox - cam + px + 140
            if -20 < x < W + 20:
                dr.ellipse([x - 11, self.SUELO - 150, x + 11, self.SUELO - 128], fill=self.p["moneda"])
        return img

    def _cubo(self, dr, cx, cy, ang):
        a = math.radians(ang % 90)
        pts = []
        for k in range(4):
            th = a + math.pi / 4 + k * math.pi / 2
            pts.append((cx + 31 * math.cos(th), cy + 31 * math.sin(th)))
        dr.polygon(pts, fill=self.p["jugador"], outline=(0, 0, 0))
        dr.ellipse([cx - 7, cy - 7, cx + 7, cy + 7], fill=self.p["gorra"])


ESTILOS = {"carrera": Carrera, "salto": Salto}


def crear(estilo, seed, paleta):
    return ESTILOS[estilo](seed, paleta)
