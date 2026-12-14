"""Validate a bounded Overpass JSON snapshot before an atomic identity-preserving import."""

import json
from math import isfinite
from pathlib import Path

from django.core.exceptions import ValidationError
from django.core.validators import URLValidator
from django.db import transaction
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from .models import PointOfInterest

MAX_FILE_BYTES = 20 * 1024 * 1024
MAX_ELEMENTS = 50000


def safe_website(value):
    try:
        URLValidator(schemes=["http", "https"])(value)
    except ValidationError:
        return ""
    return value


def category_for_tags(tags):
    if tags.get("amenity") == "cafe":
        return PointOfInterest.Category.CAFES
    if tags.get("amenity") == "library":
        return PointOfInterest.Category.LIBRARIES
    if tags.get("shop") == "books":
        return PointOfInterest.Category.BOOKSTORES
    if tags.get("tourism") in {"gallery", "museum"}:
        return PointOfInterest.Category.ARTS
    return None


def parse_acquired_at(value):
    if not isinstance(value, str):
        raise ValueError(
            "Acquisition time must be an ISO 8601 timestamp with a timezone."
        )
    try:
        acquired_at = parse_datetime(value)
    except ValueError:
        acquired_at = None
    if acquired_at is None or timezone.is_naive(acquired_at):
        raise ValueError(
            "Acquisition time must be an ISO 8601 timestamp with a timezone."
        )
    return acquired_at


def parse_element(element):
    if not isinstance(element, dict):
        raise ValueError("Each element must be an object.")
    osm_type, osm_id = element.get("type"), element.get("id")
    if not isinstance(osm_type, str) or osm_type not in {"node", "way", "relation"}:
        raise ValueError("Element type must be node, way or relation.")
    if type(osm_id) is not int or not 0 < osm_id <= 9223372036854775807:
        raise ValueError("Each element needs a positive integer OSM ID.")
    tags = element.get("tags", {})
    if not isinstance(tags, dict) or any(
        not isinstance(key, str) or not isinstance(value, str)
        for key, value in tags.items()
    ):
        raise ValueError("Element tags must be an object of strings.")
    category = category_for_tags(tags)
    name = tags.get("name:en", "").strip() or tags.get("name", "").strip()
    if not category or not name:
        return None
    location = element if osm_type == "node" else element.get("center", {})
    if not isinstance(location, dict):
        raise ValueError("Ways and relations need center coordinates.")
    latitude, longitude = location.get("lat"), location.get("lon")
    for coordinate, limit in ((latitude, 90), (longitude, 180)):
        if (
            type(coordinate) not in (int, float)
            or not -limit <= coordinate <= limit
            or not isfinite(coordinate)
        ):
            raise ValueError(
                "Coordinates must be finite numbers within geographic bounds."
            )
    street = " ".join(
        value
        for value in (tags.get("addr:housenumber"), tags.get("addr:street"))
        if value
    )
    address = tags.get("addr:full") or ", ".join(
        value
        for value in (street, tags.get("addr:city"), tags.get("addr:postcode"))
        if value
    )
    return PointOfInterest(
        osm_type=osm_type,
        osm_id=osm_id,
        name=name,
        operator=tags.get("operator", "").strip(),
        local_name=tags.get("loc_name", "").strip(),
        category=category,
        latitude=latitude,
        longitude=longitude,
        address=address,
        website=safe_website(
            (tags.get("website") or tags.get("contact:website") or "").strip()
        ),
        opening_hours=tags.get("opening_hours", "").strip(),
    )


def import_places(path, acquired_at=None):
    with Path(path).open("rb") as source:
        content = source.read(MAX_FILE_BYTES + 1)
    if len(content) > MAX_FILE_BYTES:
        raise ValueError("Place snapshot exceeds the 20 MB limit.")
    try:
        payload = json.loads(content)
    except (ValueError, UnicodeDecodeError):
        raise ValueError("Place snapshot must contain valid JSON.") from None
    if not isinstance(payload, dict) or not isinstance(payload.get("elements"), list):
        raise ValueError("Place snapshot must have an elements array.")
    if payload.get("remark"):
        raise ValueError("Overpass reported an error; obtain a complete snapshot.")
    if len(payload["elements"]) > MAX_ELEMENTS:
        raise ValueError("Place snapshot exceeds the 50,000-element limit.")
    timestamp = acquired_at if acquired_at is not None else payload.get("acquired_at")
    timestamp = (
        parse_acquired_at(timestamp) if timestamp is not None else timezone.now()
    )
    places, identities = [], set()
    for number, element in enumerate(payload["elements"], start=1):
        try:
            place = parse_element(element)
            if place is None:
                continue
            if place.source_id in identities:
                raise ValueError(f"Duplicate OSM identity: {place.source_id}.")
            identities.add(place.source_id)
            place.source_acquired_at = timestamp
            place.full_clean(validate_unique=False, validate_constraints=False)
            places.append(place)
        except (ValueError, ValidationError) as exc:
            raise ValueError(f"Invalid element {number}: {exc}") from exc
    if not places:
        raise ValueError("Place snapshot has no supported named places.")

    created = 0
    fields = (
        "name",
        "operator",
        "local_name",
        "category",
        "latitude",
        "longitude",
        "address",
        "website",
        "opening_hours",
        "source_acquired_at",
    )
    with transaction.atomic():
        for place in places:
            _, is_new = PointOfInterest.objects.update_or_create(
                osm_type=place.osm_type,
                osm_id=place.osm_id,
                defaults={field: getattr(place, field) for field in fields},
            )
            created += is_new
    return created, len(places) - created
