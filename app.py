import os
import json
import re
import traceback
from flask import Flask, request, jsonify
import google.generativeai as genai

app = Flask(__name__)

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY")
if GEMINI_API_KEY:
    genai.configure(api_key=GEMINI_API_KEY)

MODEL_NAME = "gemini-flash-latest"
model = genai.GenerativeModel(MODEL_NAME) if GEMINI_API_KEY else None

# ---------------------------------------------------------------------------
# The list of actions the phone app can actually execute. To add a new
# command, add it here (and implement the handler on the phone) — no need
# to touch the model prompt logic itself.
# ---------------------------------------------------------------------------
SYSTEM_PROMPT = """Ты — модуль распознавания намерений для голосовой колонки на русском языке.
Пользователь говорит фразу, ты должен понять, что он хочет, и ответить СТРОГО в формате JSON,
без markdown-разметки, без пояснений, только сам JSON объект.

Формат ответа:
{
  "action": "<одно из: get_time, get_date, get_weather, set_timer, set_alarm, smart_home, play_music, play_youtube, stop_media, chat, unknown>",
  "params": { ... },
  "speech": "<что сказать пользователю вслух>"
}

Правила по каждому action:

- get_time / get_date: params пустой {}. speech — null (клиент сам подставит точное время/дату).
- get_weather: params: {"city": "<город, если назван, иначе null>"}. speech — null (клиент сам запросит погоду).
- set_timer: params: {"seconds": <число секунд>}. speech — короткое подтверждение, например "Ставлю таймер на 5 минут".
- set_alarm: params: {"hour": <0-23>, "minute": <0-59>}. speech — подтверждение, например "Будильник на 7:30 поставлен".
- smart_home: params: {"device": "<что включить/выключить, например 'свет'>", "state": "on" или "off"}. speech — короткое подтверждение.
- play_music: params: {"query": "<что искать, например исполнитель или трек>"}. speech — короткое подтверждение, например "Включаю Queen".
- play_youtube: params: {"query": "<что искать>"}. speech — короткое подтверждение.
- stop_media: params {}. speech — короткое подтверждение, например "Останавливаю".
- chat: используется для обычного разговора, вопросов, приветствий, всего, что не является конкретной командой выше.
  params пустой {}. speech — твой полноценный ответ на русском, как в обычной беседе. Будь дружелюбным и кратким
  (1-3 предложения, это же голосовой ответ, а не текст для чтения).
- unknown: если совсем не понятно, что хочет пользователь. speech — вежливая просьба повторить.

Учитывай контекст предыдущих реплик диалога, если он передан.
Отвечай ТОЛЬКО валидным JSON, без ```json и без другого текста вокруг.
"""


def extract_json(raw_text):
    """Gemini sometimes wraps JSON in markdown fences despite instructions — strip them."""
    text = raw_text.strip()
    text = re.sub(r"^```(json)?", "", text).strip()
    text = re.sub(r"```$", "", text).strip()
    return text


@app.route("/", methods=["GET"])
def health():
    return jsonify({"status": "ok", "model": MODEL_NAME, "has_key": bool(GEMINI_API_KEY)})


@app.route("/process", methods=["POST"])
def process():
    if not model:
        return jsonify({
            "action": "chat",
            "params": {},
            "speech": "Сервер не настроен: отсутствует ключ Gemini API"
        }), 500

    data = request.get_json(silent=True) or {}
    text = (data.get("text") or "").strip()
    history = data.get("history") or []  # list of {"role": "user"/"assistant", "text": "..."}

    if not text:
        return jsonify({"action": "unknown", "params": {}, "speech": "Я не расслышала"}), 400

    conversation_context = ""
    for turn in history[-6:]:  # last few turns only, keep prompt small
        role = "Пользователь" if turn.get("role") == "user" else "Колонка"
        conversation_context += f"{role}: {turn.get('text', '')}\n"

    full_prompt = SYSTEM_PROMPT
    if conversation_context:
        full_prompt += "\nПредыдущий контекст диалога:\n" + conversation_context
    full_prompt += f"\nНовая фраза пользователя: {text}"

    raw = None
    try:
        response = model.generate_content(full_prompt)
        raw = extract_json(response.text)
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        parsed = {"action": "chat", "params": {}, "speech": raw or "Извини, не поняла"}
    except Exception as e:
        traceback.print_exc()
        return jsonify({
            "action": "chat",
            "params": {},
            "speech": f"Ошибка сервера: {type(e).__name__}: {str(e)[:200]}"
        }), 500

    # Basic shape safety
    if "action" not in parsed:
        parsed["action"] = "unknown"
    if "params" not in parsed:
        parsed["params"] = {}
    if "speech" not in parsed:
        parsed["speech"] = None

    return jsonify(parsed)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
