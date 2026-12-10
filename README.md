# 🌿 GreenMind AI (Django)

GreenMind AI is an AI-powered plant care web app built with **Python and Django**.
Take a photo of a plant to identify it, check it for diseases, get a full care report, chat with an AI plant expert, set care reminders and find plant nurseries near you.

AI features use **Google Gemini** through the official [`google-genai`](https://pypi.org/project/google-genai/) Python SDK.

## Features

| Feature | What it does |
| --- | --- |
| 📷 Plant identification | Upload a photo and get the common name, scientific name, confidence, description and care tips |
| 🩺 Disease detection | Finds visible signs of disease, pests or stress, with safe treatment and prevention advice |
| 📋 Care reports | Health score, sunlight, watering, soil, temperature, humidity, fertilizer and a care schedule. Printable / save as PDF |
| 💬 AI chatbot | Plant and gardening Q&A that remembers the conversation and replies in Bangla or English |
| ⏰ Reminders | Watering, fertilizing and treatment reminders with repeat, plus browser notifications |
| 🗺️ Nearby nurseries | Map of plant nurseries and garden centres around you (Leaflet + OpenStreetMap) |
| 🕘 History & favorites | Every identification and scan saved with a thumbnail, searchable |
| 👤 Accounts | Sign up, log in with username or email, profile, change password, delete account |
| 🛟 Support | Feedback with ratings, support tickets with admin replies, announcements |
| 🛠️ Admin panel | Django admin to manage users, plants, scans, reports, feedback, tickets and announcements |

## Tech stack

- Python 3.12+, Django 5.2 / 6.x
- Google Gemini (`google-genai`) with structured JSON output (Pydantic schemas)
- SQLite for development, PostgreSQL in production (`DATABASE_URL`)
- Gunicorn + WhiteNoise, ready for [Render](https://render.com)
- Plain HTML templates, CSS and a little JavaScript (no frontend build step)

## Project structure

```
greenmind/      Django settings and root URLs
core/           Gemini AI service, prompts, image handling, dashboard
accounts/       Sign up, login, profile
plants/         Identification, disease scans, care reports, history
chatbot/        AI chat
reminders/      Plant care reminders
nursery/        Nearby nursery map
support/        Feedback, support tickets, announcements
templates/      HTML templates
static/         CSS and JavaScript
```

## Run locally

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env             # Windows: copy .env.example .env
# open .env and paste your GEMINI_API_KEY

python manage.py migrate
python manage.py createsuperuser # admin account for /admin
python manage.py runserver
```

Open http://127.0.0.1:8000.

Get a free Gemini API key at https://aistudio.google.com/apikey.

## Run the tests

```bash
python manage.py test
```

The tests mock Gemini, so they don't need an API key.

## Deploy to Render

1. Push this repository to GitHub.
2. On Render, choose **New → Blueprint** and select the repository. Render reads `render.yaml` and creates a web service and a PostgreSQL database.
3. When asked, fill in:
   - `GEMINI_API_KEY`: your Gemini key
   - `DJANGO_SUPERUSER_USERNAME`, `DJANGO_SUPERUSER_EMAIL`, `DJANGO_SUPERUSER_PASSWORD`: your admin login
4. Wait for the deploy to finish and open the `onrender.com` link.

Notes:
- Render's free web service sleeps after 15 minutes of inactivity, so the first visit can take about a minute.
- Render's free PostgreSQL database expires after 30 days. For long-term use, upgrade it or point `DATABASE_URL` to another free Postgres provider such as Neon.

## Environment variables

| Name | Required | Description |
| --- | --- | --- |
| `SECRET_KEY` | in production | Django secret key (Render generates it) |
| `DEBUG` | no | `True` for local development only |
| `ALLOWED_HOSTS` | no | Comma-separated hosts (Render's host is added automatically) |
| `DATABASE_URL` | no | Postgres URL. SQLite is used when empty |
| `GEMINI_API_KEY` | yes, for AI | Google Gemini API key |
| `GEMINI_MODEL` | no | Gemini model name, default `gemini-flash-latest` |

Never commit your `.env` file or API keys.

## Disclaimer

AI results are based only on what is visible in a photo and may be wrong. For valuable or seriously sick plants, ask a local plant expert.
