"""Vigila los minutos de GitHub Actions del mes para que no se vuelva a agotar el cupo.

python herramientas/minutos_actions.py
Necesita GITHUB_TOKEN y GITHUB_REPOSITORY (los pone Actions). Opcional: TELEGRAM_TOKEN y TELEGRAM_CHAT_ID.

Si el repositorio es público, termina sin hacer nada: ahí GitHub no cobra minutos (desde el 14/12/2026).

Qué pasó: en noviembre de 2026 el repositorio (privado) gastó ~2,140 minutos, más que los 2,000 gratis del plan.
Del 23/11 al 30/11 GitHub dejó de arrancar los jobs ("recent account payments have failed or your spending
limit needs to be increased") y no se publicó nada hasta que el cupo se renovó el 01/12.

Este script suma lo que van gastando las corridas del mes (cada job se cobra redondeado al minuto), proyecta el
cierre de mes y, si pasa del umbral, avisa: abre un issue en el repositorio (GitHub le manda correo a Adrian)
y, si está configurado, un mensaje de Telegram. Deja una línea diaria en registro/minutos_actions.csv.
"""
import calendar, csv, datetime as dt, math, os, sys
import requests

CUPO = int(os.environ.get("CUPO_MINUTOS", "2000"))     # minutos gratis al mes en repos privados (plan Free)
AVISO = 0.80                                           # avisar si la proyección pasa del 80 % del cupo
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CSV = os.path.join(RAIZ, "registro", "minutos_actions.csv")
API = "https://api.github.com"


def gh(ruta, **kw):
    r = requests.request(kw.pop("metodo", "GET"), API + ruta, timeout=30,
                         headers={"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}",
                                  "Accept": "application/vnd.github+json"}, **kw)
    r.raise_for_status()
    return r.json() if r.text else {}


def fecha(s):
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))


def minutos_del_mes(repo, hoy):
    inicio = hoy.replace(day=1).strftime("%Y-%m-%d")
    total, por_flujo, pagina = 0, {}, 1
    while True:
        d = gh(f"/repos/{repo}/actions/runs", params={"per_page": 100, "page": pagina, "created": f">={inicio}"})
        corridas = d.get("workflow_runs", [])
        for c in corridas:
            if not c.get("run_started_at") or c.get("status") != "completed":
                continue
            seg = (fecha(c["updated_at"]) - fecha(c["run_started_at"])).total_seconds()
            if c.get("conclusion") != "success" and seg < 20:   # job que GitHub no arrancó: no se cobra
                continue
            m = max(1, math.ceil(seg / 60))
            total += m
            por_flujo[c["name"]] = por_flujo.get(c["name"], 0) + m
        if len(corridas) < 100:
            return total, por_flujo
        pagina += 1


def avisar(repo, texto, titulo):
    if os.environ.get("TELEGRAM_TOKEN") and os.environ.get("TELEGRAM_CHAT_ID"):
        try:
            requests.post(f"https://api.telegram.org/bot{os.environ['TELEGRAM_TOKEN']}/sendMessage", timeout=30,
                          data={"chat_id": os.environ["TELEGRAM_CHAT_ID"], "text": f"{titulo}\n\n{texto}"})
        except Exception as e:
            print(f"Telegram falló: {e}")
    abiertos = gh(f"/repos/{repo}/issues", params={"state": "open", "per_page": 100})
    if any(i.get("title") == titulo for i in abiertos):
        print("ya hay un issue abierto con este aviso")
        return
    gh(f"/repos/{repo}/issues", metodo="POST", json={"title": titulo, "body": texto})
    print("issue abierto")


def main():
    repo = os.environ["GITHUB_REPOSITORY"]
    hoy = dt.datetime.now(dt.timezone.utc)
    if gh(f"/repos/{repo}").get("private") is False:
        # En un repositorio público los runners estándar de GitHub no gastan minutos: no hay cupo que vigilar.
        print("Repositorio público: GitHub Actions no cobra minutos. No hay nada que vigilar.")
        return
    dias_mes = calendar.monthrange(hoy.year, hoy.month)[1]
    usados, por_flujo = minutos_del_mes(repo, hoy)
    transcurrido = max(1.0, hoy.day - 1 + hoy.hour / 24)
    proyeccion = round(usados / transcurrido * dias_mes)
    print(f"{hoy:%Y-%m-%d}: {usados} min usados, proyección {proyeccion} de {CUPO}")
    for k, v in sorted(por_flujo.items(), key=lambda x: -x[1]):
        print(f"  {k}: {v} min")
    nuevo = not os.path.exists(CSV)
    with open(CSV, "a", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        if nuevo:
            w.writerow(["fecha_utc", "minutos_usados", "proyeccion_mes", "cupo", "por_flujo"])
        w.writerow([hoy.strftime("%Y-%m-%dT%H:%M"), usados, proyeccion, CUPO,
                    " · ".join(f"{k} {v}" for k, v in sorted(por_flujo.items(), key=lambda x: -x[1]))])
    if proyeccion >= CUPO * AVISO or usados >= CUPO * 0.75:
        titulo = f"⚠️ Minutos de Actions: van {usados} de {CUPO} en {hoy:%m/%Y}"
        texto = (f"Este mes GitHub Actions lleva {usados} minutos y al ritmo actual cerraría en ~{proyeccion} "
                 f"(cupo gratis: {CUPO}). Si se agota, GitHub deja de arrancar los jobs y Noctexto deja de publicar "
                 f"hasta el día 1 (eso pasó del 23/11 al 30/11/2026).\n\nPor flujo: "
                 + ", ".join(f"{k} {v}" for k, v in sorted(por_flujo.items(), key=lambda x: -x[1]))
                 + "\n\nQué hacer: en GitHub → Settings → Billing and plans → Budgets, poner un presupuesto para "
                   "Actions de 5–10 USD (el minuto extra en Linux cuesta 0.008 USD) o revisar que la tarjeta no "
                   "haya fallado.")
        avisar(repo, texto, titulo)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:   # el aviso nunca debe tumbar las métricas
        print(f"No se pudo revisar el consumo de Actions: {e}")
        sys.exit(0)
