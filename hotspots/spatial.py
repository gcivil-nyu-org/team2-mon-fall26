"""Shared exact-radius hotspot search; coordinates are never inferred from text."""

from math import asin, cos, degrees, pi, radians, sin

from django.db.models import Q

from .sorting import EARTH_RADIUS_MILES, distance_miles, sort_hotspots

METERS_PER_MILE = 1609.344
RADII = (500, 1000, 2000, 5000, 10000)
ADAPTIVE_RADII = (500, 1000, 2000, 5000)
TARGET_RESULTS = 5


def bounding_box(queryset, origin, radius_m):
    """Reduce rows before measuring distance, including poles and the date line."""
    latitude, longitude = origin
    angular = radius_m / (EARTH_RADIUS_MILES * METERS_PER_MILE)
    latitude_delta = degrees(angular)
    queryset = queryset.filter(
        latitude__gte=max(-90, latitude - latitude_delta),
        latitude__lte=min(90, latitude + latitude_delta),
    )
    if abs(radians(latitude)) + angular < pi / 2:
        longitude_delta = degrees(asin(sin(angular) / cos(radians(latitude))))
        lower, upper = longitude - longitude_delta, longitude + longitude_delta
        if lower < -180:
            queryset = queryset.filter(
                Q(longitude__gte=lower + 360) | Q(longitude__lte=upper)
            )
        elif upper > 180:
            queryset = queryset.filter(
                Q(longitude__gte=lower) | Q(longitude__lte=upper - 360)
            )
        else:
            queryset = queryset.filter(longitude__gte=lower, longitude__lte=upper)
    return queryset


def nearby_hotspots(queryset, origin, radius_m=None, sort=None):
    """Return real filtered matches at one explicit or adaptively selected radius.

    Callers pass an already filtered queryset, excluding the place-name query.
    The largest bounding box is queried once and every candidate is measured once.
    An explicit radius is a hard boundary, even when no records match.
    """
    if radius_m is not None and (type(radius_m) is not int or radius_m not in RADII):
        raise ValueError("Choose a supported radius.")
    latitude, longitude = origin
    if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
        raise ValueError("Use valid latitude and longitude coordinates.")
    radii = (radius_m,) if radius_m is not None else ADAPTIVE_RADII
    distances = {}
    candidates = []
    for hotspot in bounding_box(queryset, origin, radii[-1]).iterator():
        distance = (
            distance_miles(origin, hotspot.latitude, hotspot.longitude)
            * METERS_PER_MILE
        )
        if distance <= radii[-1]:
            distances[hotspot.pk] = distance
            candidates.append(hotspot)
    steps = []
    for radius in radii:
        steps.append(radius)
        matches = [hotspot for hotspot in candidates if distances[hotspot.pk] <= radius]
        if len(matches) >= TARGET_RESULTS:
            break
    # Stable ties use distance, then record ID. Other public sorts retain those
    # ties without recomputing haversine distances for each possible radius.
    matches.sort(key=lambda hotspot: (distances[hotspot.pk], hotspot.pk))
    if sort and sort != "nearest":
        matches = sort_hotspots(matches, sort)
    return {
        "hotspots": matches,
        "distances": {hotspot.pk: distances[hotspot.pk] for hotspot in matches},
        "radius_m": radius,
        "initial_radius_m": radii[0],
        "expanded": len(steps) > 1,
        "expansion_steps": steps,
        "total_count": len(matches),
    }
