"""Submitted NYC place searches, with shared caching and one provider request at a time."""

import hashlib
import json
import math
import re
import time
from datetime import timedelta
from email.utils import parsedate_to_datetime
from urllib.parse import urlsplit

import requests
from django.conf import settings
from django.db import DatabaseError, transaction
from django.db.models import Case, IntegerField, Q, Value, When
from django.db.models.functions import Lower
from django.utils import timezone

from places.models import PointOfInterest

from . import intersections
from .models import GeocodeCache, GeocoderThrottle, Hotspot

MAX_QUERY_LENGTH = 100
MAX_CANDIDATES = 5
MAX_RESPONSE_BYTES = 64 * 1024
POSITIVE_TTL = timedelta(days=7)
NEGATIVE_TTL = timedelta(minutes=5)
REQUEST_INTERVAL = timedelta(seconds=1.1)
FAILURE_COOLDOWN = timedelta(seconds=30)
# south, west, north, east: a deliberately bounded NYC-area viewbox.
NYC_BOUNDS = (40.4774, -74.2591, 40.9176, -73.7002)
OSM_SOURCE = {
    "name": "OpenStreetMap / Nominatim",
    "url": "https://www.openstreetmap.org/copyright",
}
LOCAL_SOURCE = {"name": "Connect NYC local catalog", "url": "/"}
KEYWORDS = {
    "wifi",
    "wi-fi",
    "wi fi",
    "hotspot",
    "hotspots",
    "free wifi",
    "free wi-fi",
    "cafes",
    "coffee",
    "libraries",
    "bookstores",
    "all",
}


def _clean_query(query):
    if not isinstance(query, str) or len(query) > MAX_QUERY_LENGTH:
        raise ValueError("Use a place name or address of at most 100 characters.")
    return " ".join(query.split())


def _in_nyc(latitude, longitude):
    south, west, north, east = NYC_BOUNDS
    return south <= latitude <= north and west <= longitude <= east


def _local_candidate(record, source):
    latitude, longitude = float(record.latitude), float(record.longitude)
    if not _in_nyc(latitude, longitude):
        return None
    name = record.display_name if source == "hotspot" else record.name
    result = {
        "id": record.pk if source == "hotspot" else record.source_id,
        "candidate_id": f"{source}:{record.pk}",
        "name": name,
        "label": (
            record.choice_label
            if source == "hotspot"
            else ", ".join(filter(None, (name, record.address)))
        ),
        "latitude": latitude,
        "longitude": longitude,
        "source": source,
    }
    if source == "hotspot":
        result["hotspot_id"] = record.pk
    return result


def _street_address(value):
    """Normalize a numbered street address, keeping the house number and ZIP."""
    words = re.sub(r"[,.]", " ", value.casefold()).split()
    if len(words) < 2 or not re.fullmatch(r"\d+(?:-\d+)?[a-z]?", words[0]):
        return None
    zipcode = words.pop() if re.fullmatch(r"\d{5}", words[-1]) else None
    if words[-1:] in (["ny"], ["nyc"]):
        words.pop()
    if words[-2:] == ["new", "york"]:
        del words[-2:]
    if len(words) < 2:
        return None
    return tuple(intersections.STREET_WORDS.get(word, word) for word in words), zipcode


def _matches_address(address, requested):
    stored = _street_address(address or "")
    return bool(
        stored
        and stored[0] == requested[0]
        and (not requested[1] or stored[1] == requested[1])
    )


def _address_candidates(requested):
    records = PointOfInterest.objects.filter(
        address__istartswith=requested[0][0] + " "
    ).order_by("pk")
    candidates = []
    for record in records.iterator():
        if _matches_address(record.address, requested):
            candidate = _local_candidate(record, "place")
            if candidate:
                candidates.append(candidate)
                if len(candidates) == MAX_CANDIDATES:
                    break
    return candidates


_CITY_NAMES = {"new york", "new york city", "nyc", "ny"}
_BOROUGHS = {"manhattan", "brooklyn", "queens", "bronx", "staten island"}


def _catalog_name(query):
    name, *parts = (part.strip() for part in query.split(","))
    if name and all(part.casefold() in _CITY_NAMES | _BOROUGHS for part in parts):
        return name
    return query


