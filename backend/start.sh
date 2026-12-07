#!/usr/bin/env bash
# exit on error
set -o errexit

cd "$(dirname "$0")"

python manage.py migrate
if [ "${SEED_ON_EMPTY_DB:-False}" = "True" ]; then
  python manage.py seed_data --if-empty
fi
gunicorn --bind 0.0.0.0:${PORT:-8000} --worker-class gthread --workers ${WEB_CONCURRENCY:-2} --threads ${GUNICORN_THREADS:-4} --timeout 60 function_requirement_system.wsgi:application
