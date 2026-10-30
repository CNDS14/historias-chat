"""Genera ilustraciones con un Space público de Hugging Face (Qwen-Image) usando el token HF_TOKEN.

python herramientas/generar_imagenes.py personajes/elenco_boleto.json
Guarda un PNG por personaje junto al JSON, en personajes/<nombre del json>/.
"""
import json, os, sys
from PIL import Image
from gradio_client import Client

ruta = sys.argv[1]
lote = json.load(open(ruta, encoding="utf-8"))
salida = os.path.splitext(ruta)[0]
os.makedirs(salida, exist_ok=True)
c = Client(lote.get("space", "mcp-tools/Qwen-Image"), token=os.environ.get("HF_TOKEN") or None, verbose=False)
fallos = 0
if lote.get("modo") == "animar":   # clip corto de video a partir de una escena (Wan 2.2 image-to-video)
    from gradio_client import handle_file
    import shutil
    items = list(lote["clips"].items())
    for i, (nombre, e) in enumerate(items):
        destino = os.path.join(salida, nombre + ".mp4")
        if os.path.exists(destino):
            print("·", nombre, "ya existe"); continue
        try:
            vid, _ = c.predict(input_image=handle_file(e["imagen"]), prompt=e["prompt"] + " " + lote.get("estilo", ""),
                               steps=e.get("pasos", 6), duration_seconds=e.get("segundos", 3.5), guidance_scale=1, guidance_scale_2=1,
                               seed=e.get("seed", 42), randomize_seed=False, api_name="/generate_video")
            vid = vid.get("video") if isinstance(vid, dict) else vid
            shutil.copy(vid, destino)
            print("✅", nombre)
        except Exception as x:
            fallos += 1
            print("❌", nombre, x)
    sys.exit(1 if fallos == len(items) else 0)
if lote.get("modo") == "editar":   # escena a partir de una referencia del personaje (FLUX.1 Kontext)
    from gradio_client import handle_file
    items = list(lote["escenas"].items())
    for i, (nombre, e) in enumerate(items):
        destino = os.path.join(salida, nombre + ".png")
        if os.path.exists(destino):
            print("·", nombre, "ya existe"); continue
        try:
            img, _ = c.predict(input_image=handle_file(e["ref"]), prompt=e["prompt"] + " " + lote.get("estilo", ""),
                               seed=e.get("seed", 700 + i * 37), randomize_seed=False, guidance_scale=e.get("guia", 2.5),
                               steps=e.get("pasos", 24), api_name="/infer")
            img = img.get("path") if isinstance(img, dict) else img
            Image.open(img).convert("RGB").save(destino, "PNG")
            print("✅", nombre)
        except Exception as x:
            fallos += 1
            print("❌", nombre, x)
    sys.exit(1 if fallos == len(items) else 0)
for i, (nombre, desc) in enumerate(lote["personajes"].items()):
    try:
        img, _ = c.predict(prompt=lote["estilo"] + " " + desc, negative_prompt=lote.get("negativo", ""),
                           seed=1400 + i * 1000, randomize_seed=False, aspect_ratio=lote.get("formato", "16:9"),
                           guidance_scale=4, num_inference_steps=lote.get("pasos", 16), api_name="/generate_image")
        Image.open(img).convert("RGB").save(os.path.join(salida, nombre + ".png"), "PNG")   # el Space entrega WebP
        print("✅", nombre)
    except Exception as e:
        fallos += 1
        print("❌", nombre, e)
sys.exit(1 if fallos == len(lote["personajes"]) else 0)
