#!/bin/sh
set -e

python manage.py migrate --noinput
python manage.py collectstatic --noinput
python manage.py import_hotspots --if-empty
python manage.py import_places data/places/nyc-pois.json --if-empty

if [ "$DEMO_MODE" = "1" ]; then
  python manage.py seed_demo_reviews
fi

exec gunicorn config.wsgi:application --bind 0.0.0.0:8000 --workers 2 --access-logfile -
