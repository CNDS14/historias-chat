"""Reenvía a Buffer (TikTok, Instagram, YouTube) un video que ya salió en Facebook pero que Buffer no recibió.

Lo usa el workflow "Reenviar a Buffer": baja el video del artefacto de la corrida original y llama a:
  python herramientas/reenviar_buffer.py 0054_s011-atico-p1.json salida/s011-atico-p1.mp4
No vuelve a publicar en Facebook. Anota los posts en registro/buffer.json (para que revisar_buffer.py los confirme)
y en la columna "buffer" de registro/publicaciones.csv (para que entren a las métricas).
"""
import csv, json, os, sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
import ejecutar  # noqa: E402
from motor import almacen, buffer, producir  # noqa: E402


def main(archivo, mp4, portada_ms=20000):
    ruta = os.path.join(RAIZ, "guiones", "publicados", archivo)
    g = json.load(open(ruta, encoding="utf-8"))
    filas = ejecutar.registros()
    fila = next((r for r in filas if r["archivo"] == archivo), None)
    if not fila:
        sys.exit(f"{archivo} no aparece en registro/publicaciones.csv")
    if fila.get("buffer"):
        sys.exit(f"{archivo} ya tiene posts de Buffer ({fila['buffer']}); no se reenvía")
    url_pub = almacen.subir(mp4)
    desc = producir.texto_publicacion(g)
    textos = {"tiktok": producir.texto_tiktok(g), "instagram": desc, "youtube": desc}
    titulo = producir.titulo_youtube(g)
    bf, err = buffer.publicar(url_pub, textos, titulo, avisar=ejecutar.log, portada_ms=portada_ms)
    for x in err:
        ejecutar.resumen(f"⚠️ Buffer: {x}")
    if not bf:
        sys.exit(f"Buffer no recibió {archivo}")
    ejecutar.pendiente_buffer(archivo, url_pub, textos, titulo, bf, portada_ms)
    fila["buffer"] = " ".join(f"{k}:{v}" for k, v in bf.items())
    with open(ejecutar.REG, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=ejecutar.CAMPOS)
        w.writeheader()
        w.writerows({k: r.get(k, "") for k in ejecutar.CAMPOS} for r in filas)
    ejecutar.resumen(f"✅ {archivo} reenviado a Buffer: " + ", ".join(bf))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
