from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class PointOfInterest(models.Model):
    class Category(models.TextChoices):
        CAFES = "cafes", "Cafes"
        LIBRARIES = "libraries", "Libraries"
        BOOKSTORES = "bookstores", "Bookstores"
        ARTS = "arts", "Galleries & museums"

    osm_type = models.CharField(
        max_length=8,
        choices=[("node", "Node"), ("way", "Way"), ("relation", "Relation")],
    )
    osm_id = models.PositiveBigIntegerField(validators=[MinValueValidator(1)])
    name = models.CharField(max_length=255)
    operator = models.CharField(max_length=255, blank=True, db_index=True)
    local_name = models.CharField(max_length=255, blank=True)
    category = models.CharField(max_length=16, choices=Category.choices)
    latitude = models.FloatField(
        validators=[MinValueValidator(-90), MaxValueValidator(90)], db_index=True
    )
    longitude = models.FloatField(
        validators=[MinValueValidator(-180), MaxValueValidator(180)], db_index=True
    )
    address = models.CharField(max_length=512, blank=True)
    website = models.URLField(max_length=2048, blank=True)
    opening_hours = models.CharField(max_length=1024, blank=True)
    source_acquired_at = models.DateTimeField()

    source_name = "OpenStreetMap"
    source_url = "https://www.openstreetmap.org/copyright"

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["osm_type", "osm_id"], name="unique_osm_place"
            )
        ]

    @property
    def source_id(self):
        return f"{self.osm_type}/{self.osm_id}"

    @property
    def osm_url(self):
        return f"https://www.openstreetmap.org/{self.source_id}"

    def __str__(self):
        return self.name
