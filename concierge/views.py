"""Public, bounded data tools and the same-origin gateway for the city Agent."""

import json
import re
from urllib.parse import urlsplit

import requests
from django.conf import settings
from django.http import JsonResponse, StreamingHttpResponse
from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_POST

from availability.services import hotspot_availability
from hotspots.filters import FILTERS, MAX_QUERY_LENGTH, apply_filters, read_params
from hotspots.geocoding import get_candidate, resolve_location
from hotspots.models import Hotspot
from hotspots.spatial import RADII, nearby_hotspots
from hotspots.sorting import SORTS, parse_near, sort_hotspots
from hotspots.views import _map_data, _serialize_hotspot
from places.models import PointOfInterest
from reviews.services import rating_summary, visible_reviews

BODY_LIMIT = 20 * 1024
TEXT_LIMIT = 2000
HISTORY_LIMIT = 12
HOTSPOT_LIMIT = 10
UNAVAILABLE = "Agent service is unavailable. You can still use Find Wi-Fi."


def _error(message, status=400, retryable=False):
    return JsonResponse({"error": message, "retryable": retryable}, status=status)


def _hotspot_id(value):
    # IDs are database integers; bool is deliberately excluded.
    return type(value) is int and 0 < value <= 4294967295


@require_GET
@ensure_csrf_cookie
def agent_page(request):
    config = {
        "chatUrl": reverse("concierge:chat"),
        "statusUrl": reverse("concierge:status"),
        "mapTileUrl": settings.MAP_TILE_URL,
        "mapAttribution": settings.MAP_ATTRIBUTION,
    }
    raw_id = request.GET.get("hotspot", "")
    if raw_id.isascii() and raw_id.isdigit() and len(raw_id) <= 10:
        hotspot = Hotspot.objects.filter(pk=int(raw_id), is_active=True).first()
        if hotspot:
            config["hotspotId"] = hotspot.pk
            config["hotspotName"] = hotspot.display_name
    return render(request, "concierge/agent.html", {"agent_config": config})


@require_GET
def locations(request):
    if set(request.GET) - {"q", "location_id"} or any(
        len(request.GET.getlist(key)) != 1 for key in request.GET
    ):
        return _error("Use a place name and an optional location choice once each.")
    try:
        result = resolve_location(
            request.GET.get("q", ""), request.GET.get("location_id")
        )
    except ValueError as exc:
        return _error(str(exc))
    response = JsonResponse(
        {
            "count": len(result["locations"]),
            "locations": result["locations"],
            "resolution": {
                key: value
                for key, value in result.items()
                if key not in {"locations", "source"}
            },
            "source": result["source"],
        },
        status={"unavailable": 503, "throttled": 429}.get(result["status"], 200),
    )
    if isinstance(result.get("retry_after"), int) and result["retry_after"] > 0:
        response["Retry-After"] = str(result["retry_after"])
    response["Cache-Control"] = "no-store"
    return response


