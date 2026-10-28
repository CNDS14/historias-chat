"""Publicar reels en una Página de Facebook y leer sus métricas (Graph API oficial).

Necesita dos secretos: FB_PAGE_ID y FB_PAGE_TOKEN (token de Página con pages_manage_posts,
pages_read_engagement y pages_show_list). Ver herramientas/token_facebook.py.
"""
import json, os, time
import requests

VER = os.environ.get("FB_GRAPH_VERSION", "v25.0")
G = f"https://graph.facebook.com/{VER}"


class ErrorFacebook(RuntimeError):
    pass


def _ok(r):
    try:
        j = r.json()
    except Exception:
        raise ErrorFacebook(f"HTTP {r.status_code}: {r.text[:300]}")
    if r.status_code >= 400 or "error" in j:
        e = j.get("error", {})
        raise ErrorFacebook(f"{e.get('type', 'Error')} {e.get('code', r.status_code)}: {e.get('message', r.text[:300])}")
    return j


def credenciales():
    """El token de página basta: /me devuelve la propia página, así que su id se toma de ahí
    (FB_PAGE_ID queda solo de respaldo)."""
    tok = (os.environ.get("FB_PAGE_TOKEN") or "").strip()
    if not tok:
        raise ErrorFacebook("Falta FB_PAGE_TOKEN (secreto del repositorio).")
    me = requests.get(f"{G}/me", params={"fields": "id", "access_token": tok}, timeout=30).json()
    pid = me.get("id") or (os.environ.get("FB_PAGE_ID") or "").strip()
    if not pid:
        raise ErrorFacebook(f"No se pudo identificar la página: {me.get('error', {}).get('message')}")
    return pid, tok


def publicar_reel(mp4, descripcion, page_id=None, token=None, avisar=print):
    if page_id is None:
        page_id, token = credenciales()
    # 1. iniciar
    j = _ok(requests.post(f"{G}/{page_id}/video_reels", data={"upload_phase": "start", "access_token": token}, timeout=60))
    vid = j["video_id"]
    # 2. subir el archivo
    tam = os.path.getsize(mp4)
    with open(mp4, "rb") as fh:
        _ok(requests.post(f"https://rupload.facebook.com/video-upload/{VER}/{vid}",
                          headers={"Authorization": f"OAuth {token}", "offset": "0", "file_size": str(tam)},
                          data=fh, timeout=600))
    avisar(f"subido {tam / 1e6:.1f} MB · video_id {vid}")
    # 3. publicar
    _ok(requests.post(f"{G}/{page_id}/video_reels", data={
        "upload_phase": "finish", "video_id": vid, "video_state": "PUBLISHED",
        "description": descripcion, "access_token": token}, timeout=60))
    # 4. esperar el procesamiento (no bloquea si tarda: Facebook termina solo)
    estado = {}
    for _ in range(20):
        time.sleep(15)
        try:
            estado = _ok(requests.get(f"{G}/{vid}", params={"fields": "status,permalink_url", "access_token": token}, timeout=30))
        except ErrorFacebook as e:
            avisar(f"aviso al consultar estado: {e}")
            continue
        st = estado.get("status", {})
        if st.get("video_status") in ("ready", "error") or st.get("publishing_phase", {}).get("status") == "complete":
            break
    st = estado.get("status", {})
    if st.get("video_status") == "error":
        raise ErrorFacebook(f"Facebook rechazó el video: {json.dumps(st)[:400]}")
    url = estado.get("permalink_url", "")
    if url and url.startswith("/"):
        url = "https://www.facebook.com" + url
    return vid, url, st.get("video_status", "procesando")


def publicar_foto(jpg, mensaje, page_id=None, token=None):
    """Publica una foto con texto en el muro de la página (solo pages_manage_posts). Devuelve el id del post."""
    if page_id is None:
        page_id, token = credenciales()
    with open(jpg, "rb") as fh:
        j = _ok(requests.post(f"{G}/{page_id}/photos", data={"message": mensaje, "published": "true", "access_token": token},
                              files={"source": (os.path.basename(jpg), fh, "image/jpeg")}, timeout=120))
    return j.get("post_id") or j.get("id", "")


def comentarios(objeto_id, token=None):
    """Comentarios de un reel o post, con cuántas respuestas tiene cada uno (pages_read_engagement)."""
    if token is None:
        _, token = credenciales()
    j = _ok(requests.get(f"{G}/{objeto_id}/comments", params={
        "fields": "id,from,message,created_time,comment_count,permalink_url", "filter": "toplevel",
        "order": "reverse_chronological", "limit": 50, "access_token": token}, timeout=30))
    return j.get("data", [])


def metricas(video_id, token=None):
    if token is None:
        _, token = credenciales()
    out = {}
    try:
        j = _ok(requests.get(f"{G}/{video_id}/video_insights", params={"access_token": token}, timeout=30))
        for m in j.get("data", []):
            v = (m.get("values") or [{}])[0].get("value")
            if isinstance(v, dict):
                for k, x in v.items():
                    out[f"{m['name']}.{k}"] = x
            else:
                out[m["name"]] = v
    except ErrorFacebook as e:
        out["error"] = str(e)[:200]
    return out
