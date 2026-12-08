from decimal import Decimal

import django.core.validators
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("hotspots", "0003_geocodecache_geocoderthrottle")]

    operations = [
        migrations.AlterField(
            model_name="hotspot",
            name="latitude",
            field=models.DecimalField(
                db_index=True,
                decimal_places=12,
                max_digits=16,
                validators=[
                    django.core.validators.MinValueValidator(Decimal("-90")),
                    django.core.validators.MaxValueValidator(Decimal("90")),
                ],
            ),
        ),
        migrations.AlterField(
            model_name="hotspot",
            name="longitude",
            field=models.DecimalField(
                db_index=True,
                decimal_places=12,
                max_digits=16,
                validators=[
                    django.core.validators.MinValueValidator(Decimal("-180")),
                    django.core.validators.MaxValueValidator(Decimal("180")),
                ],
            ),
        ),
    ]