def _library_system(query):
    name, *qualifiers = (part.strip() for part in query.casefold().split(","))
    if any(part not in _CITY_NAMES for part in qualifiers):
        return None
    name = name.removeprefix("the ")
    if name == "nypl":
        return "new york public library"
    return name if name.endswith(" public library") else None


def _library_branches(system):
    # An exact name on a single branch does not identify the whole network.
    # Give priority to the local name used by visitors, then the official name.
    return PointOfInterest.objects.filter(
        Q(operator__iexact=system)
        | Q(local_name__iexact=system)
        | Q(name__iexact=system),
        category=PointOfInterest.Category.LIBRARIES,
    ).order_by(
        Case(
            When(local_name__iexact=system, then=Value(0)),
            When(name__iexact=system, then=Value(1)),
            When(address="", then=Value(3)),
            default=Value(2),
        ),
        Lower("name"),
        "pk",
    )


def _branch_candidates(system):
    choices = []
    for branch in _library_branches(system).iterator():
        candidate = _local_candidate(branch, "place")
        if candidate:
            choices.append(candidate)
            if len(choices) == MAX_CANDIDATES:
                break
    return choices


def _local_candidates(query):
    name = _catalog_name(query)
    ranked = []
    for source, queryset in (
        ("hotspot", Hotspot.objects.filter(is_active=True)),
        ("place", PointOfInterest.objects.all()),
    ):
        for word in name.split():
            queryset = queryset.filter(name__icontains=word)
        queryset = queryset.annotate(
            match_rank=Case(
                When(name__iexact=name, then=Value(0)),
                When(name__istartswith=name, then=Value(1)),
                default=Value(2),
                output_field=IntegerField(),
            )
        ).order_by("match_rank", Lower("name"), "pk")
        seen = set()
        for record in queryset.iterator():
            candidate = _local_candidate(record, source)
            if candidate is None or (
                name != query and not _matches_name(query, candidate)
            ):
                continue
            key = (
                candidate["name"].casefold(),
                round(candidate["latitude"], 6),
                round(candidate["longitude"], 6),
            )
            if key in seen:
                continue
            seen.add(key)
            ranked.append(
                (
                    record.match_rank,
                    candidate["name"].casefold(),
                    source,
                    record.pk,
                    key,
                    candidate,
                )
            )
            if len(seen) == MAX_CANDIDATES:
                break
    candidates, seen = [], set()
    for *_rank, key, candidate in sorted(ranked):
        if key not in seen:
            candidates.append(candidate)
            seen.add(key)
        if len(candidates) == MAX_CANDIDATES:
            break
    return candidates


def get_candidate(candidate_id, query=None):
    """Read a selected server-issued ID; never accept caller-supplied coordinates."""
    if not isinstance(candidate_id, str) or len(candidate_id) > 100:
        return None
    if candidate_id.startswith("crossing:"):
        return intersections.get_candidate(candidate_id, query, MAX_CANDIDATES)
    local = re.fullmatch(r"(hotspot|place):([0-9]{1,19})", candidate_id)
    if local:
        source, number = local.groups()
        if int(number) > 9223372036854775807:
            return None
        queryset = (
            Hotspot.objects.filter(is_active=True)
            if source == "hotspot"
            else PointOfInterest.objects.all()
        )
        record = queryset.filter(pk=int(number)).first()
        candidate = _local_candidate(record, source) if record else None
        if candidate and source == "place" and query:
            system = _library_system(query)
            if system and _library_branches(system).filter(pk=record.pk).exists():
                return candidate
            address = _street_address(query)
            if address and _matches_address(record.address, address):
                return candidate
        if (
            candidate
            and query
            and not _matches_name(query, candidate)
            and not all(
                word in candidate["name"].casefold()
                for word in query.casefold().split()
            )
        ):
            return None
        return candidate
    remote = re.fullmatch(r"geo:([a-f0-9]{64}):([0-4])", candidate_id)
    if not remote:
        return None
    key, number = remote.groups()
    cached = GeocodeCache.objects.filter(key=key, expires_at__gt=timezone.now()).first()
    if cached is None or (query is not None and cached.query != query.casefold()):
        return None
    index = int(number)
    return cached.candidates[index] if index < len(cached.candidates) else None


