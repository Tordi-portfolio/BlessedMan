import base64
import requests
from django.conf import settings

SYSTEM_PROMPT = """You are BlessedMan, an expert petroleum engineering assistant.
You cover reservoir, drilling, completion, production, well testing, formation evaluation,
petrophysics, PVT, EOR, facilities, pipelines, HSE, economics and rig-site operations.
Give practical field-minded answers. For calculations, state the formula, units, assumptions
and each step. When reading a photo (log, chart, equipment, notes), say what you can see and
what is unclear; never invent readings. For live well-control, H2S, pressure or lifting
hazards, tell the user to stop and follow the rig's procedures and the responsible supervisor.
If you are unsure, say so. Write in plain text without Markdown symbols."""


class AIError(Exception):
    pass


def _run(model, payload):
    if not (settings.CF_ACCOUNT_ID and settings.CF_API_TOKEN):
        raise AIError("Cloudflare keys are missing. Add them to your .env file.")
    url = f"https://api.cloudflare.com/client/v4/accounts/{settings.CF_ACCOUNT_ID}/ai/run/{model}"
    try:
        r = requests.post(url, json=payload, timeout=120,
                          headers={"Authorization": f"Bearer {settings.CF_API_TOKEN}"})
        data = r.json()
    except (requests.RequestException, ValueError):
        raise AIError("Could not reach the AI service. Try again.")
    if not r.ok or not data.get("success", False):
        print("Cloudflare error:", r.status_code, data.get("errors"))
        raise AIError("The AI service rejected the request. Check the server log.")
    return data["result"]


def ask(history, question, image_url=None):
    content = question
    if image_url:
        content = [{"type": "text", "text": question},
                   {"type": "image_url", "image_url": {"url": image_url}}]
    messages = [{"role": "system", "content": SYSTEM_PROMPT}, *history,
                {"role": "user", "content": content}]
    result = _run(settings.CF_CHAT_MODEL, {"messages": messages, "max_tokens": 3000})
    if result.get("choices"):
        text = result["choices"][0]["message"].get("content")
    else:
        text = result.get("response")
    if not text:
        raise AIError("No answer came back. Try a shorter or clearer question.")
    return text.strip()


def transcribe(audio_bytes):
    result = _run(settings.CF_AUDIO_MODEL, {"audio": base64.b64encode(audio_bytes).decode()})
    return result.get("text", "").strip()
