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
    tok = (os.environ.get("FB_PAGE_TOKEN") or "").strip()
    if not tok:
        return out("⚪ **Facebook**: falta FB_PAGE_TOKEN")
    G = "https://graph.facebook.com/v25.0"
    me = requests.get(f"{G}/me", params={"fields": "id,name", "access_token": tok}, timeout=30).json()
    if "error" in me:
        return out(f"❌ **Facebook**: el token no sirve: {me['error'].get('message')}")
    pag = requests.get(f"{G}/me", params={"fields": "name,category", "access_token": tok}, timeout=30).json()
    if "error" in pag:
        return out(f"❌ **Facebook**: el token es de {me.get('name')} (usuario), no de la página. Usa el access_token de Noctexto en me/accounts")
    pid, n = me["id"], me.get("name")
    if (os.environ.get("FB_PAGE_ID") or "").strip() != pid:
        out("• Aviso: FB_PAGE_ID no coincide con la página del token; se ignora y se usa la del token")
    v = requests.get(f"{G}/{pid}/video_reels", params={"access_token": tok, "limit": 1}, timeout=30).json()
    lectura = "puede leer reels ✔" if "error" not in v else f"no puede leer reels ({v['error'].get('message')})"
    out(f"✅ **Facebook**: página **{n}**, token de página correcto · {lectura}")
    import csv
    reg = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "registro", "publicaciones.csv")
    filas = [r for r in csv.DictReader(open(reg, encoding="utf-8")) if r.get("video_id")] if os.path.exists(reg) else []
    for r in filas[-3:]:
        j = requests.get(f"{G}/{r['video_id']}", params={"fields": "status,permalink_url,published,length", "access_token": tok}, timeout=30).json()
        if "error" in j:
            out(f"❌ Reel {r['serie']} p{r['parte']}: {j['error'].get('message')}")
            continue
        st = j.get("status") or {}
        fases = " · ".join(f"{k}: {(v or {}).get('status')}" for k, v in st.items() if isinstance(v, dict))
        ok = st.get("video_status") == "ready" and j.get("published")
        out(f"{'✅' if ok else '⚠️'} Reel **{r['serie']}** p{r['parte']}: publicado={j.get('published')} · estado={st.get('video_status')} · {fases} · https://www.facebook.com{j.get('permalink_url', '')}")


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