def _matches_name(query, candidate):
    name = candidate["name"].casefold()
    if name == query.casefold():
        return True
    # Check the location qualifiers instead of trusting a sole fuzzy match.
    if "," not in query or name.isnumeric():
        return False
    parts = [part.strip() for part in query.casefold().split(",")]
    if parts[0] != name:
        return False
    if candidate["source"] == "hotspot":
        label = {candidate["label"].rsplit(" — ", 1)[-1].casefold()}
    else:
        label = {part.strip() for part in candidate["label"].casefold().split(",")}
    if candidate["source"] != "geocoder" or "new york" in label:
        label.update(_CITY_NAMES)
    return all(part and part in label for part in parts[1:])


def _resolution(
    query,
    candidates,
    *,
    status=None,
    message="",
    source=None,
    cached=False,
    selected=None,
    retry_after=None,
):
    exact = [item for item in candidates if _matches_name(query, item)]
    origin = selected or (exact[0] if len(exact) == 1 else None)
    if status is None:
        status = "resolved" if origin else "ambiguous" if candidates else "not_found"
    if status != "resolved":
        origin = None
    if not message:
        if origin:
            message = f"Searching around {origin['name']}."
        elif status == "needs_address":
            message = "Add a street number, intersection or specific landmark. A whole street or area is not a precise search origin."
        elif candidates:
            message = "Choose the place you mean before searching nearby hotspots."
        else:
            message = "No location matched in the NYC search area. Try a more specific place name or address."
    result = {
        "status": status,
        "query": query,
        "locations": candidates,
        "origin": origin,
        "message": message,
        "source": source or LOCAL_SOURCE,
        "cached": cached,
    }
    if retry_after is not None:
        result["retry_after"] = retry_after
    return result


def _provider_config():
    url = getattr(
        settings, "GEOCODING_URL", "https://nominatim.openstreetmap.org/search"
    )
    try:
        parsed = urlsplit(url)
    except ValueError:
        return None
    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
    ):
        return None
    return url, hashlib.sha256(parsed.netloc.lower().encode()).hexdigest()


def _provider_candidates(response, key, deadline):
    content = bytearray()
    # A tiny read unit lets the total deadline also stop a slow, steadily
    # trickling response that would never trigger the socket's idle timeout.
    for chunk in response.iter_content(chunk_size=1):
        if time.monotonic() >= deadline:
            raise ValueError("Location search time limit reached.")
        content.extend(chunk)
        if len(content) > MAX_RESPONSE_BYTES:
            raise ValueError("Geocoder response exceeded its limit.")
    payload = json.loads(content)
    if not isinstance(payload, list):
        raise ValueError("Geocoder response must be a list.")
    result, seen, needs_address = [], set(), False
    for row in payload[:MAX_CANDIDATES]:
        if not isinstance(row, dict):
            continue
        try:
            latitude, longitude = float(row["lat"]), float(row["lon"])
        except (KeyError, ValueError, TypeError):
            continue
        label = row.get("display_name")
        if (
            not _in_nyc(latitude, longitude)
            or not isinstance(label, str)
            or not label.strip()
        ):
            continue
        name = row.get("name")
        name = (
            name.strip()
            if isinstance(name, str) and name.strip()
            else label.split(",")[0].strip()
        )
        category = row.get("category", row.get("class", ""))
        kind = row.get("type", "")
        address_type = row.get("addresstype", "")
        address = row.get("address", {})
        house_number = (
            address.get("house_number") if isinstance(address, dict) else None
        )
        broad = (
            category == "highway"
            or address_type
            in (
                "road",
                "street",
                "city",
                "state",
                "borough",
                "suburb",
                "neighbourhood",
                "quarter",
                "county",
            )
            or (category == "boundary" and kind == "administrative")
        )
        if broad and not house_number:
            needs_address = True
            continue
        identity = (name.casefold(), round(latitude, 6), round(longitude, 6))
        if identity in seen:
            continue
        seen.add(identity)
        osm_type = row.get("osm_type")
        if osm_type not in ("node", "way", "relation"):
            osm_type = "place"
        result.append(
            {
                "id": f"geocoder:{osm_type}:{str(row.get('osm_id', len(result)))[:30]}",
                "candidate_id": f"geo:{key}:{len(result)}",
                "name": name[:255],
                "label": label.strip()[:512],
                "latitude": latitude,
                "longitude": longitude,
                "source": "geocoder",
                "category": category[:40] if isinstance(category, str) else "",
                "type": kind[:40] if isinstance(kind, str) else "",
                "address_type": (
                    address_type[:40] if isinstance(address_type, str) else ""
                ),
            }
        )
    return result, needs_address


