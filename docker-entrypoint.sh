#!/bin/sh
set -e

if [ "${AGENT_ENABLED:-0}" = "1" ] && [ -z "${AGENT_SERVICE_TOKEN:-}" ]; then
  echo "AGENT_SERVICE_TOKEN is required when AGENT_ENABLED=1." >&2
  exit 1
fi

python manage.py migrate --noinput
python manage.py collectstatic --noinput
python manage.py import_hotspots --if-empty
python manage.py import_places data/places/nyc-pois.json --if-empty

if [ "$DEMO_MODE" = "1" ]; then
  python manage.py seed_demo_reviews
fi

if [ "${AGENT_ENABLED:-0}" = "1" ]; then
  # The deployed image serves both processes; Node is reachable only on loopback.
  export AGENT_SERVICE_URL=http://127.0.0.1:8090
  export DJANGO_API_URL=http://127.0.0.1:8000
  export DJANGO_API_HOST=localhost
  exec node /app/agent-service/src/supervisor.js
fi

exec gunicorn config.wsgi:application --bind 0.0.0.0:8000 --workers 2 --access-logfile -
