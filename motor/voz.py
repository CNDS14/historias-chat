"""Voces offline con Piper (gratis, sin límite). Descarga los modelos la primera vez."""
import io, os, re, urllib.request, wave
from functools import lru_cache
import numpy as np

DIR = os.environ.get("VOCES_DIR", os.path.join(os.path.dirname(__file__), "..", "voces"))
HF = "https://huggingface.co/rhasspy/piper-voices/resolve/main/es"
RUTAS = {
    "es_MX-claude-high": "es_MX/claude/high",
    "es_MX-ald-medium": "es_MX/ald/medium",
    "es_AR-daniela-high": "es_AR/daniela/high",
    "es_ES-sharvard-medium": "es_ES/sharvard/medium",
    "es_ES-davefx-medium": "es_ES/davefx/medium",
}
SR = 44100


def _descargar(nombre):
    os.makedirs(DIR, exist_ok=True)
    for ext in (".onnx", ".onnx.json"):
        dst = os.path.join(DIR, nombre + ext)
        if not os.path.exists(dst) or os.path.getsize(dst) == 0:
            url = f"{HF}/{RUTAS[nombre]}/{nombre}{ext}"
            urllib.request.urlretrieve(url, dst + ".part")
            os.replace(dst + ".part", dst)
    return os.path.join(DIR, nombre + ".onnx")


@lru_cache(maxsize=None)
def _cargar(nombre):
    from piper import PiperVoice
    return PiperVoice.load(_descargar(nombre))


def preparar_texto(t):
    """Ajustes para que la voz lea natural: sin emojis, risas y abreviaturas de chat."""
    from .texto import sin_emojis
    t = sin_emojis(t)
    reemplazos = {
        r"\bq\b": "que", r"\bxq\b": "por qué", r"\bpq\b": "por qué", r"\btmb\b": "también", r"\bntp\b": "no te preocupes",
        r"\bk\b": "que", r"\bxfa\b": "por favor", r"\bok\b": "okey", r"\bjaja(ja)*\b": "jajaja", r"\bxd\b": "",
    }
    for a, b in reemplazos.items():
        t = re.sub(a, b, t, flags=re.I)
    t = re.sub(r"\.{2,}|…", ", ", t)
    # palabras en MAYÚSCULAS (gritos): en minúsculas para que la voz no las deletree
    t = re.sub(r"\b[A-ZÁÉÍÓÚÑ]{2,}\b", lambda m: m.group(0).lower(), t)
    t = re.sub(r"([!?¡¿])\1+", r"\1", t)
    return t.strip(" ,") or ""


def sintetizar(texto, voz, velocidad=1.0, emocion=None):
    """Devuelve audio mono float32 a 44.1 kHz. voz = 'modelo' o 'modelo:hablante'."""
    if voz.startswith("nat:"):   # voz natural (Chatterbox) con emoción
        from . import voz_natural
        return voz_natural.sintetizar(texto, voz[4:], emocion, velocidad)
    texto = preparar_texto(texto)
    if not texto:
        return np.zeros(int(SR * 0.2), dtype=np.float32)
    from piper import SynthesisConfig
    nombre, _, hab = voz.partition(":")
    v = _cargar(nombre)
    cfg = SynthesisConfig(speaker_id=int(hab) if hab else None, length_scale=1.0 / velocidad)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        v.synthesize_wav(texto, w, syn_config=cfg)
    buf.seek(0)
    with wave.open(buf, "rb") as w:
        sr = w.getframerate()
        a = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768
    if sr != SR:
        x = np.linspace(0, len(a) - 1, int(len(a) * SR / sr))
        a = np.interp(x, np.arange(len(a)), a).astype(np.float32)
    # recortar silencios de los extremos
    umbral = 0.01
    idx = np.where(np.abs(a) > umbral)[0]
    if len(idx):
        a = a[max(0, idx[0] - 600): idx[-1] + 2500]
    return a


def nivelar(a, rms_obj=0.085):
    """Iguala el volumen entre voces y mensajes (Daniela y Claude no salen al mismo nivel)."""
    rms = float(np.sqrt(np.mean(a ** 2))) if len(a) else 0
    if rms < 1e-4:
        return a
    a = a * (rms_obj / rms)
    pico = float(np.abs(a).max())
    return a * (0.95 / pico) if pico > 0.95 else a
