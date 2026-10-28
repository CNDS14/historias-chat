# Noctexto · sistema automático

**Noctexto** (@noctexto): historias de chat de drama y suspenso para todo el mundo hispano.
Produce dos videos diarios y los publica en Facebook (API de Meta) y en TikTok, Instagram y YouTube (vía Buffer); opcionalmente te los manda por Telegram.
La identidad de marca vive en `marca/` (`python marca/piezas.py` regenera avatar, portada, logotipo y sonido).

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
| `ejecutar.py` | Reloj de Supabase (pg_cron) 19:05 y 02:05 UTC; GitHub Actions de respaldo | Toma el primer guion de la cola, produce el video y lo publica como reel |
| `motor/` | dentro de ejecutar | Voces (Piper), fondo de juego generado, celular animado, música generada, mezcla |
| `ejecutar.py --metricas` | GitHub Actions, 07:30 | Baja las métricas de cada reel a `registro/metricas.csv` |
| Foto en el muro | dentro de ejecutar | Después de cada reel publica la portada como foto con el enlace al reel (`facebook_foto: false` en config.json la apaga) |
| Comentarios | dentro de `--metricas` | `registro/comentarios_facebook.csv`: comentarios de Facebook y cuáles no tienen respuesta |

## Controles
- **Pausar todo:** en `config.json` pon `"activo": false` y haz commit (se puede desde la web de GitHub).
- **Solo producir sin publicar:** `"modo": "producir"`. Los videos quedan como artefacto de cada corrida (14 días).
- **Ritmo:** `max_por_dia`. Para cambiar las horas edita los `cron` de `.github/workflows/publicar.yml` (están en UTC).
- **Probar a mano:** pestaña Actions → "Publicar historia" → Run workflow (marca "Solo producir" para no publicar).
- **Ver qué se publicó:** `registro/publicaciones.csv`. Lo que falló queda en `guiones/fallidos/` con su error.

## Secretos del repositorio (Settings → Secrets and variables → Actions)
Cada destino se activa solo cuando tiene sus secretos.
- Facebook: `FB_PAGE_ID` y `FB_PAGE_TOKEN` (token permanente de la Página; ver `herramientas/token_facebook.py`).
- Buffer (TikTok, Instagram Reels y YouTube Shorts publicados directo): `BUFFER_API_KEY` y `SUPABASE_SECRET_KEY`
  (el video se aloja 3 días en el proyecto de Supabase "noctexto", bucket público `videos`, para que Buffer lo descargue).
- TikTok por borradores (alternativa si no usas Buffer): `TIKTOK_CLIENT_KEY`, `TIKTOK_CLIENT_SECRET`, `TIKTOK_CLAVE`; luego el flujo **Conectar TikTok**.
- Telegram (opcional): `TELEGRAM_TOKEN` y `TELEGRAM_CHAT_ID`.

## Correr en local
```
pip install -r requirements.txt     # y ffmpeg
python herramientas/validar.py      # revisa la cola
python ejecutar.py --prueba         # produce el siguiente video en salida/ sin publicar
```
