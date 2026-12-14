from datetime import date
from decimal import Decimal

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.urls import reverse
from django.conf import settings


class Hotspot(models.Model):
    class AccessType(models.TextChoices):
        FREE = "Free", "Free"
        LIMITED_FREE = "Limited Free", "Limited Free"
        PARTNER_SITE = "Partner Site", "Partner Site"

    # NYC's stable doitt_id, rather than coordinates, identifies an official record.
    hotspot_id = models.PositiveIntegerField(primary_key=True)
    source_object_id = models.PositiveIntegerField()
    name = models.CharField(max_length=255, null=True, blank=True)
    location_description = models.CharField(max_length=512)
    latitude = models.DecimalField(
        max_digits=16,
        decimal_places=12,
        db_index=True,
        validators=[
            MinValueValidator(Decimal("-90")),
            MaxValueValidator(Decimal("90")),
        ],
    )
    longitude = models.DecimalField(
        max_digits=16,
        decimal_places=12,
        db_index=True,
        validators=[
            MinValueValidator(Decimal("-180")),
            MaxValueValidator(Decimal("180")),
        ],
    )
    borough = models.CharField(max_length=32)
    neighborhood_name = models.CharField(max_length=255, blank=True)
    neighborhood_code = models.CharField(max_length=32, blank=True)
    zip_code = models.CharField(max_length=16, blank=True)
    provider = models.CharField(max_length=150)
    access_type = models.CharField(max_length=32, choices=AccessType.choices)
    location_type = models.CharField(max_length=150, blank=True)
    ssid = models.CharField(max_length=255, blank=True)
    remarks = models.TextField(blank=True)
    source_ref = models.CharField(max_length=255, null=True, blank=True)
    activated_on = models.DateField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    source_acquired_on = models.DateField()

    source_name = "NYC Open Data"
    source_url = (
        "https://data.cityofnewyork.us/City-Government/"
        "NYC-Wi-Fi-Hotspot-Locations/yjub-udmw"
    )
    source_last_updated_on = date(2019, 9, 26)

    class Meta:
        ordering = ["borough", "name", "hotspot_id"]

    @property
    def display_name(self):
        # Keep the raw official name, but do not label a map marker only "0".
        if self.name and self.name != "0":
            return self.name
        return f"{self.provider} — {self.location_description}"

    @property
    def choice_label(self):
        name = self.display_name
        location = self.location_description
        if location and self.name == name and name.casefold() != location.casefold():
            name = f"{name} — {location}"
        return f"{name} — {self.borough}"

    @property
    def location(self):
        return self.location_description

    @property
    def neighborhood(self):
        return self.neighborhood_name

    def get_absolute_url(self):
        return reverse("hotspots:detail", kwargs={"pk": self.pk})

    def __str__(self):
        return self.display_name


class HotspotFollow(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="hotspot_follows",
    )
    hotspot = models.ForeignKey(
        Hotspot,
        on_delete=models.CASCADE,
        related_name="followers",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "hotspot"],
                name="one_follow_per_user_per_hotspot",
            )
        ]
        ordering = ["-created_at"]


class GeocodeCache(models.Model):
    """Bounded public place candidates shared by the map and Agent workers."""

    key = models.CharField(max_length=64, primary_key=True)
    query = models.CharField(max_length=100)
    candidates = models.JSONField(default=list)
    status = models.CharField(max_length=24, blank=True)
    expires_at = models.DateTimeField(db_index=True)


class GeocoderThrottle(models.Model):
    """One database lock and cooldown per configured geocoding provider."""

    provider_key = models.CharField(max_length=64, primary_key=True)
    next_request_at = models.DateTimeField(null=True)
