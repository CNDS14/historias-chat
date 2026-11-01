"""Voces naturales con Chatterbox Multilingual (MIT): imita una voz de referencia humana y actúa la emoción de cada línea.

Se activa con config.json → "voces": "natural". Si el modelo no carga, el motor vuelve a Piper.
"""
import hashlib, os, re, subprocess
import numpy as np

RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
BANCO_DIR = os.path.join(RAIZ, "voces_naturales")
CACHE = os.path.join(RAIZ, "cache_voz")   # lo llena el flujo "Preparar voces"; publicar solo lo lee
SR = 44100
# voz: (archivo de referencia, ajuste de tono al final con rubberband: (pitch, tempo) o None)
BANCO = {
    "sofia": ("sofia.wav", None), "madura": ("madura.wav", None), "joven_f": ("joven_f.wav", None),
    "andres": ("andres.wav", None), "grave": ("andres.wav", (0.82, 0.96)), "joven_m": ("joven_m.wav", None),
}
# subir la versión de una voz cuando cambia su referencia o su ajuste: invalida sus líneas ya preparadas
VERSION = {"madura": "3", "joven_f": "2", "joven_m": "2", "grave": "2"}
GENERO = {"sofia": "f", "madura": "f", "joven_f": "f", "andres": "m", "grave": "m", "joven_m": "m"}
# emoción: (exaggeration, cfg_weight, temperature, tempo final)
EMOCION = {
    "normal": (0.5, 0.35, 0.8, 1.0),
    "grito": (0.9, 0.25, 0.85, 1.04),
    "miedo": (0.35, 0.5, 0.75, 0.97),
    "triste": (0.7, 0.3, 0.85, 0.95),
    "duda": (0.45, 0.45, 0.8, 0.98),
    "alegre": (0.7, 0.3, 0.85, 1.02),
}
_MODELO = None


class FaltaVoz(RuntimeError):
    """Con NOCTEXTO_VOZ_SOLO_CACHE=1 (al publicar) una línea sin preparar no se genera: el motor vuelve a Piper."""


def solo_cache():
    return os.environ.get("NOCTEXTO_VOZ_SOLO_CACHE") == "1"


def disponible():
    banco = all(os.path.exists(os.path.join(BANCO_DIR, f)) for f, _ in BANCO.values())
    if solo_cache():   # al publicar no hace falta el modelo: solo se leen las líneas ya preparadas
        return banco
    try:
        import chatterbox  # noqa: F401
        return all(os.path.exists(os.path.join(BANCO_DIR, f)) for f, _ in BANCO.values())
    except Exception:
        return False


def modelo():
    global _MODELO
    if _MODELO is None:
        import torch
        torch.set_num_threads(max(1, os.cpu_count() or 2))
        from chatterbox.mtl_tts import ChatterboxMultilingualTTS
        _MODELO = ChatterboxMultilingualTTS.from_pretrained(device="cpu")
    return _MODELO


def emocion_de(texto):
    """Emoción por el texto cuando el guion no la marca ("emocion" en el mensaje)."""
    t = texto.strip()
    tl = t.lower()
    letras = [c for c in t if c.isalpha()]
    if "!" in t or (len(letras) > 3 and sum(c.isupper() for c in letras) > 0.6 * len(letras)):
        return "grito"
    if re.search(r"\b(perd[oó]n|perd[oó]name|llor|me duele|te extra[ñn]|nunca te|por favor|lo siento|se muri[oó]|ya no est[aá])", tl):
        return "triste"
    if re.search(r"\b(no hagas ruido|despacio|despiert|silencio|esc[uú]chame|no salgas|no abras|alguien|se est[aá] moviendo|ay[uú]dame|tengo miedo)", tl):
        return "miedo"
    if re.search(r"\b(jaja|felicidades|qu[eé] bueno|gracias|te amo)", tl):
        return "alegre"
    if "?" in t or "…" in t or "..." in t:
        return "duda"
    return "normal"


