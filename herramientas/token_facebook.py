"""Convierte un token corto de Facebook en el token PERMANENTE de tu Página.

1. En developers.facebook.com crea una app (tipo "Empresa") y copia su ID y su clave secreta.
2. En el Explorador de la API Graph, elige esa app, pide los permisos
   pages_show_list, pages_read_engagement y pages_manage_posts, y genera un token de usuario.
3. Corre:  python herramientas/token_facebook.py APP_ID APP_SECRET TOKEN_CORTO
Te imprime el ID y el token de cada página que administras. Esos dos valores van como
secretos del repositorio: FB_PAGE_ID y FB_PAGE_TOKEN.
"""
import sys
import requests

G = "https://graph.facebook.com/v25.0"


def main(app_id, secreto, corto):
    r = requests.get(f"{G}/oauth/access_token", params={
        "grant_type": "fb_exchange_token", "client_id": app_id, "client_secret": secreto, "fb_exchange_token": corto}).json()
    if "access_token" not in r:
        sys.exit(f"No se pudo extender el token: {r}")
    largo = r["access_token"]
    paginas = requests.get(f"{G}/me/accounts", params={"access_token": largo, "fields": "id,name,access_token,tasks"}).json()
    if not paginas.get("data"):
        sys.exit(f"Tu usuario no administra páginas o faltan permisos: {paginas}")
    for p in paginas["data"]:
        info = requests.get(f"{G}/debug_token", params={"input_token": p["access_token"], "access_token": f"{app_id}|{secreto}"}).json()
        expira = info.get("data", {}).get("expires_at", "?")
        print(f"\nPágina: {p['name']}")
        print(f"  FB_PAGE_ID    = {p['id']}")
        print(f"  FB_PAGE_TOKEN = {p['access_token']}")
        print(f"  permisos: {', '.join(p.get('tasks', []))} · expira: {'nunca' if expira == 0 else expira}")


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    main(*sys.argv[1:])
