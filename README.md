# 🌿 GreenMind AI

🌐 **Live demo:** [greenmind-ai-56gi.onrender.com](https://greenmind-ai-56gi.onrender.com)

> Hosted on a free server, so the first visit after a while can take 30 to 50 seconds to wake up.

GreenMind AI is an AI-powered plant care web app built with **Python and Django**.
Take a photo of a plant to identify it, check it for diseases, get a full care report, chat with an AI plant expert, set care reminders and find plant nurseries near you.

AI features use **Google Gemini** through the official [`google-genai`](https://pypi.org/project/google-genai/) Python SDK.

## Features

| Feature | What it does |
| --- | --- |
| 📷 Plant identification | Take a photo with the live camera or pick one from the gallery, and get the common name, scientific name, confidence, description and care tips |
| 🩺 Disease detection | Finds visible signs of disease, pests or stress, with safe treatment and prevention advice |
| 📋 Care reports | Health score, sunlight, watering, soil, temperature, humidity, fertilizer and a care schedule. Printable / save as PDF |
| 💬 AI chatbot | Plant and gardening Q&A that remembers the conversation and replies in Bangla or English |
| ⏰ Reminders | Watering, fertilizing and treatment reminders with repeat, plus browser notifications |
| 🗺️ Nearby nurseries | Search by place name or your current location within 2, 5, 10 or 15 km. Each nursery is shown on the map with its name and distance |
| 🕘 History & favorites | Every identification and scan saved with a thumbnail, searchable |
| 👤 Accounts | Sign up, log in with username or email, profile, change password, delete account |
| 🛟 Support | Feedback with ratings, support tickets with admin replies, announcements |
| 🛠️ Admin panel | Django admin to manage users, plants, scans, reports, feedback, tickets and announcements |

## Tech stack

- Python 3.12+, Django 6.x
- Google Gemini (`google-genai`) with structured JSON output (Pydantic schemas), automatic retry and model fallback when a model is busy
- SQLite for development, PostgreSQL ([Neon](https://neon.tech)) in production via `DATABASE_URL`
- Leaflet + OpenStreetMap / Esri map tiles, Overpass and Nominatim for nursery search
- Gunicorn + WhiteNoise, deployed on [Render](https://render.com)
- Plain HTML templates, CSS and a little JavaScript (no frontend build step)

## Project structure

```
greenmind/      Django settings and root URLs
core/           Gemini AI service, prompts, image handling, dashboard
accounts/       Sign up, login, profile
plants/         Identification, disease scans, care reports, history
chatbot/        AI chat
reminders/      Plant care reminders
nursery/        Nearby nursery search and map
support/        Feedback, support tickets, announcements
templates/      HTML templates
static/         CSS and JavaScript
```

## Run locally

```bash
python -m venv venv
source venv/bin/activate         # Windows: venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env             # Windows: copy .env.example .env
# open .env and paste your GEMINI_API_KEY

python manage.py migrate
python manage.py createsuperuser # admin account for /admin
python manage.py runserver
```

Open http://127.0.0.1:8000.

Get a free Gemini API key at https://aistudio.google.com/apikey.

Check that your Gemini key works:

```bash
python manage.py check_gemini
```

## Run the tests

```bash
python manage.py test
```

The tests mock Gemini, so they don't need an API key.

## Deploy to Render

1. Push this repository to GitHub.
2. On Render, choose **New → Blueprint** and select the repository. Render reads `render.yaml` and creates the web service.
3. Fill in `GEMINI_API_KEY` with your Gemini key.
4. Create a free Postgres database on [Neon](https://neon.tech) and set its connection string as `DATABASE_URL` in the Render service's **Environment** settings.
5. Wait for the deploy to finish and open the `onrender.com` link.

Every `git push` to `main` redeploys the site automatically.

Notes:
- Render's free web service sleeps after 15 minutes of inactivity, so the first visit can take about a minute.
- Render's own free PostgreSQL expires after 30 days, which is why this project uses Neon's free Postgres instead.

## Environment variables

| Name | Required | Description |
| --- | --- | --- |
| `SECRET_KEY` | in production | Django secret key (Render generates it) |
| `DEBUG` | no | `True` for local development only |
| `ALLOWED_HOSTS` | no | Comma-separated hosts (Render's host is added automatically) |
| `DATABASE_URL` | in production | Postgres URL. SQLite is used when empty |
| `GEMINI_API_KEY` | yes, for AI | Google Gemini API key |
| `GEMINI_MODEL` | no | Preferred Gemini model, default `gemini-flash-latest` |

Never commit your `.env` file or API keys.

## Disclaimer

AI results are based only on what is visible in a photo and may be wrong. For valuable or seriously sick plants, ask a local plant expert.
