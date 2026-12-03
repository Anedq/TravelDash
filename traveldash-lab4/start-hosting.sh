#!/bin/sh
set -eu
cd "$(dirname "$0")"

export DJANGO_DEBUG=0
python manage.py check_db
python manage.py migrate --noinput
python manage.py seed_demo
python manage.py collectstatic --noinput
exec gunicorn travel_project.wsgi:application --bind "0.0.0.0:${PORT:-8000}" \
  --workers "${WEB_CONCURRENCY:-2}" --threads "${WEB_THREADS:-2}" --access-logfile -
