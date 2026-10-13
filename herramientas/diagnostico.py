"""Revisa que cada conexión funcione, sin publicar nada ni mostrar secretos.

Lo corre el flujo "Diagnóstico" en GitHub Actions. Escribe un resumen con ✅ / ❌ por destino.
"""
import os, sys, json, subprocess, tempfile
import requests

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
SECRETOS = ["FB_PAGE_ID", "FB_PAGE_TOKEN", "BUFFER_API_KEY", "SUPABASE_SECRET_KEY",
            "TIKTOK_CLIENT_KEY", "TIKTOK_CLIENT_SECRET", "TIKTOK_CLAVE", "TELEGRAM_TOKEN", "TELEGRAM_CHAT_ID"]
lineas = []


def out(t):
    print(t, flush=True)
    lineas.append(t)


def facebook():
    pid, tok = os.environ.get("FB_PAGE_ID"), os.environ.get("FB_PAGE_TOKEN")
    if not (pid and tok):
        return out("⚪ **Facebook**: faltan secretos (FB_PAGE_ID / FB_PAGE_TOKEN)")
    G = "https://graph.facebook.com/v25.0"
    def tipo(obj_id):
        # Solo las páginas tienen el campo "category"; un usuario da error.
        j = requests.get(f"{G}/{obj_id}", params={"fields": "name,category", "access_token": tok}, timeout=30).json()
        if "error" in j:
            j2 = requests.get(f"{G}/{obj_id}", params={"fields": "name", "access_token": tok}, timeout=30).json()
            if "error" in j2:
                return None, None, j2["error"].get("message")
            return j2.get("name"), "user", None
        return j.get("name"), "page", None
    me = requests.get(f"{G}/me", params={"fields": "id,name", "access_token": tok}, timeout=30).json()
    if "error" in me:
        return out(f"❌ **Facebook**: el token no sirve: {me['error'].get('message')}")
    tn, tt, _ = tipo(me["id"])
    out(f"• El token es de **{me.get('name')}** (tipo: {tt or '?'})")
    n, t, err = tipo(pid)
    out(f"• FB_PAGE_ID apunta a **{n or '?'}** (tipo: {t or err})")
    problemas = []
    if tt != "page":
        problemas.append("el token es de usuario: usa el access_token que sale junto a la página en me/accounts")
    if t != "page":
        problemas.append("FB_PAGE_ID no es la página: usa el id que sale junto a 'Noctexto' en me/accounts")
    if me.get("id") != pid and tt == "page":
        problemas.append("el token y el id son de páginas distintas")
    if problemas:
        return out("❌ **Facebook**: " + "; ".join(problemas))
    v = requests.get(f"{G}/{pid}/video_reels", params={"access_token": tok, "limit": 1}, timeout=30).json()
    lectura = "puede leer reels ✔" if "error" not in v else f"no puede leer reels ({v['error'].get('message')})"
    out(f"✅ **Facebook**: página **{n}**, token de página correcto · {lectura}")


def buffer_():
    if not os.environ.get("BUFFER_API_KEY"):
        return out("⚪ **Buffer**: falta BUFFER_API_KEY")
    from motor import buffer
    try:
        cs = buffer.canales()
    except Exception as e:
        return out(f"❌ **Buffer**: {e}")
    if not cs:
        return out("⚠️ **Buffer**: la clave funciona pero no hay canales conectados")
    quiero = buffer._cfg().get("canales", ["tiktok", "instagram", "youtube"])
    tiene = {q: [n for _, s, n in cs if q in s] for q in quiero}
    det = " · ".join(f"{q}: {', '.join(v) if v else '❌ no conectado'}" for q, v in tiene.items())
    out(f"{'✅' if all(tiene.values()) else '⚠️'} **Buffer**: {det}")


def almacen_():
    if not os.environ.get("SUPABASE_SECRET_KEY"):
        return out("⚪ **Almacén (Supabase)**: falta SUPABASE_SECRET_KEY")
    from motor import almacen
    d = tempfile.mkdtemp()
    mp4 = os.path.join(d, "diagnostico.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=black:s=320x568:d=1",
                    "-pix_fmt", "yuv420p", mp4], check=True)
    try:
        url = almacen.subir(mp4)
    except Exception as e:
        return out(f"❌ **Almacén (Supabase)**: {e}")
    code = requests.head(url, timeout=30).status_code
    c = almacen._cfg()
    requests.delete(f"{c['url']}/storage/v1/object/{c.get('bucket', 'videos')}", headers=almacen._headers({"Content-Type": "application/json"}),
                    json={"prefixes": [url.rsplit('/', 1)[1]]}, timeout=30)
    out(f"{'✅' if code == 200 else '❌'} **Almacén (Supabase)**: subida y enlace público {'funcionan' if code == 200 else f'fallaron (HTTP {code})'}")


def telegram_():
    tok = os.environ.get("TELEGRAM_TOKEN")
    if not tok:
        return out("⚪ **Telegram** (opcional): no configurado")
    r = requests.get(f"https://api.telegram.org/bot{tok}/getMe", timeout=20).json()
    out(f"{'✅' if r.get('ok') else '❌'} **Telegram**: bot @{r.get('result', {}).get('username', '?')}" + ("" if os.environ.get("TELEGRAM_CHAT_ID") else " · falta TELEGRAM_CHAT_ID"))


if __name__ == "__main__":
    out("### Secretos")
    out(" · ".join(f"{s} {'✔' if os.environ.get(s) else '—'}" for s in SECRETOS))
    out("### Conexiones")
    for f in (facebook, buffer_, almacen_, telegram_):
        try:
            f()
        except Exception as e:
            out(f"❌ {f.__name__}: {e}")
    cfg = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "config.json")))
    out(f"### Sistema\nmodo: **{cfg.get('modo')}** · activo: {cfg.get('activo')} · máx por día: {cfg.get('max_por_dia')}")
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        open(os.environ["GITHUB_STEP_SUMMARY"], "a").write("\n\n".join(lineas) + "\n")
