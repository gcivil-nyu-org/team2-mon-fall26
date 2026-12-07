"""Nearby results from the local OpenStreetMap snapshot, without network calls."""

from math import asin, cos, degrees, pi, radians, sin

from django.db.models import Max, Q

from hotspots.sorting import EARTH_RADIUS_MILES, distance_miles

from .models import PointOfInterest

METERS_PER_MILE = 1609.344
RADII = (500, 1000, 2000, 5000, 10000)
RESULT_LIMIT = 100


def nearby_places(hotspot, category, radius_m):
    latitude, longitude = float(hotspot.latitude), float(hotspot.longitude)
    angular = radius_m / (EARTH_RADIUS_MILES * METERS_PER_MILE)
    lat_delta = degrees(angular)
    candidates = PointOfInterest.objects.filter(
        latitude__gte=max(-90, latitude - lat_delta),
        latitude__lte=min(90, latitude + lat_delta),
    )
    if abs(radians(latitude)) + angular < pi / 2:
        lng_delta = degrees(asin(sin(angular) / cos(radians(latitude))))
        lower, upper = longitude - lng_delta, longitude + lng_delta
        if lower < -180:
            candidates = candidates.filter(
                Q(longitude__gte=lower + 360) | Q(longitude__lte=upper)
            )
        elif upper > 180:
            candidates = candidates.filter(
                Q(longitude__gte=lower) | Q(longitude__lte=upper - 360)
            )
        else:
            candidates = candidates.filter(longitude__gte=lower, longitude__lte=upper)
    if category != "all":
        candidates = candidates.filter(category=category)

    matches = []
    for place in candidates.iterator():
        distance = (
            distance_miles((latitude, longitude), place.latitude, place.longitude)
            * METERS_PER_MILE
        )
        if distance <= radius_m:
            matches.append((distance, place))
    matches.sort(key=lambda item: (item[0], item[1].name.casefold(), item[1].source_id))
    acquired_at = PointOfInterest.objects.aggregate(latest=Max("source_acquired_at"))[
        "latest"
    ]
    places = [
        {
            "id": place.source_id,
            "name": place.name,
            "category": place.category,
            "category_label": place.get_category_display(),
            "latitude": place.latitude,
            "longitude": place.longitude,
            "distance_m": round(distance),
            "address": place.address,
            "website": place.website,
            "opening_hours": place.opening_hours,
            "osm_url": place.osm_url,
        }
        for distance, place in matches[:RESULT_LIMIT]
    ]
    return {
        "hotspot": {
            "id": hotspot.pk,
            "name": hotspot.display_name,
            "latitude": latitude,
            "longitude": longitude,
        },
        "radius_m": radius_m,
        "category": category,
        "count": len(places),
        "total_count": len(matches),
        "has_data": acquired_at is not None,
        "source": {
            "name": PointOfInterest.source_name,
            "url": PointOfInterest.source_url,
            "acquired_at": acquired_at.isoformat() if acquired_at else None,
        },
        "places": places,
    }
