"""Telegram (opcional): manda cada video al celular de Adrian con el texto listo para pegar en TikTok.

Secretos: TELEGRAM_TOKEN (de @BotFather) y TELEGRAM_CHAT_ID (su chat con el bot).
"""
import os
import requests


def configurado():
    return bool(os.environ.get("TELEGRAM_TOKEN") and os.environ.get("TELEGRAM_CHAT_ID"))


def enviar(mp4, texto):
    tok, chat = os.environ["TELEGRAM_TOKEN"], os.environ["TELEGRAM_CHAT_ID"]
    with open(mp4, "rb") as fh:
        r = requests.post(f"https://api.telegram.org/bot{tok}/sendVideo", timeout=300,
                          data={"chat_id": chat, "caption": texto[:1024], "supports_streaming": "true"},
                          files={"video": (os.path.basename(mp4), fh, "video/mp4")})
    if not r.ok or not r.json().get("ok"):
        raise RuntimeError(f"Telegram: {r.text[:200]}")
