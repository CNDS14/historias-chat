"""Símbolo de Noctexto: un búho que también es una burbuja de chat. Se dibuja por código (vectorial, 4x y reducido)."""
from PIL import Image, ImageDraw

NOCHE = (13, 11, 24)        # fondo
TINTA = (31, 26, 54)        # superficies
LUNA = (242, 238, 230)      # texto / cuerpo del búho
AMBAR = (255, 181, 71)      # ojos (acento de marca)
AMBAR_OSC = (232, 140, 52)
LEIDO = (123, 108, 246)     # secundario


def buho(tam=1000, cuerpo=LUNA, boca="puntos", mirada=(28, 10), parpado=0.0, fondo=None, ceja=True):
    """parpado: 0 abierto … 1 cerrado (para animar el guiño)."""
    S = 4
    W = 1000 * S
    im = Image.new("RGBA", (W, W), fondo + (255,) if fondo else (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    s = lambda *v: [x * S for x in v]
    # orejas (penachos) y cabeza-burbuja
    d.polygon(s(200, 340, 140, 95, 420, 240), fill=cuerpo)
    d.polygon(s(800, 340, 860, 95, 580, 240), fill=cuerpo)
    d.rounded_rectangle(s(140, 200, 860, 800), radius=270 * S, fill=cuerpo)
    # cola de burbuja
    d.polygon(s(230, 700, 175, 905, 430, 770), fill=cuerpo)
    # ojos
    for cx in (375, 625):
        cy, r = 485, 122
        d.ellipse(s(cx - r, cy - r, cx + r, cy + r), fill=AMBAR)
        px, py, pr = cx + mirada[0], cy + mirada[1], 58
        d.ellipse(s(px - pr, py - pr, px + pr, py + pr), fill=NOCHE)
        d.ellipse(s(px + 12, py - 34, px + 34, py - 12), fill=(255, 255, 255))
        if parpado > 0:
            d.rectangle(s(cx - r - 4, cy - r - 4, cx + r + 4, cy - r + 2 * r * parpado), fill=cuerpo)
    # ceja en V: le da cara de búho (y de quien lee algo que no debe)
    if ceja:
        tinta = NOCHE if cuerpo != NOCHE else LUNA
        d.polygon(s(232, 352, 500, 470, 768, 352, 768, 240, 232, 240), fill=cuerpo)
        d.line(s(236, 352, 500, 470, 764, 352), fill=tinta, width=26 * S, joint="curve")
    # boca: tres puntos de "escribiendo" o pico
    if boca == "puntos":
        for i, cx in enumerate((440, 500, 560)):
            d.ellipse(s(cx - 21, 655 - 21, cx + 21, 655 + 21), fill=NOCHE if cuerpo != NOCHE else LUNA)
    else:
        d.polygon(s(462, 615, 538, 615, 500, 680), fill=AMBAR_OSC)
    return im.resize((tam, tam), Image.LANCZOS)


if __name__ == "__main__":
    a = buho(500, boca="puntos", fondo=NOCHE)
    b = buho(500, boca="puntos", fondo=NOCHE, ceja=False)
    c = buho(500, cuerpo=AMBAR, boca="puntos", fondo=NOCHE)
    d = Image.new("RGB", (1500, 500))
    for i, x in enumerate((a, b, c)):
        d.paste(x, (i * 500, 0))
    d.save("/tmp/buhos.png")
