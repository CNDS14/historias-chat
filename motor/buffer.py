"""Buffer: publica cada video en TikTok, Instagram Reels y YouTube Shorts (API GraphQL de Buffer).

Buffer ya tiene la auditoría de TikTok, así que publica directo sin pasar por borradores.
Secreto: BUFFER_API_KEY (publish.buffer.com/settings/api). Los canales se descubren solos; en config.json
"buffer.canales" dice cuáles usar (por servicio: tiktok, instagram, youtube).
"""
import json, os
import requests

API = "https://api.buffer.com"
RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")


def _cfg():
    return json.load(open(os.path.join(RAIZ, "config.json"), encoding="utf-8")).get("buffer", {})


def configurado():
    return bool(os.environ.get("BUFFER_API_KEY"))


def _gql(query):
    r = requests.post(API, json={"query": query}, timeout=60,
                      headers={"Authorization": f"Bearer {os.environ['BUFFER_API_KEY']}", "Content-Type": "application/json"})
    try:
        j = r.json()
    except Exception:
        raise RuntimeError(f"Buffer HTTP {r.status_code}: {r.text[:200]}")
    if j.get("errors"):
        raise RuntimeError("Buffer: " + "; ".join(e.get("message", "") for e in j["errors"])[:300])
    return j["data"]


def canales():
    """[(id, servicio, nombre)] de los canales activos en todas las organizaciones de la cuenta."""
    orgs = _gql("query { account { organizations { id name } } }")["account"]["organizations"]
    out = []
    for o in orgs:
        q = 'query { channels(input: {organizationId: %s}) { id name displayName service isQueuePaused } }' % json.dumps(o["id"])
        for c in _gql(q)["channels"]:
            out.append((c["id"], (c.get("service") or "").lower(), c.get("displayName") or c.get("name")))
    return out


def _metadata(servicio, titulo):
    if "tiktok" in servicio:
        return "{ tiktok: { isAiGenerated: true } }"
    if "instagram" in servicio:
        return "{ instagram: { type: reel, shouldShareToFeed: true, isAiGenerated: true } }"
    if "youtube" in servicio:
        return ("{ youtube: { title: %s, categoryId: \"24\", privacy: public, madeForKids: false, "
                "notifySubscribers: true, isAiGenerated: true } }" % json.dumps(titulo[:100], ensure_ascii=False))
    return None


def publicar(url_video, textos, titulo, avisar=print, solo=None, portada_ms=1500):
    """textos: {servicio: texto}. Devuelve ({servicio: post_id}, [errores]). solo: lista de servicios a usar."""
    quiero = [s.lower() for s in (solo or _cfg().get("canales", ["tiktok", "instagram", "youtube"]))]
    hechos, errores = {}, []
    for cid, servicio, nombre in canales():
        clave = next((q for q in quiero if q in servicio), None)
        if not clave:
            continue
        meta = _metadata(servicio, titulo)
        texto = textos.get(clave) or textos.get("general", "")
        m = """mutation { createPost(input: {
              text: %s, channelId: %s, schedulingType: automatic, mode: shareNow, needsApproval: false,
              assets: [{ video: { url: %s, metadata: { thumbnailOffset: %d } } }]%s
            }) { ... on PostActionSuccess { post { id } } ... on MutationError { message } } }""" % (
            json.dumps(texto, ensure_ascii=False), json.dumps(cid), json.dumps(url_video), int(portada_ms),
            (", metadata: " + meta) if meta else "")
        try:
            res = _gql(m)["createPost"]
            if res.get("post"):
                hechos[clave] = res["post"]["id"]
                avisar(f"Buffer → {nombre} ({servicio}): {res['post']['id']}")
            else:
                errores.append(f"{nombre}: {res.get('message')}")
        except Exception as e:
            errores.append(f"{nombre}: {e}")
    if errores:
        avisar("Buffer con errores: " + " | ".join(errores))
    return hechos, errores


def estado(post_id):
    """(status, mensaje_de_error) de un post de Buffer. status en minúsculas: sent, error, sending, scheduled…"""
    q = 'query { post(input: {id: %s}) { id status sentAt externalLink error { message } } }' % json.dumps(post_id)
    p = _gql(q)["post"]
    return (p.get("status") or "").lower(), (p.get("error") or {}).get("message"), p.get("externalLink")


def esquema(tipo):
    """Campos o valores de un tipo del esquema (para depurar si cambia la API)."""
    q = '{ __type(name: %s) { kind enumValues { name } inputFields { name type { name kind ofType { name } } } } }' % json.dumps(tipo)
    return _gql(q)["__type"]


def _campos(tipo, prof=0):
    """Arma la selección GraphQL de un tipo por introspección (escalares y objetos hasta 2 niveles)."""
    q = '{ __type(name: %s) { kind fields { name type { kind name ofType { kind name ofType { kind name } } } } possibleTypes { name } } }' % json.dumps(tipo)
    t = _gql(q)["__type"]
    if t.get("possibleTypes"):
        return "{ __typename " + " ".join(f"... on {p['name']} {_campos(p['name'], prof + 1)}" for p in t["possibleTypes"]) + " }"
    sel = []
    for f in t.get("fields") or []:
        ty = f["type"]
        while ty.get("ofType"):
            ty = ty["ofType"]
        if ty["kind"] in ("SCALAR", "ENUM"):
            sel.append(f["name"])
        elif ty["kind"] in ("OBJECT", "UNION", "INTERFACE") and prof < 2:
            sel.append(f["name"] + " " + _campos(ty["name"], prof + 1))
    return "{ " + " ".join(sel) + " }"


_SEL_METRICAS = None


def metricas(post_id):
    """{nombre: valor} de las métricas que Buffer tiene del post (vistas, likes, comentarios…)."""
    global _SEL_METRICAS
    if _SEL_METRICAS is None:
        t = _gql('{ __type(name: "Post") { fields { name type { kind name ofType { kind name ofType { kind name ofType { kind name } } } } } } }')["__type"]
        f = next(x for x in t["fields"] if x["name"] == "metrics")["type"]
        while f.get("ofType"):
            f = f["ofType"]
        _SEL_METRICAS = _campos(f["name"])
        print("selección de métricas de Buffer:", _SEL_METRICAS)
    p = _gql('query { post(input: {id: %s}) { status metricsUpdatedAt externalLink metrics %s } }' % (json.dumps(post_id), _SEL_METRICAS))["post"]
    out = {"_actualizado": p.get("metricsUpdatedAt"), "_link": p.get("externalLink")}
    m = p.get("metrics")
    for item in (m if isinstance(m, list) else [m] if m else []):
        if isinstance(item, dict):
            nombre = item.get("type") or item.get("name") or item.get("key")
            valor = item.get("value") if "value" in item else item.get("count")
            if nombre is not None:
                out[str(nombre).lower()] = valor
            else:
                for k, v in item.items():
                    if not isinstance(v, (dict, list)) and k != "__typename":
                        out[k] = v
    return out
