"""Populate branch metadata for installations seeded before these fields existed."""

import json
from pathlib import Path

from django.conf import settings
from django.db import migrations, models


def backfill_branch_names(apps, schema_editor):
    places = apps.get_model("places", "PointOfInterest").objects.using(
        schema_editor.connection.alias
    )
    snapshot = Path(settings.BASE_DIR) / "data" / "places" / "nyc-pois.json"
    if not places.exists() or not snapshot.is_file():
        return
    # Use only the bundled snapshot. Never overwrite existing names, addresses
    # or coordinates, and do not create records absent from this installation.
    rows = json.loads(snapshot.read_text(encoding="utf-8"))["elements"]
    tags = {(row["type"], row["id"]): row.get("tags", {}) for row in rows}
    updates = []
    for place in places.only("osm_type", "osm_id").iterator():
        source = tags.get((place.osm_type, place.osm_id), {})
        place.operator = source.get("operator", "").strip()
        place.local_name = source.get("loc_name", "").strip()
        if place.operator or place.local_name:
            updates.append(place)
    if updates:
        places.bulk_update(updates, ["operator", "local_name"], batch_size=200)


class Migration(migrations.Migration):
    dependencies = [("places", "0001_initial")]

    operations = [
        migrations.AddField(
            model_name="pointofinterest",
            name="operator",
            field=models.CharField(blank=True, db_index=True, max_length=255),
        ),
        migrations.AddField(
            model_name="pointofinterest",
            name="local_name",
            field=models.CharField(blank=True, max_length=255),
        ),
        migrations.RunPython(backfill_branch_names, migrations.RunPython.noop),
    ]