def _post(a, sr, pitch=None, tempo=1.0):
    """Ajuste final de tono/tempo con rubberband (conserva la naturalidad mejor que un cambio de tono simple)."""
    filtros = []
    if pitch or tempo != 1.0:
        # ventana corta + calidad: sin la cola "de cuarto" que deja el cambio de tono
        filtros.append(f"rubberband=pitch={pitch or 1.0}:tempo={tempo}:formant=shifted:window=short:pitchq=quality:transients=crisp")
    if pitch:   # voces derivadas: se seca la cola de reverberación que queda tras bajar el tono
        filtros.append("agate=threshold=0.015:ratio=2.5:attack=5:release=60,equalizer=f=2500:t=q:w=1:g=1.5")
    filtros.append(f"aresample={SR}")
    def correr(fs):
        p = subprocess.run(["ffmpeg", "-v", "error", "-f", "f32le", "-ar", str(sr), "-ac", "1", "-i", "-",
                            "-af", ",".join(fs), "-f", "f32le", "-ac", "1", "-"], input=a.astype(np.float32).tobytes(),
                           capture_output=True, check=True)
        return np.frombuffer(p.stdout, dtype=np.float32).copy()
    try:
        return correr(filtros)
    except subprocess.CalledProcessError:   # ffmpeg sin rubberband: solo tempo, sin cambio de tono
        return correr(([f"atempo={tempo}"] if tempo != 1.0 else []) + [f"aresample={SR}"])


def sintetizar(texto, voz, emocion=None, velocidad=1.12):
    """Audio mono float32 a 44.1 kHz. voz = nombre del BANCO; emocion = clave de EMOCION o None (se deduce).
    velocidad: la misma escala que usa el motor con Piper (1.12 = ritmo normal de chat); se aplica sin cambiar el tono."""
    a = _base(texto, voz, emocion)
    ritmo = 1.22 * velocidad / 1.12
    if abs(ritmo - 1) > 0.01 and len(a) > SR * 0.3:
        a = _post(a, SR, None, ritmo)
    return a


def _base(texto, voz, emocion):
    from .voz import preparar_texto
    limpio = preparar_texto(texto)
    if not limpio:
        return np.zeros(int(SR * 0.2), dtype=np.float32)
    emo = emocion if emocion in EMOCION else emocion_de(texto)
    clave = hashlib.md5((f"{voz}|{emo}|{limpio}" + (f"|v{VERSION[voz]}" if voz in VERSION else "")).encode()).hexdigest()
    ruta = os.path.join(CACHE, clave + ".npy")
    if os.path.exists(ruta):
        os.utime(ruta)   # marca de uso: la limpieza borra solo lo que nadie ha usado en días
        return np.load(ruta).astype(np.float32) / (32767 if np.load(ruta, mmap_mode="r").dtype == np.int16 else 1)
    if solo_cache():
        raise FaltaVoz(f"sin preparar: {voz} · {emo} · {limpio[:40]}")
    ref, ajuste = BANCO[voz]
    ex, cfg, temp, tempo = EMOCION[emo]
    m = modelo()
    maximo = 1.2 + len(limpio) / 9.0          # segundos razonables para la línea; más = el modelo divagó
    # el modelo a veces truena en líneas muy cortas ("¿Qué?", "Nadie"): se reintenta con la frase ligeramente cambiada
    variantes = [limpio, limpio + ".", limpio.rstrip("?!.¿¡ ") + "...", "Mmm, " + limpio]
    w, error = None, None
    for intento in range(4):
        try:
            import torch
            torch.manual_seed(1234 + intento)
            w = m.generate(variantes[intento], language_id="es", audio_prompt_path=os.path.join(BANCO_DIR, ref),
                           exaggeration=ex, cfg_weight=cfg + 0.1 * min(intento, 2),
                           temperature=max(0.5, temp - 0.15 * min(intento, 2))).squeeze(0).numpy()
        except Exception as e:   # error interno del modelo: otra variante
            error = e
            continue
        if len(w) / m.sr <= maximo:
            break
    if w is None:
        raise RuntimeError(f"Chatterbox no pudo leer «{limpio}»: {error}")
    pitch = ajuste[0] if ajuste else None
    tempo = tempo * (ajuste[1] if ajuste else 1.0)
    a = _post(w, m.sr, pitch, tempo)
    idx = np.where(np.abs(a) > 0.01)[0]
    if len(idx):
        a = a[max(0, idx[0] - 600): idx[-1] + 2500]
    if emo == "miedo":
        a = a * 0.8
    os.makedirs(CACHE, exist_ok=True)
    np.save(ruta, (np.clip(a, -1, 1) * 32767).astype(np.int16))
    return a.astype(np.float32)
