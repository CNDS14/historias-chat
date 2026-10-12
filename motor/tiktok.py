"""TikTok: sube cada video a los borradores (bandeja) de la cuenta, listo para publicar con un toque.

Usa la Content Posting API en modo "upload" (scope video.upload). La publicación directa exige una auditoría
de TikTok; con borradores Adrian revisa, agrega un sonido en tendencia si quiere y publica.

Secretos: TIKTOK_CLIENT_KEY, TIKTOK_CLIENT_SECRET y TIKTOK_CLAVE (clave con la que se cifra el token).
El refresh token vive cifrado en registro/tiktok.token porque TikTok puede cambiarlo en cada uso.
"""
import os, time
import requests

API = "https://open.tiktokapis.com/v2"
RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
TOKEN_FILE = os.path.join(RAIZ, "registro", "tiktok.token")
SCOPES = "user.info.basic,video.upload"


class ErrorTikTok(RuntimeError):
    pass


def configurado():
    return all(os.environ.get(k) for k in ("TIKTOK_CLIENT_KEY", "TIKTOK_CLIENT_SECRET", "TIKTOK_CLAVE")) \
        and os.path.exists(TOKEN_FILE)


def _fernet():
    from cryptography.fernet import Fernet
    return Fernet(os.environ["TIKTOK_CLAVE"].encode())


def guardar_refresh(token):
    os.makedirs(os.path.dirname(TOKEN_FILE), exist_ok=True)
    open(TOKEN_FILE, "wb").write(_fernet().encrypt(token.encode()))


def _leer_refresh():
    return _fernet().decrypt(open(TOKEN_FILE, "rb").read()).decode()


def _token(datos):
    r = requests.post(f"{API}/oauth/token/", data={
        "client_key": os.environ["TIKTOK_CLIENT_KEY"], "client_secret": os.environ["TIKTOK_CLIENT_SECRET"], **datos},
        headers={"Content-Type": "application/x-www-form-urlencoded"}, timeout=30)
    j = r.json()
    if "access_token" not in j:
        raise ErrorTikTok(f"TikTok no entregó token: {j.get('error_description') or j}")
    if j.get("refresh_token"):
        guardar_refresh(j["refresh_token"])       # puede cambiar: siempre se guarda el último
    return j


def url_autorizacion(redirect_uri, state="noctexto"):
    from urllib.parse import urlencode
    return "https://www.tiktok.com/v2/auth/authorize/?" + urlencode({
        "client_key": os.environ["TIKTOK_CLIENT_KEY"], "scope": SCOPES, "response_type": "code",
        "redirect_uri": redirect_uri, "state": state})


def canjear_codigo(codigo, redirect_uri):
    from urllib.parse import unquote
    j = _token({"code": unquote(codigo.strip()), "grant_type": "authorization_code", "redirect_uri": redirect_uri})
    return j.get("open_id"), j.get("scope")


def subir_borrador(mp4, avisar=print):
    """Sube el video a la bandeja de TikTok. Devuelve publish_id."""
    acceso = _token({"grant_type": "refresh_token", "refresh_token": _leer_refresh()})["access_token"]
    tam = os.path.getsize(mp4)
    r = requests.post(f"{API}/post/publish/inbox/video/init/",
                      headers={"Authorization": f"Bearer {acceso}", "Content-Type": "application/json; charset=UTF-8"},
                      json={"source_info": {"source": "FILE_UPLOAD", "video_size": tam, "chunk_size": tam, "total_chunk_count": 1}},
                      timeout=60).json()
    if r.get("error", {}).get("code") != "ok":
        raise ErrorTikTok(f"{r.get('error', {}).get('code')}: {r.get('error', {}).get('message')}")
    pid, url = r["data"]["publish_id"], r["data"]["upload_url"]
    with open(mp4, "rb") as fh:
        up = requests.put(url, data=fh, timeout=600, headers={
            "Content-Type": "video/mp4", "Content-Length": str(tam), "Content-Range": f"bytes 0-{tam - 1}/{tam}"})
    if up.status_code not in (200, 201):
        raise ErrorTikTok(f"La subida falló: HTTP {up.status_code} {up.text[:200]}")
    # estado (opcional): confirma que llegó a la bandeja
    for _ in range(6):
        time.sleep(10)
        st = requests.post(f"{API}/post/publish/status/fetch/", json={"publish_id": pid},
                           headers={"Authorization": f"Bearer {acceso}", "Content-Type": "application/json; charset=UTF-8"},
                           timeout=30).json()
        estado = st.get("data", {}).get("status", "")
        if estado in ("SEND_TO_USER_INBOX", "PUBLISH_COMPLETE", "FAILED"):
            if estado == "FAILED":
                raise ErrorTikTok(f"TikTok rechazó el video: {st.get('data', {}).get('fail_reason')}")
            break
    avisar(f"TikTok: video en borradores ({pid})")
    return pid