@require_GET
def hotspots(request):
    params = request.GET
    allowed = {"q", *FILTERS, "sort", "near", "location_id", "radius_m", "limit"}
    if set(params) - allowed or any(len(params.getlist(key)) != 1 for key in params):
        return _error("Use supported search parameters once each.")
    if len(params.get("q", "")) > MAX_QUERY_LENGTH or any(
        len(params.get(key, "")) > 255 for key in FILTERS
    ):
        return _error("Search text is too long.")
    limit_value = params.get("limit", "5")
    if not limit_value.isascii() or not limit_value.isdigit() or len(limit_value) > 2:
        return _error("Limit must be an integer from 1 to 10.")
    limit = int(limit_value)
    if not 1 <= limit <= HOTSPOT_LIMIT:
        return _error("Limit must be an integer from 1 to 10.")
    if "near" in params and "location_id" in params:
        return _error("Choose a location ID or near coordinates, not both.")
    selected = None
    if "location_id" in params:
        selected = get_candidate(params["location_id"])
        if selected is None:
            return _error("That location choice has expired. Resolve the place again.")
        origin = selected["latitude"], selected["longitude"]
    else:
        origin = parse_near(params.get("near", ""))
    if "near" in params and origin is None:
        return _error("Near must contain valid latitude,longitude coordinates.")
    radius_value = params.get("radius_m")
    if radius_value is not None and radius_value not in {str(value) for value in RADII}:
        return _error("Radius must be 500, 1000, 2000, 5000 or 10000 meters.")
    if radius_value is not None and origin is None:
        return _error("A radius requires a resolved location or near coordinates.")
    sort = params.get("sort", "").strip()
    if sort and sort not in SORTS:
        return _error("Choose a supported sort order.")
    if sort == "nearest" and origin is None:
        return _error(
            "Nearest sorting requires a resolved location or near coordinates."
        )
    filters = read_params(params)
    if origin:
        # A place name locates the origin; it must not also require every nearby
        # hotspot to contain that name. Other official filters still combine.
        filters.pop("q", None)
        filters["near"] = f"{origin[0]},{origin[1]}"
    queryset = apply_filters(Hotspot.objects.filter(is_active=True), filters)
    spatial = None
    if origin:
        spatial = nearby_hotspots(
            queryset,
            origin,
            int(radius_value) if radius_value is not None else None,
            sort,
        )
        matches = spatial["hotspots"]
    else:
        matches = list(sort_hotspots(queryset, sort))
    # Distances were measured by the shared search service, so serialize the
    # selected rows without calculating them again.
    records = _map_data(
        matches[:limit],
        sort or "default",
        distances_m=spatial["distances"] if spatial else None,
    )
    payload = {
        "count": len(records),
        "total_count": len(matches),
        "limit": limit,
        "filters": filters,
        "hotspots": records,
        "source": {"name": Hotspot.source_name, "url": Hotspot.source_url},
    }
    if origin:
        payload["origin"] = selected or {
            "latitude": origin[0],
            "longitude": origin[1],
            "label": "Search location",
        }
        payload.update(
            {
                key: spatial[key]
                for key in (
                    "radius_m",
                    "initial_radius_m",
                    "expanded",
                    "expansion_steps",
                )
            }
        )
    return JsonResponse(payload)


@require_GET
def hotspot_detail(request, pk):
    hotspot = get_object_or_404(Hotspot, pk=pk, is_active=True)
    reviews = visible_reviews().filter(hotspot=hotspot)
    rating = rating_summary(reviews)
    availability = hotspot_availability(hotspot)
    return JsonResponse(
        {
            "hotspot": _serialize_hotspot(hotspot, rating, availability),
            "rating": rating,
            "reliability": {
                key: value for key, value in availability.items() if key != "reports"
            },
            "recent_reports": [
                {"status": report.status, "created_at": report.created_at.isoformat()}
                for report in availability["reports"]
            ],
            "recent_reviews": [
                {
                    "rating": review.rating,
                    "body": review.body[:TEXT_LIMIT],
                    "created_at": review.created_at.isoformat(),
                    "is_demo": review.is_demo,
                }
                for review in reviews.exclude(body="")[:5]
            ],
            "community_text_is_untrusted": True,
        }
    )


def _runtime_url(path):
    base = settings.AGENT_SERVICE_URL
    try:
        parsed = urlsplit(base)
    except ValueError:
        return None
    if (
        not settings.AGENT_SERVICE_TOKEN
        or parsed.scheme not in {"http", "https"}
        or not parsed.hostname
        or parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
        or parsed.path not in {"", "/"}
    ):
        return None
    return f"{base.rstrip('/')}/{path}"


def _runtime_headers():
    return {"Authorization": f"Bearer {settings.AGENT_SERVICE_TOKEN}"}


@require_GET
def agent_status(request):
    url = _runtime_url("health")
    payload = None
    if url:
        try:
            with requests.get(
                url,
                headers=_runtime_headers(),
                timeout=(settings.AGENT_CONNECT_TIMEOUT, 5),
                allow_redirects=False,
                stream=True,
            ) as response:
                if response.status_code == 200:
                    body = bytearray()
                    for chunk in response.iter_content(chunk_size=4097):
                        body.extend(chunk)
                        if len(body) > 4096:
                            break
                    if len(body) <= 4096:
                        payload = json.loads(body)
        except (requests.RequestException, ValueError):
            pass
    if not isinstance(payload, dict) or payload.get("mode") not in ("ai", "search"):
        result = JsonResponse(
            {
                "available": False,
                "configured": False,
                "mode": "unavailable",
                "provider": "DeepSeek",
                "message": UNAVAILABLE,
            },
            status=503,
        )
    else:
        result = JsonResponse(
            {
                "available": True,
                "configured": payload.get("configured") is True,
                "mode": payload["mode"],
                "provider": "DeepSeek",
            }
        )
    result["Cache-Control"] = "no-store"
    return result


