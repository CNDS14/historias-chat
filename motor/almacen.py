"""Alojamiento temporal de videos con enlace público (Supabase Storage, proyecto "noctexto").

Buffer no acepta archivos por su API: necesita una URL pública del video. Aquí se sube cada video al bucket
público "videos" y se borran los que tienen más de N días.

Secreto: SUPABASE_SECRET_KEY (clave secreta del proyecto; solo vive en GitHub). La URL y el bucket van en config.json.
"""
import datetime as dt, json, os
import requests

RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")


def _cfg():
    return json.load(open(os.path.join(RAIZ, "config.json"), encoding="utf-8")).get("almacen", {})


def configurado():
    return bool(os.environ.get("SUPABASE_SECRET_KEY") and _cfg().get("url"))


def _headers(extra=None):
    k = os.environ["SUPABASE_SECRET_KEY"]
    h = {"apikey": k, "Authorization": f"Bearer {k}"}
    h.update(extra or {})
    return h


def subir(mp4):
    c = _cfg()
    nombre = dt.datetime.utcnow().strftime("%Y%m%d-%H%M%S-") + os.path.basename(mp4)
    with open(mp4, "rb") as fh:
        r = requests.post(f"{c['url']}/storage/v1/object/{c.get('bucket', 'videos')}/{nombre}", data=fh, timeout=300,
                          headers=_headers({"Content-Type": "video/mp4", "x-upsert": "true", "cache-control": "3600"}))
    if r.status_code not in (200, 201):
        raise RuntimeError(f"Supabase no guardó el video: HTTP {r.status_code} {r.text[:200]}")
    return f"{c['url']}/storage/v1/object/public/{c.get('bucket', 'videos')}/{nombre}"


def limpiar(avisar=print):
    """Borra los videos con más de `dias` días (Buffer ya los descargó)."""
    c = _cfg()
    bucket, dias = c.get("bucket", "videos"), int(c.get("dias", 3))
    r = requests.post(f"{c['url']}/storage/v1/object/list/{bucket}", headers=_headers({"Content-Type": "application/json"}),
                      json={"prefix": "", "limit": 1000, "sortBy": {"column": "created_at", "order": "asc"}}, timeout=60)
    if r.status_code != 200:
        avisar(f"aviso: no se pudo listar el almacén ({r.status_code})")
        return 0
    limite = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=dias)
    viejos = [o["name"] for o in r.json() if o.get("created_at") and
              dt.datetime.fromisoformat(o["created_at"].replace("Z", "+00:00")) < limite]
    if viejos:
        requests.delete(f"{c['url']}/storage/v1/object/{bucket}", headers=_headers({"Content-Type": "application/json"}),
                        json={"prefixes": viejos}, timeout=60)
    return len(viejos)
