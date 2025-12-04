import os
import logging
from flask import Flask, request, jsonify
import requests

from roles import generate_role

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

BOT_TOKEN = os.environ.get("BOT_TOKEN")
if not BOT_TOKEN:
    raise RuntimeError("Environment variable BOT_TOKEN is required")

TELEGRAM_API_URL = f"https://api.telegram.org/bot{BOT_TOKEN}"

app = Flask(__name__)


def send_message(chat_id, text, reply_to_message_id=None):
    """Отправка сообщения пользователю через Telegram Bot API."""
    payload = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "HTML",
    }
    if reply_to_message_id:
        payload["reply_to_message_id"] = reply_to_message_id

    try:
        response = requests.post(
            f"{TELEGRAM_API_URL}/sendMessage",
            json=payload,
            timeout=10,
        )
        if not response.ok:
            logger.error(
                "Failed to send message: status=%s, body=%s",
                response.status_code,
                response.text,
            )
    except Exception as exc:
        logger.exception("Exception while sending message: %s", exc)


@app.route("/", methods=["GET"])
def index():
    """Простая health-check страница."""
    return "OK", 200


@app.route("/webhook", methods=["POST"])
def webhook():
    """Точка входа для Telegram webhook."""
    update = request.get_json(force=True, silent=True) or {}
    logger.info("Incoming update: %s", update)

    message = update.get("message") or update.get("edited_message")
    if not message:
        # Ничего обрабатывать не нужно (например, callback_query и т.п.)
        return jsonify(ok=True)

    text = (message.get("text") or "").strip()
    if not text:
        return jsonify(ok=True)

    lower_text = text.lower()
    if "роль" in lower_text:
        chat = message.get("chat", {})
        from_user = message.get("from", {})

        chat_id = chat.get("id")
        message_id = message.get("message_id")
        first_name = from_user.get("first_name") or ""
        # Можно также использовать username, если first_name отсутствует
        username = from_user.get("username") or ""
        display_name = first_name or username or "друг"

        role = generate_role(display_name)
        reply_text = f"Вот твоя настоящая роль на сегодня: {role}"

        send_message(chat_id, reply_text, reply_to_message_id=message_id)

    return jsonify(ok=True)


@app.route("/set-webhook", methods=["GET"])
def set_webhook():
    """Установка webhook в Telegram. Требует PUBLIC_URL."""
    public_url = os.environ.get("PUBLIC_URL")
    if not public_url:
        return (
            "Environment variable PUBLIC_URL is required to set webhook.",
            500,
        )

    webhook_url = public_url.rstrip("/") + "/webhook"
    logger.info("Setting webhook to: %s", webhook_url)

    try:
        response = requests.get(
            f"{TELEGRAM_API_URL}/setWebhook",
            params={"url": webhook_url},
            timeout=10,
        )
    except Exception as exc:
        logger.exception("Exception while setting webhook: %s", exc)
        return jsonify(ok=False, error=str(exc)), 500

    return jsonify(response.json())


if __name__ == "__main__":
    # Локальный запуск
    port = int(os.environ.get("PORT", 8000))
    app.run(host="0.0.0.0", port=port)