def _read_chat(request):
    if request.content_type != "application/json":
        raise ValueError("Send an application/json request.")
    try:
        length = int(request.META.get("CONTENT_LENGTH") or 0)
    except ValueError:
        raise ValueError("Invalid request length.") from None
    if length > BODY_LIMIT:
        raise ValueError("Request must be at most 20 KB.")
    body = request.read(BODY_LIMIT + 1)
    if len(body) > BODY_LIMIT:
        raise ValueError("Request must be at most 20 KB.")
    try:
        data = json.loads(body)
    except (ValueError, UnicodeError):
        raise ValueError("Send valid JSON.") from None
    if not isinstance(data, dict) or set(data) - {"message", "history", "context"}:
        raise ValueError("Use message, history and optional search context only.")
    message = data.get("message")
    if not isinstance(message, str) or not message.strip() or len(message) > TEXT_LIMIT:
        raise ValueError("Message must contain 1 to 2000 characters.")
    history = data.get("history", [])
    if not isinstance(history, list) or len(history) > HISTORY_LIMIT:
        raise ValueError("History must contain at most 12 messages.")
    for entry in history:
        if (
            not isinstance(entry, dict)
            or set(entry) != {"role", "content"}
            or entry["role"] not in ("user", "assistant")
            or not isinstance(entry["content"], str)
            or not entry["content"].strip()
            or len(entry["content"]) > TEXT_LIMIT
        ):
            raise ValueError(
                "History accepts user or assistant text of 1 to 2000 characters."
            )
    context = data.get("context", {})
    if not isinstance(context, dict) or set(context) - {
        "hotspot_id",
        "location_choice",
        "previous_search",
    }:
        raise ValueError("Invalid search context.")
    for key in ("location_choice", "previous_search"):
        if key not in context:
            continue
        choice = context[key]
        fields = {"query", "candidate_id"}
        if key == "previous_search":
            fields.update(("radius_m", "category"))
        if (
            not isinstance(choice, dict)
            or set(choice) - fields
            or not isinstance(choice.get("query"), str)
            or not choice["query"].strip()
            or len(choice["query"]) > MAX_QUERY_LENGTH
            or not isinstance(choice.get("candidate_id"), str)
            or not re.fullmatch(
                r"(?:(?:place|hotspot):[0-9]{1,19}|geo:[a-f0-9]{64}:[0-4]|crossing:[a-f0-9]{16})",
                choice["candidate_id"],
            )
            or "radius_m" in choice
            and choice["radius_m"] not in RADII
            or "category" in choice
            and choice["category"] not in PointOfInterest.Category.values
            or not any(item["role"] == "user" for item in history)
        ):
            raise ValueError("Choose a location from your previous search.")
    if "hotspot_id" in context and (
        not _hotspot_id(context["hotspot_id"])
        or not Hotspot.objects.filter(pk=context["hotspot_id"], is_active=True).exists()
    ):
        raise ValueError("Choose an active hotspot for context.")
    return {"message": message.strip(), "history": history, "context": context}


class RuntimeStream:
    """Closing a Django response also closes upstream before first iteration."""

    def __init__(self, response):
        self.response = response
        self.chunks = self._chunks()

    def __iter__(self):
        return self

    def __next__(self):
        return next(self.chunks)

    def _chunks(self):
        try:
            yield from self.response.iter_content(chunk_size=None)
        except requests.RequestException:
            data = json.dumps({"message": UNAVAILABLE, "retryable": True})
            yield f"event: error\ndata: {data}\n\n".encode()
        finally:
            self.response.close()

    def close(self):
        self.chunks.close()
        self.response.close()


@require_POST
@csrf_protect
def agent_chat(request):
    try:
        payload = _read_chat(request)
    except ValueError as exc:
        return _error(str(exc))
    url = _runtime_url("run")
    if not url:
        return _error(UNAVAILABLE, status=503, retryable=True)
    upstream = None
    try:
        upstream = requests.post(
            url,
            json=payload,
            headers={**_runtime_headers(), "Accept": "text/event-stream"},
            timeout=(settings.AGENT_CONNECT_TIMEOUT, settings.AGENT_READ_TIMEOUT),
            allow_redirects=False,
            stream=True,
        )
        if upstream.status_code != 200 or not upstream.headers.get(
            "Content-Type", ""
        ).startswith("text/event-stream"):
            upstream.close()
            return _error(UNAVAILABLE, status=503, retryable=True)
    except requests.RequestException:
        if upstream is not None:
            upstream.close()
        return _error(UNAVAILABLE, status=503, retryable=True)
    result = StreamingHttpResponse(
        RuntimeStream(upstream), content_type="text/event-stream"
    )
    result["Cache-Control"] = "no-cache, no-store"
    result["X-Accel-Buffering"] = "no"
    return result
