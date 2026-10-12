"""El celular: encabezado, burbujas animadas, barra de escritura, gancho y tarjeta final.

Todo se dibuja a resolución completa (1080x1920) como capa RGBA que se pone sobre el fondo.
"""
import hashlib, math
from PIL import Image, ImageDraw
from . import texto as tx
from . import marca

W, H = 1080, 1920
PX, PY, PW, PH = 92, 330, 896, 1110          # marco del celular (zona segura de TikTok y Reels)
BISEL = 16
SX, SY, SW, SH = PX + BISEL, PY + BISEL, PW - 2 * BISEL, PH - 2 * BISEL   # pantalla
BARRA_ESTADO, ENCAB, ENTRADA = 54, 118, 108
CHAT_TOP = SY + BARRA_ESTADO + ENCAB
CHAT_BOT = SY + SH - ENTRADA
MAX_BURBUJA = int(SW * 0.72)

TEMAS = {
    "noche":  dict(fondo=(14, 17, 24), encab=(26, 30, 40), texto=(240, 242, 248), sub=(140, 150, 170),
                   mio=(56, 112, 240), mio_txt=(255, 255, 255), otro=(40, 44, 56), otro_txt=(235, 238, 245),
                   entrada=(26, 30, 40), campo=(44, 48, 60), sistema=(40, 44, 56), acento=(56, 112, 240)),
    "claro":  dict(fondo=(239, 236, 244), encab=(250, 250, 252), texto=(20, 20, 28), sub=(120, 120, 135),
                   mio=(10, 122, 255), mio_txt=(255, 255, 255), otro=(255, 255, 255), otro_txt=(22, 22, 30),
                   entrada=(250, 250, 252), campo=(234, 232, 240), sistema=(222, 218, 232), acento=(10, 122, 255)),
    "rosa":   dict(fondo=(28, 16, 26), encab=(44, 24, 40), texto=(250, 236, 246), sub=(190, 150, 180),
                   mio=(226, 60, 140), mio_txt=(255, 255, 255), otro=(58, 36, 54), otro_txt=(250, 236, 246),
                   entrada=(44, 24, 40), campo=(66, 40, 60), sistema=(58, 36, 54), acento=(226, 60, 140)),
    "verde":  dict(fondo=(12, 22, 20), encab=(22, 36, 34), texto=(232, 246, 240), sub=(130, 165, 155),
                   mio=(22, 150, 110), mio_txt=(255, 255, 255), otro=(34, 50, 47), otro_txt=(232, 246, 240),
                   entrada=(22, 36, 34), campo=(38, 56, 52), sistema=(34, 50, 47), acento=(22, 170, 120)),
}

F_MSG = tx.fuente("Medium", 41)
F_HORA = tx.fuente("Regular", 23)
F_NOMBRE = tx.fuente("Bold", 38)
F_SUB = tx.fuente("Regular", 27)
F_SIS = tx.fuente("Medium", 28)
F_GANCHO = marca.display(47, b"Bold")      # tipografía de marca: se reconoce el canal en el feed
F_CHIP = tx.fuente("Bold", 30)
F_FINAL = tx.fuente("Black", 70)
F_FINAL2 = tx.fuente("SemiBold", 40)


def _pegar(capa, img, x, y):
    """alpha_composite que tolera coordenadas negativas (burbujas que salen por arriba)."""
    if y < 0:
        if -y >= img.height:
            return
        img = img.crop((0, -y, img.width, img.height))
        y = 0
    capa.alpha_composite(img, (x, y))


def _rebote(k):
    """easeOutBack suave: llega, se pasa un poquito y se asienta."""
    k = max(0.0, min(1.0, k))
    c1 = 1.2
    return 1 + (c1 + 1) * (k - 1) ** 3 + c1 * (k - 1) ** 2


def _ease(k):
    k = max(0.0, min(1.0, k))
    return 1 - (1 - k) ** 3


