from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("hotspots", "0002_hotspotfollow")]

    operations = [
        migrations.CreateModel(
            name="GeocodeCache",
            fields=[
                (
                    "key",
                    models.CharField(max_length=64, primary_key=True, serialize=False),
                ),
                ("query", models.CharField(max_length=100)),
                ("candidates", models.JSONField(default=list)),
                ("status", models.CharField(blank=True, max_length=24)),
                ("expires_at", models.DateTimeField(db_index=True)),
            ],
        ),
        migrations.CreateModel(
            name="GeocoderThrottle",
            fields=[
                (
                    "provider_key",
                    models.CharField(max_length=64, primary_key=True, serialize=False),
                ),
                ("next_request_at", models.DateTimeField(null=True)),
            ],
        ),
    ]
