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