def _color_nombre(nombre):
    h = int(hashlib.md5(nombre.encode()).hexdigest()[:6], 16)
    pal = [(232, 93, 117), (76, 175, 255), (255, 170, 60), (120, 200, 120), (170, 120, 255), (60, 200, 200)]
    return pal[h % len(pal)]


class Telefono:
    def __init__(self, tema, contacto, hora, gancho, parte=None):
        self.t = TEMAS[tema]
        self.contacto = contacto
        self.hora = hora
        self.gancho = gancho
        self.parte = parte
        self._base = None
        self._cache_burbuja = {}

    # ---------- piezas estáticas ----------
    def base(self):
        if self._base is None:
            im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            d = ImageDraw.Draw(im)
            d.rounded_rectangle([PX + 6, PY + 14, PX + PW + 6, PY + PH + 14], 78, fill=(0, 0, 0, 90))
            d.rounded_rectangle([PX, PY, PX + PW, PY + PH], 78, fill=(12, 12, 16, 255))
            d.rounded_rectangle([SX, SY, SX + SW, SY + SH], 64, fill=self.t["fondo"] + (255,))
            # barra de estado + encabezado
            d.rounded_rectangle([SX, SY, SX + SW, SY + BARRA_ESTADO + ENCAB], 64, fill=self.t["encab"] + (255,))
            d.rectangle([SX, SY + 60, SX + SW, SY + BARRA_ESTADO + ENCAB], fill=self.t["encab"] + (255,))
            d.text((SX + 64, SY + 16), self.hora, font=tx.fuente("SemiBold", 26), fill=self.t["texto"])
            bx = SX + SW - 110
            d.rounded_rectangle([bx, SY + 20, bx + 46, SY + 40], 5, outline=self.t["texto"], width=2)
            d.rectangle([bx + 4, SY + 24, bx + 32, SY + 36], fill=self.t["texto"])
            d.rectangle([bx + 48, SY + 26, bx + 51, SY + 34], fill=self.t["texto"])
            for i in range(4):
                d.rectangle([bx - 50 + i * 9, SY + 38 - 5 - i * 4, bx - 44 + i * 9, SY + 38], fill=self.t["texto"])
            d.rounded_rectangle([SX + SW // 2 - 70, SY + 12, SX + SW // 2 + 70, SY + 44], 16, fill=(0, 0, 0, 255))
            # firma de marca: los ojos del búho viven en la isla del celular
            for ox in (-22, 22):
                cx, cy = SX + SW // 2 + ox, SY + 28
                d.ellipse([cx - 9, cy - 9, cx + 9, cy + 9], fill=marca.AMBAR + (255,))
                d.ellipse([cx - 1, cy - 4, cx + 7, cy + 4], fill=marca.NOCHE + (255,))
            y = SY + BARRA_ESTADO
            d.text((SX + 26, y + ENCAB // 2), "‹", font=tx.fuente("Regular", 70), fill=self.t["acento"], anchor="lm")
            # avatar
            cx, cy, r = SX + 120, y + ENCAB // 2, 40
            d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=_color_nombre(self.contacto) + (255,))
            ini = tx.sin_emojis(self.contacto)[:1].upper() or "?"
            d.text((cx, cy), ini, font=tx.fuente("Bold", 38), fill=(255, 255, 255), anchor="mm")
            tx.dibujar(im, (SX + 178, y + 20), self.contacto, F_NOMBRE, self.t["texto"])
            d.line([(SX, y + ENCAB), (SX + SW, y + ENCAB)], fill=self.t["campo"], width=2)
            # iconos de llamada (genéricos)
            ix = SX + SW - 70
            d.rounded_rectangle([ix - 60, cy - 14, ix - 24, cy + 14], 6, outline=self.t["acento"], width=4)
            d.polygon([(ix - 24, cy - 2), (ix - 8, cy - 12), (ix - 8, cy + 12), (ix - 24, cy + 2)], fill=self.t["acento"])
            # gancho arriba del celular
            self._gancho(im)
            ma = marca.marca_agua(52)
            im.alpha_composite(ma, ((W - ma.width) // 2, PY + PH + 22))
            self._base = im
        return self._base

    def _gancho(self, im):
        # la tipografía de marca es ancha: se busca que quepa en 2 líneas y se encoge un poco si no
        f = F_GANCHO
        lineas = tx.partir(self.gancho, f, W - 90)
        if len(lineas) > 2:
            f = marca.display(41, b"Bold")
            lineas = tx.partir(self.gancho, f, W - 80)
        lineas = lineas[:3]
        lh = int(f.size * 1.32)
        alto = len(lineas) * lh
        y = max(70, PY - 30 - alto)
        for l in lineas:
            w = tx.ancho(l, f)
            tx.dibujar(im, ((W - w) / 2, y), l, f, (255, 255, 255), stroke=7, stroke_color=(0, 0, 0))
            y += lh

    # ---------- burbujas ----------
    def burbuja(self, clave, texto, mio, hora, eliminado=False):
        k = (clave, eliminado)
        if k in self._cache_burbuja:
            return self._cache_burbuja[k]
        t = self.t
        if eliminado:
            texto = "🚫 Se eliminó este mensaje"
        f = F_MSG if not eliminado else tx.fuente("Regular", 36)
        lineas = tx.partir(texto, f, MAX_BURBUJA - 60)
        tw = max(tx.ancho(l, f) for l in lineas)
        hora_txt = hora + ("  ✓✓" if mio else "")
        hw = F_HORA.getlength(hora_txt)
        lh = 54
        ultima = tx.ancho(lineas[-1], f)
        cabe = ultima + hw + 24 <= MAX_BURBUJA - 60
        bw = int(max(tw, ultima + hw + 24 if cabe else hw) + 56)
        bh = int(len(lineas) * lh + 34 + (0 if cabe else 30))
        im = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        fondo = (t["mio"] if mio else t["otro"]) + (255,)
        d.rounded_rectangle([0, 0, bw - 1, bh - 1], 34, fill=fondo)
        col = t["mio_txt"] if mio else t["otro_txt"]
        if eliminado:
            col = tuple(int(c * .75) for c in col)
        y = 16
        for l in lineas:
            tx.dibujar(im, (28, y), l, f, col)
            y += lh
        hc = tuple(int(c * .7 + 40) for c in col)[:3]
        d.text((bw - 22 - hw, bh - 36), hora_txt, font=F_HORA, fill=hc)
        self._cache_burbuja[k] = im
        return im

    def escribiendo(self):
        k = ("__typing__", False)
        if k not in self._cache_burbuja:
            im = Image.new("RGBA", (150, 84), (0, 0, 0, 0))
            ImageDraw.Draw(im).rounded_rectangle([0, 0, 149, 83], 34, fill=self.t["otro"] + (255,))
            self._cache_burbuja[k] = im
        return self._cache_burbuja[k]

    def sistema(self, texto):
        k = ("__sis__" + texto, False)
        if k not in self._cache_burbuja:
            w = int(tx.ancho(texto, F_SIS) + 44)
            im = Image.new("RGBA", (w, 54), (0, 0, 0, 0))
            ImageDraw.Draw(im).rounded_rectangle([0, 0, w - 1, 53], 22, fill=self.t["sistema"] + (255,))
            tx.dibujar(im, (22, 10), texto, F_SIS, self.t["sub"])
            self._cache_burbuja[k] = im
        return self._cache_burbuja[k]

    # ---------- cuadro ----------
    def render(self, t, items, estado, entrada, final=None):
        """items: lista de dicts con t_in, t_out, tipo ('msg','typing','sis'), mio, img(t)->Image, h0.
        estado: texto bajo el nombre. entrada: texto en el campo (o '')."""
        im = self.base().copy()
        d = ImageDraw.Draw(im)
        # estado del contacto
        y = SY + BARRA_ESTADO
        col = self.t["acento"] if estado.startswith("escribiendo") else self.t["sub"]
        d.text((SX + 178, y + 66), estado, font=F_SUB, fill=col)
        # chat
        capa = Image.new("RGBA", (SW, CHAT_BOT - CHAT_TOP), (0, 0, 0, 0))
        vis = [it for it in items if it["t_in"] <= t and (it.get("t_out") is None or t < it["t_out"])]
        yb = capa.height - 22
        lado_previo = None
        for it in reversed(vis):
            b = it["img"](t)
            kp = (t - it["t_in"]) / 0.3
            h0 = it.get("h0", 0)
            animando = kp < 1
            if animando:
                # la burbuja crece desde su esquina y empuja el chat con un rebote suave;
                # el espacio que ocupa siempre es igual a lo que se dibuja, así nada se encima
                if h0:
                    esc = (h0 + (b.height - h0) * _rebote(kp)) / b.height
                else:
                    esc = max(0.02, _rebote(kp))
                h_eff = b.height * esc
            else:
                h_eff = b.height
            abajo = yb
            yb -= h_eff
            if abajo < 0:
                break
            ytop = abajo - b.height          # la burbuja siempre apoyada en su borde inferior
            if it["tipo"] == "sis":
                x = (SW - b.width) // 2
            elif it["mio"]:
                x = SW - 24 - b.width
            else:
                x = 24
            if animando:
                bb = b.resize((max(1, int(b.width * esc)), max(1, int(b.height * esc))), Image.BILINEAR)
                if it["tipo"] == "sis":
                    ox = (SW - bb.width) // 2
                else:
                    ox = x + (b.width - bb.width if it.get("mio") else 0)
                _pegar(capa, bb, int(ox), int(abajo - bb.height))
            else:
                _pegar(capa, b, int(x), int(ytop))
            if it["tipo"] == "typing" and not animando:
                cd = ImageDraw.Draw(capa)
                for i in range(3):
                    a = 0.5 + 0.5 * math.sin(t * 9 - i * 0.9)
                    c = tuple(int(v * (0.45 + 0.55 * a)) for v in self.t["sub"])
                    cx = x + 42 + i * 33
                    cd.ellipse([cx - 9, ytop + 42 - 9 - a * 5, cx + 9, ytop + 42 + 9 - a * 5], fill=c)
            # mensajes seguidos de la misma persona van más juntos, como en un chat real
            lado = it.get("lado")
            yb -= 6 if (lado_previo is not None and lado == lado_previo and lado != "sis") else 16
            lado_previo = lado
        # recortar el chat a la pantalla redondeada
        im.alpha_composite(capa, (SX, CHAT_TOP))
        # barra de entrada
        ye = CHAT_BOT
        d.rectangle([SX, ye, SX + SW, ye + 40], fill=self.t["entrada"] + (255,))
        d.rounded_rectangle([SX, ye, SX + SW, SY + SH], 64, fill=self.t["entrada"] + (255,))
        d.rounded_rectangle([SX + 30, ye + 18, SX + SW - 120, ye + 86], 34, fill=self.t["campo"] + (255,))
        if entrada:
            f = F_MSG
            vis_txt = entrada
            while tx.ancho(vis_txt, f) > SW - 230 and len(vis_txt) > 1:
                vis_txt = vis_txt[1:]
            xe = tx.dibujar(im, (SX + 60, ye + 28), vis_txt, f, self.t["texto"])
            if int(t * 3) % 2 == 0:
                d.rectangle([xe + 4, ye + 32, xe + 7, ye + 74], fill=self.t["acento"])
        else:
            d.text((SX + 60, ye + 33), "Mensaje", font=tx.fuente("Regular", 34), fill=self.t["sub"])
        cx, cy = SX + SW - 70, ye + 52
        d.ellipse([cx - 36, cy - 36, cx + 36, cy + 36], fill=self.t["acento"] + (255,))
        d.polygon([(cx - 14, cy - 16), (cx + 18, cy), (cx - 14, cy + 16), (cx - 8, cy)], fill=(255, 255, 255))
        if final is not None:
            k, cierre = final
            tarjeta = self.tarjeta_cierre(cierre)
            # baja como notificación sobre el encabezado del celular: zona segura de Reels
            # (abajo Facebook encima el texto del post) y los últimos mensajes quedan a la vista
            y = int(SY + 14 - (1 - _ease(k)) * (tarjeta.height + 40))
            capa = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            capa.alpha_composite(tarjeta, ((W - tarjeta.width) // 2, max(0, y)) if y >= 0 else ((W - tarjeta.width) // 2, 0),
                                 (0, -y if y < 0 else 0))
            mascara = Image.new("L", (W, H), 0)
            ImageDraw.Draw(mascara).rounded_rectangle([SX, SY, SX + SW, SY + SH], 64, fill=255)
            im.paste(capa, (0, 0), Image.composite(capa, Image.new("RGBA", (W, H)), mascara).getchannel("A"))
        return im

    def tarjeta_cierre(self, c):
        """Tarjeta amarilla del cierre. c: dict(pregunta, accion='seguir'|'comentar', siguiente, opciones)."""
        clave = ("__cierre__", c.get("pregunta"))
        if clave in self._cache_burbuja:
            return self._cache_burbuja[clave]
        ancho = SW - 24
        amarillo, tinta = marca.AMBAR, marca.NOCHE
        f1, f2, f3 = tx.fuente("Black", 50), tx.fuente("Bold", 35), tx.fuente("SemiBold", 28)
        l1 = tx.partir(c["pregunta"], f1, ancho - 80)[:2]
        alto = 30 + len(l1) * 60 + 14
        comentar = c.get("accion") == "comentar" and len(c.get("opciones", [])) >= 2
        alto += 86 if comentar else 52
        alto += 52
        im = Image.new("RGBA", (ancho, alto + 12), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle([6, 12, ancho - 1, alto + 11], 36, fill=(0, 0, 0, 110))
        d.rounded_rectangle([0, 0, ancho - 7, alto], 36, fill=amarillo + (255,))
        y = 30
        for l in l1:
            w = tx.ancho(l, f1)
            tx.dibujar(im, ((ancho - 7 - w) / 2, y), l, f1, tinta)
            y += 60
        y += 10
        if comentar:
            ops = c["opciones"][:2]
            cw = (ancho - 7 - 40 - 24) // 2
            for i, op in enumerate(ops):
                x0 = 20 + i * (cw + 24)
                d.rounded_rectangle([x0, y, x0 + cw, y + 70], 22, fill=tinta + (255,))
                d.ellipse([x0 + 14, y + 13, x0 + 58, y + 57], fill=amarillo + (255,))
                d.text((x0 + 36, y + 35), str(i + 1), font=tx.fuente("Black", 32), fill=tinta, anchor="mm")
                ft = f3
                txt = op
                while tx.ancho(txt, ft) > cw - 90 and len(txt) > 3:
                    txt = txt[:-2] + "…"
                tx.dibujar(im, (x0 + 72, y + 18), txt, ft, (255, 255, 255))
            y += 86
            pie = "Vota en los comentarios: 1 o 2"
        else:
            sig = c.get("siguiente") or "La siguiente parte, mañana"
            w = tx.ancho("▶ " + sig, f2)
            tx.dibujar(im, ((ancho - 7 - w) / 2, y), "▶ " + sig, f2, tinta)
            y += 52
            pie = f"Sigue a {marca.usuario()} para no perdértela"
        w = tx.ancho(pie, f3)
        tx.dibujar(im, ((ancho - 7 - w) / 2, y + 4), pie, f3, (96, 58, 8))
        self._cache_burbuja[clave] = im
        return im
