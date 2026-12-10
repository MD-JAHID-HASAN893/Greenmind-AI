#!/usr/bin/env bash
# Render build script for GreenMind AI (Django)
set -o errexit

pip install --upgrade pip
pip install -r requirements.txt

python manage.py collectstatic --no-input
python manage.py migrate --no-input

# Create the first admin account from environment variables (only if it doesn't exist yet).
if [[ -n "${DJANGO_SUPERUSER_USERNAME}" && -n "${DJANGO_SUPERUSER_PASSWORD}" ]]; then
  python manage.py createsuperuser --no-input || echo "Admin user already exists, skipping."
fi
