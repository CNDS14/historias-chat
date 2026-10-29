"""Mezcla: voces, sonidos de mensaje y una base musical generada (sin derechos de terceros)."""
import wave
import numpy as np

SR = 44100


def _env(n, ataque=0.005, caida=0.12):
    t = np.arange(n) / SR
    return np.minimum(1, t / ataque) * np.exp(-t / caida)


def sfx_recibir():
    n = int(SR * 0.32)
    t = np.arange(n) / SR
    a = np.sin(2 * np.pi * 1046 * t) * _env(n, 0.003, 0.07)
    b = np.sin(2 * np.pi * 1568 * (t - 0.08)) * _env(n, 0.003, 0.09) * (t > 0.08)
    return (0.33 * a + 0.30 * b).astype(np.float32)


def sfx_enviar():
    n = int(SR * 0.22)
    t = np.arange(n) / SR
    f = 500 + 1600 * (t / t[-1])
    fase = 2 * np.pi * np.cumsum(f) / SR
    ruido = np.random.default_rng(1).normal(0, 1, n) * 0.25
    return ((np.sin(fase) * 0.5 + ruido * 0.3) * _env(n, 0.01, 0.05) * 0.5).astype(np.float32)


def sfx_teclas(dur, seed=0):
    n = int(SR * dur)
    out = np.zeros(n, dtype=np.float32)
    r = np.random.default_rng(seed)
    t = 0.0
    while t < dur - 0.05:
        i = int(t * SR)
        m = int(SR * 0.025)
        clic = r.normal(0, 1, m) * np.exp(-np.arange(m) / (SR * 0.004))
        out[i:i + m] += (clic * 0.12)[: n - i]
        t += r.uniform(0.07, 0.14)
    return out


ACORDES = {
    # notas en Hz por acorde; progresiones distintas por ambiente
    "suspenso": [[110.0, 130.81, 164.81], [103.83, 123.47, 155.56], [98.0, 116.54, 146.83], [103.83, 130.81, 155.56]],
    "drama":    [[110.0, 164.81, 261.63], [87.31, 174.61, 220.0], [130.81, 196.0, 261.63], [98.0, 146.83, 246.94]],
}


def sfx_rebobinar(dur=0.45, seed=5):
    """Barrido de cinta hacia atrás para el corte del avance."""
    n = int(SR * dur)
    t = np.arange(n) / SR
    r = np.random.default_rng(seed)
    f = 1800 * (1 - t / dur) ** 2 + 200
    tono = np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.6
    ruido = np.convolve(r.normal(0, 1, n), np.ones(12) / 12, "same") * 0.5
    env = np.sin(np.pi * t / dur) ** 1.5
    out = (tono + ruido) * env
    return (out / max(1e-6, np.abs(out).max()) * 0.8).astype(np.float32)


def base_musical(dur, ambiente="drama", seed=0):
    n = int(SR * dur)
    t = np.arange(n) / SR
    out = np.zeros(n, dtype=np.float32)
    prog = ACORDES.get(ambiente, ACORDES["drama"])
    largo = 4.0 if ambiente == "drama" else 6.0
    r = np.random.default_rng(seed)
    desplaz = r.integers(0, len(prog))
    for k in range(int(dur / largo) + 1):
        a, b = int(k * largo * SR), min(n, int((k + 1) * largo * SR + SR * 1.5))
        if a >= n:
            break
        tt = t[a:b] - k * largo
        env = np.minimum(1, tt / 1.2) * np.minimum(1, np.maximum(0, (largo + 1.5 - tt) / 1.5))
        for f in prog[(k + desplaz) % len(prog)]:
            for arm, amp in ((1, 1.0), (2, 0.35), (3, 0.12)):
                out[a:b] += (np.sin(2 * np.pi * f * arm * tt + r.uniform(0, 6)) * amp * env).astype(np.float32)
    lfo = 0.85 + 0.15 * np.sin(2 * np.pi * 0.17 * t)
    out *= lfo
    if ambiente == "suspenso":  # pulso grave tipo latido
        for k in np.arange(0.5, dur, 1.6):
            i = int(k * SR)
            m = min(n - i, int(SR * 0.3))
            tt = np.arange(m) / SR
            out[i:i + m] += np.sin(2 * np.pi * 55 * tt) * np.exp(-tt / 0.08) * 2.5
    out /= max(1e-6, np.abs(out).max())
    fade = np.minimum(1, np.minimum(t / 1.0, (dur - t) / 1.5))
    return (out * fade).astype(np.float32)


class Mezcla:
    def __init__(self, dur):
        self.buf = np.zeros(int(SR * (dur + 1)), dtype=np.float32)

    def poner(self, señal, t, vol=1.0):
        i = int(t * SR)
        if i >= len(self.buf):
            return
        s = señal[: len(self.buf) - i]
        self.buf[i:i + len(s)] += s * vol

    def guardar(self, ruta, dur):
        a = self.buf[: int(SR * dur)]
        pico = np.abs(a).max()
        if pico > 0.95:
            a = a * (0.95 / pico)
        with wave.open(ruta, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(SR)
            w.writeframes((a * 32767).astype(np.int16).tobytes())
