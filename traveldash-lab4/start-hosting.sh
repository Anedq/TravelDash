#!/bin/sh
set -eu
cd "$(dirname "$0")"

export DJANGO_DEBUG=0
# The application directory can be read-only on a hosting platform. Prefer the
# directory prepared in the Docker image, otherwise use a private writable one.
if [ -z "${DJANGO_STATIC_ROOT:-}" ]; then
    if [ -d "$PWD/staticfiles" ] && [ -w "$PWD/staticfiles" ]; then
        DJANGO_STATIC_ROOT="$PWD/staticfiles"
    else
        DJANGO_STATIC_ROOT="$(mktemp -d "${TMPDIR:-/tmp}/traveldash-static.XXXXXXXX")"
    fi
fi
export DJANGO_STATIC_ROOT
printf 'Static files directory: %s\n' "$DJANGO_STATIC_ROOT"
python -c "from django.db.backends.postgresql.base import Database; print('PostgreSQL driver:', Database.__name__, Database.__version__)"
python manage.py check_db
python manage.py migrate --noinput
python manage.py seed_demo
python manage.py collectstatic --noinput
exec python -m gunicorn travel_project.wsgi:application --bind "0.0.0.0:${PORT:-8000}" \
  --workers "${WEB_CONCURRENCY:-2}" --threads "${WEB_THREADS:-2}" --access-logfile -
