# Smart Speaker — сервер распознавания намерений (Gemini)

Принимает текст, распознанный на телефоне (Vosk), спрашивает у Gemini, что хочет
пользователь, и возвращает структурированный ответ: либо конкретное действие
(таймер, погода, умный дом, музыка...), либо обычный разговорный ответ.

## Как это работает
`POST /process` с телом `{"text": "включи свет"}` вернёт что-то вроде:
```json
{"action": "smart_home", "params": {"device": "свет", "state": "on"}, "speech": "Включаю свет"}
```
А `{"text": "как дела?"}` вернёт:
```json
{"action": "chat", "params": {}, "speech": "Отлично, готова помогать! А у тебя как?"}
```

Список поддерживаемых `action` и что при этом делать — прямо в `SYSTEM_PROMPT` внутри
`app.py`. Чтобы добавить новую команду — допиши её там (пример действия + формат params),
модель сама начнёт её понимать, без изменений в остальном коде и без пересборки APK.

## Деплой на Render (бесплатно)

1. Залей эту папку как отдельный репозиторий на GitHub (см. команды ниже)
2. Зайди на **render.com** → зарегистрируйся (можно через GitHub)
3. **New** → **Web Service** → выбери репозиторий с этим сервером
4. Настройки:
   - **Runtime**: Python 3
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `gunicorn app:app`
   - **Instance Type**: Free
5. Во вкладке **Environment** добавь переменную:
   - Key: `GEMINI_API_KEY`
   - Value: твой ключ из Google AI Studio (тот самый `AIzaSy...`)
6. **Create Web Service** — через пару минут получишь URL вида
   `https://smart-speaker-server.onrender.com`

Важно: на бесплатном тарифе Render "усыпляет" сервер после ~15 минут без запросов,
и первый запрос после этого выполняется на 20-50 секунд дольше (сервер "просыпается").
Для голосовой колонки это заметная задержка на первый вопрос после паузы — если станет
мешать, можно settings перейти на платный тариф ($7/мес) без этой проблемы, либо
периодически "пинговать" сервер, чтобы он не засыпал.

## Как залить в свой GitHub
```bash
cd smart-speaker-server
git init
git add .
git commit -m "Gemini intent server"
git branch -M main
git remote add origin https://github.com/pitbut/smart-speaker-server.git
git push -u origin main
```

## Проверка после деплоя
Открой в браузере `https://<твой-адрес>.onrender.com/` — должно вернуть
`{"status": "ok", "model": "gemini-2.0-flash"}`.

Проверить сам эндпоинт (например, через curl или Postman):
```bash
curl -X POST https://<твой-адрес>.onrender.com/process \
  -H "Content-Type: application/json" \
  -d '{"text": "включи свет"}'
```
