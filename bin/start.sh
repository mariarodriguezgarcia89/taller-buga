#!/bin/sh
# Container entrypoint: prepare the database, then serve the app.
set -e

python manage.py migrate --noinput
# Fills an empty database; does nothing if there is data already.
python manage.py seed_demo
python manage.py ensure_demo_user

exec gunicorn config.wsgi:application \
    --bind "0.0.0.0:${PORT:-8000}" \
    --workers "${WEB_CONCURRENCY:-2}" \
    --timeout 60 \
    --access-logfile -
