# Historias de Chat · sistema automático

Produce y publica dos reels diarios de historias de chat (drama y suspenso) en una Página de Facebook,
sin intervención manual.

```
Claude (tarea semanal)  →  guiones/cola/*.json  →  GitHub Actions 2×día  →  Reel en Facebook
        ↑                                                  │
        └────────────── registro/metricas.csv ←── Actions diario (métricas)
```

## Qué hace cada parte
| Parte | Dónde corre | Qué hace |
|---|---|---|
| `biblia/reglas.md` | — | Reglas de escritura, formato del guion y políticas que no se cruzan |
| Tarea semanal de Claude | Nube de Claude | Lee métricas, escribe guiones nuevos hasta tener 16 en cola, los valida y hace commit |
| `ejecutar.py` | GitHub Actions, 13:05 y 20:05 | Toma el primer guion de la cola, produce el video y lo publica como reel |
| `motor/` | dentro de ejecutar | Voces (Piper), fondo de juego generado, celular animado, música generada, mezcla |
| `ejecutar.py --metricas` | GitHub Actions, 07:30 | Baja las métricas de cada reel a `registro/metricas.csv` |

## Controles
- **Pausar todo:** en `config.json` pon `"activo": false` y haz commit (se puede desde la web de GitHub).
- **Solo producir sin publicar:** `"modo": "producir"`. Los videos quedan como artefacto de cada corrida (14 días).
- **Ritmo:** `max_por_dia`. Para cambiar las horas edita los `cron` de `.github/workflows/publicar.yml` (están en UTC).
- **Probar a mano:** pestaña Actions → "Publicar historia" → Run workflow (marca "Solo producir" para no publicar).
- **Ver qué se publicó:** `registro/publicaciones.csv`. Lo que falló queda en `guiones/fallidos/` con su error.

## Secretos del repositorio (Settings → Secrets and variables → Actions)
- `FB_PAGE_ID`: ID numérico de la Página.
- `FB_PAGE_TOKEN`: token permanente de la Página. Se obtiene con `herramientas/token_facebook.py`.

## Correr en local
```
pip install -r requirements.txt     # y ffmpeg
python herramientas/validar.py      # revisa la cola
python ejecutar.py --prueba         # produce el siguiente video en salida/ sin publicar
```