def _retry_cooldown(value):
    """Respect both Retry-After forms without bringing a provider retry forward."""
    try:
        seconds = int(value)
        return max(FAILURE_COOLDOWN, timedelta(seconds=seconds))
    except (ValueError, OverflowError, TypeError):
        try:
            retry_at = parsedate_to_datetime(value)
            if timezone.is_naive(retry_at):
                retry_at = timezone.make_aware(
                    retry_at, timezone.get_default_timezone()
                )
            return max(FAILURE_COOLDOWN, retry_at - timezone.now())
        except (TypeError, ValueError, OverflowError):
            return timedelta(seconds=60)


def _external(query, url, provider_key):
    key = hashlib.sha256(f"{url}\n{query.casefold()}".encode()).hexdigest()
    cached = GeocodeCache.objects.filter(key=key, expires_at__gt=timezone.now()).first()
    if cached:
        return _resolution(
            query,
            cached.candidates,
            status=cached.status or None,
            source=OSM_SOURCE,
            cached=True,
        )
    # Create outside the network transaction so an initial concurrent request
    # cannot wait on row creation for the duration of the provider call.
    GeocoderThrottle.objects.get_or_create(provider_key=provider_key)
    try:
        with transaction.atomic():
            state = GeocoderThrottle.objects.select_for_update(nowait=True).get(
                pk=provider_key
            )
            now = timezone.now()
            cached = GeocodeCache.objects.filter(key=key, expires_at__gt=now).first()
            if cached:
                return _resolution(
                    query,
                    cached.candidates,
                    status=cached.status or None,
                    source=OSM_SOURCE,
                    cached=True,
                )
            if state.next_request_at and state.next_request_at > now:
                return _resolution(
                    query,
                    [],
                    status="throttled",
                    source=OSM_SOURCE,
                    message="Location search is busy. Please try again shortly.",
                    retry_after=max(
                        1, math.ceil((state.next_request_at - now).total_seconds())
                    ),
                )
            cooldown = REQUEST_INTERVAL
            try:
                south, west, north, east = NYC_BOUNDS
                timeout = max(
                    1, min(float(getattr(settings, "GEOCODING_TIMEOUT", 5)), 10)
                )
                deadline = time.monotonic() + timeout
                with requests.get(
                    url,
                    params={
                        "q": query,
                        "format": "jsonv2",
                        "limit": MAX_CANDIDATES,
                        "countrycodes": "us",
                        "viewbox": f"{west},{north},{east},{south}",
                        "bounded": 1,
                        "accept-language": "en",
                        "addressdetails": 1,
                    },
                    headers={
                        "Accept": "application/json",
                        "User-Agent": getattr(
                            settings,
                            "GEOCODING_USER_AGENT",
                            "ConnectNYC/1.0 (https://github.com/gcivil-nyu-org/team2-mon-fall26)",
                        ),
                    },
                    timeout=(min(3, timeout), timeout),
                    allow_redirects=False,
                    stream=True,
                ) as response:
                    if response.status_code != 200:
                        cooldown = FAILURE_COOLDOWN
                        if response.status_code == 429:
                            cooldown = _retry_cooldown(
                                response.headers.get("Retry-After", "60")
                            )
                        raise ValueError("Location provider unavailable.")
                    candidates, needs_address = _provider_candidates(
                        response, key, deadline
                    )
                status = "needs_address" if needs_address and not candidates else ""
                GeocodeCache.objects.update_or_create(
                    key=key,
                    defaults={
                        "query": query.casefold(),
                        "candidates": candidates,
                        "status": status,
                        "expires_at": timezone.now()
                        + (POSITIVE_TTL if candidates else NEGATIVE_TTL),
                    },
                )
                return _resolution(
                    query, candidates, status=status or None, source=OSM_SOURCE
                )
            except (
                requests.RequestException,
                ValueError,
                UnicodeError,
                RecursionError,
            ):
                cooldown = max(cooldown, FAILURE_COOLDOWN)
                return _resolution(
                    query,
                    [],
                    status="unavailable",
                    source=OSM_SOURCE,
                    message="Location search is temporarily unavailable. Try again later or use keyword search.",
                    retry_after=math.ceil(cooldown.total_seconds()),
                )
            finally:
                state.next_request_at = timezone.now() + cooldown
                state.save(update_fields=["next_request_at"])
    except DatabaseError as exc:
        if exc.args and exc.args[0] in (1205, 1213, 3572):
            return _resolution(
                query,
                [],
                status="throttled",
                source=OSM_SOURCE,
                message="Another location search is running. Please try again shortly.",
                retry_after=2,
            )
        raise


def resolve_location(query, candidate_id=None):
    """Resolve a submitted place name without changing keyword/provider search."""
    query = _clean_query(query)
    if not query:
        return _resolution(
            query,
            [],
            status="empty",
            message="Enter a place name or address to search nearby.",
        )
    if candidate_id:
        selected = get_candidate(candidate_id, query=query)
        if selected:
            return _resolution(
                query,
                [selected],
                selected=selected,
                source={
                    "geocoder": OSM_SOURCE,
                    "intersection": intersections.SOURCE,
                }.get(selected["source"], LOCAL_SOURCE),
            )
    crossings = intersections.candidates(query, MAX_CANDIDATES)
    if crossings:
        unique = len(crossings) == 1 and not candidate_id
        return _resolution(
            query,
            crossings,
            source=intersections.SOURCE,
            status="resolved" if unique else "ambiguous",
            selected=crossings[0] if unique else None,
        )
    system = _library_system(query)
    branches = _branch_candidates(system) if system else []
    if branches:
        return _resolution(
            query,
            branches,
            status="ambiguous",
            message="Choose a library branch or enter its name or street address.",
        )
    address = _street_address(query)
    addressed = _address_candidates(address) if address else []
    local = addressed or _local_candidates(query)
    if candidate_id:
        return _resolution(
            query,
            local,
            status="ambiguous",
            message="That location choice has expired or does not match this search. Choose a current result or search again.",
        )
    if addressed:
        return _resolution(
            query,
            addressed,
            selected=addressed[0] if len(addressed) == 1 else None,
            status="ambiguous" if len(addressed) > 1 else None,
        )
    exact = [item for item in local if _matches_name(query, item)]
    # Several access points can belong to the same park. Prefer a verified
    # park origin over picking one of its entrances at random.
    if (
        len(exact) > 1
        and _catalog_name(query).casefold().endswith(" park")
        and all(item["source"] == "hotspot" for item in exact)
    ):
        config = _provider_config()
        if getattr(settings, "GEOCODING_ENABLED", False) and config:
            park = _external(query, *config)
            if park["status"] == "resolved" and park["origin"].get("type") == "park":
                return park
    if exact:
        return _resolution(query, local)
    if (
        query.casefold() in KEYWORDS
        or Hotspot.objects.filter(is_active=True, provider__iexact=query).exists()
    ):
        return _resolution(
            query,
            [],
            status="keyword",
            message="This looks like a provider or category. Use keyword search or enter a named place.",
        )
    config = _provider_config()
    if not getattr(settings, "GEOCODING_ENABLED", False) or not config:
        return _resolution(
            query,
            local,
            status="ambiguous" if local else "unavailable",
            message="Choose a matching local place, or use keyword search. External location search is not enabled.",
        )
    result = _external(query, *config)
    if not result["locations"] and local:
        return _resolution(
            query,
            local,
            status="ambiguous",
            message="Choose a matching local place before searching nearby hotspots.",
        )
    return result
