from collections import Counter
from urllib.parse import urlencode

from django.conf import settings
from django.db.models import Avg, Count, Q
from django.http import JsonResponse
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.contrib.auth.views import redirect_to_login
from django.views.decorators.http import require_GET, require_POST

from availability.models import AvailabilityReport
from availability.services import availability_by_hotspot, hotspot_availability
from reviews.forms import ReviewReplyForm
from reviews.models import Review, ReviewReply, ReviewVote
from moderation.registry import REVIEW, REVIEW_REPLY
from moderation.services import flagged_ids
from reviews.services import rating_summary, visible_reviews

from .filters import active_filter_chips, apply_filters, filter_options, read_params
from .geocoding import resolve_location
from .models import Hotspot, HotspotFollow
from .sorting import SORTS, distance_miles, parse_near, sort_hotspots
from .spatial import METERS_PER_MILE, nearby_hotspots

SEARCH_RADII = (
    ("auto", "Auto: 500 m to 5 km"),
    ("500", "500 m"),
    ("1000", "1 km"),
    ("2000", "2 km"),
    ("5000", "5 km"),
    ("10000", "10 km"),
)


def _radius_label(radius):
    return f"{radius} m" if radius < 1000 else f"{radius / 1000:g} km"


def _search_map_data(active_hotspots, filters):
    """Share location resolution and spatial results between HTML and JSON."""
    if filters.get("mode") != "nearby" or not filters.get("q"):
        hotspots = sort_hotspots(
            apply_filters(active_hotspots, filters),
            filters.get("sort"),
            filters.get("near"),
        )
        return _map_data(hotspots, filters.get("sort"), filters.get("near")), None, None
    radius_value = filters.get("radius", "auto")
    if radius_value not in dict(SEARCH_RADII):
        return (
            [],
            {
                "status": "invalid",
                "message": "Choose Auto or a search radius between 500 m and 10 km.",
                "locations": [],
            },
            None,
        )
    location = resolve_location(filters["q"], filters.get("location_id"))
    if location.get("status") != "resolved" or not location.get("origin"):
        return [], location, None
    origin = location["origin"]
    filters["location_id"] = origin["candidate_id"]
    nearby = nearby_hotspots(
        apply_filters(active_hotspots, filters),
        (origin["latitude"], origin["longitude"]),
        radius_m=None if radius_value == "auto" else int(radius_value),
        sort=filters.get("sort"),
    )
    records = _map_data(
        nearby["hotspots"],
        filters.get("sort") or "nearest",
        distances_m=nearby["distances"],
    )
    spatial = {
        key: value
        for key, value in nearby.items()
        if key not in ("hotspots", "distances")
    }
    spatial["radius_label"] = _radius_label(spatial["radius_m"])
    return records, location, spatial


def _map_settings():
    return {
        "demo_mode": settings.DEMO_MODE,
        "tile_url": settings.MAP_TILE_URL,
        "tile_attribution": settings.MAP_ATTRIBUTION,
    }


def _serialize_hotspot(hotspot, summary, reliability):
    return {
        "id": hotspot.pk,
        "name": hotspot.display_name,
        "choice_label": hotspot.choice_label,
        "latitude": float(hotspot.latitude),
        "longitude": float(hotspot.longitude),
        "location": hotspot.location_description,
        "borough": hotspot.borough,
        "neighborhood": hotspot.neighborhood_name,
        "provider": hotspot.provider,
        "access_type": hotspot.access_type,
        "location_type": hotspot.location_type,
        "ssid": hotspot.ssid,
        "profile_url": hotspot.get_absolute_url(),
        "average_rating": summary["average"],
        "rating_count": summary["count"],
        "review_count": summary["review_count"],
        "has_demo_reviews": summary["has_demo_reviews"],
        "source_url": hotspot.source_url,
        "source_acquired_on": hotspot.source_acquired_on.isoformat(),
        "reliability_score": reliability["score"],
        "availability_report_count": reliability["report_count"],
    }


def _map_data(hotspots, sort=None, near=None, distances_m=None):
    availability = availability_by_hotspot([hotspot.pk for hotspot in hotspots])
    aggregates = {
        row["hotspot_id"]: row
        for row in visible_reviews()
        .filter(hotspot__in=hotspots)
        .order_by()
        .values("hotspot_id")
        .annotate(
            average=Avg("rating"),
            count=Count("pk"),
            review_count=Count("pk", filter=~Q(body="")),
            demo_count=Count("pk", filter=Q(is_demo=True)),
        )
    }
    records = []
    for hotspot in hotspots:
        row = aggregates.get(hotspot.pk)
        summary = {
            "average": round(float(row["average"]), 1) if row else None,
            "count": row["count"] if row else 0,
            "review_count": row["review_count"] if row else 0,
            "has_demo_reviews": bool(row and row["demo_count"]),
        }
        records.append(_serialize_hotspot(hotspot, summary, availability[hotspot.pk]))
    origin = parse_near(near)
    for record in records:
        if distances_m is not None and record["id"] in distances_m:
            distance = distances_m[record["id"]]
            record["distance_m"] = round(distance)
            record["distance_miles"] = round(distance / METERS_PER_MILE, 2)
            continue
        record["distance_miles"] = (
            round(distance_miles(origin, record["latitude"], record["longitude"]), 2)
            if origin
            else None
        )
    label_counts = Counter(record["choice_label"] for record in records)
    for record in records:
        label = record["choice_label"]
        if label_counts[label] > 1:
            record["choice_label"] = f"{label} (Record {record['id']})"
    if settings.DEMO_MODE and not sort:
        records.sort(key=lambda record: record["id"] != 1344)
    return records


def _attach_replies(reviews, user):
    """Give each written review its replies the viewer may see, oldest first.

    Held replies are shown only to their author (E05), like held discussion comments.
    """
    written = {
        review.pk: review for review in reviews if review.body and not review.is_demo
    }
    for review in reviews:
        review.reply_list = []
    if not written:
        return
    replies = ReviewReply.objects.filter(review_id__in=list(written)).select_related(
        "author"
    )
    if user.is_authenticated:
        replies = replies.filter(Q(is_held=False) | Q(author=user))
    else:
        replies = replies.filter(is_held=False)
    for reply in replies:
        written[reply.review_id].reply_list.append(reply)


def _without_location(params, path):
    """The same results without "Near me": no location and no distance sort."""
    remaining = {
        key: value
        for key, value in read_params(params).items()
        if key != "near" and not (key == "sort" and value == "nearest")
    }
    return f"{path}?{urlencode(remaining)}" if remaining else path


@require_GET
def map_view(request):
    active_hotspots = Hotspot.objects.filter(is_active=True)
    filters = read_params(request.GET)
    map_data, location, spatial = _search_map_data(active_hotspots, filters)
    # Explicit mode is required for spatial behavior; existing shared q/near URLs
    # remain keyword searches. The blank landing form starts in nearby mode.
    search_mode = filters.get("mode") or (
        "keyword"
        if filters.get("q") or filters.get("near") or filters.get("sort") == "nearest"
        else "nearby"
    )
    keyword_values = {
        key: value
        for key, value in filters.items()
        if key not in ("location_id", "radius")
    }
    keyword_values["mode"] = "keyword"
    choices = []
    for candidate in (location or {}).get("locations", []):
        values = {**filters, "location_id": candidate["candidate_id"]}
        choices.append(
            {**candidate, "select_url": f"{request.path}?{urlencode(values)}"}
        )
    origin = (location or {}).get("origin") if spatial else None
    total_count = active_hotspots.count()
    context = {
        **_map_settings(),
        "map_data": map_data,
        "hotspot_count": len(map_data),
        "total_count": total_count,
        "provider_count": len({item["provider"] for item in map_data}),
        "borough_count": len({item["borough"] for item in map_data}),
        "filters": filters,
        "is_filtered": any(
            name not in ("sort", "near", "mode", "radius", "location_id")
            for name in filters
        ),
        "search_mode": search_mode,
        "radius_options": SEARCH_RADII,
        "search_radius": filters.get("radius", "auto"),
        "location_result": location,
        "location_choices": choices,
        "search_origin": (
            {**origin, "radius_m": spatial["radius_m"]} if origin else None
        ),
        "spatial_search": spatial,
        "keyword_search_url": f"{request.path}?{urlencode(keyword_values)}",
        "near_without_location": filters.get("sort") == "nearest"
        and "near" not in filters
        and not origin
        and search_mode != "nearby",
        "clear_location_url": _without_location(request.GET, request.path),
        "sort_options": SORTS.items(),
        "filter_options": (
            filter_options(active_hotspots, filters.get("borough"))
            if total_count
            else {}
        ),
        "neighborhood_cleared": bool(request.GET.get("neighborhood", "").strip())
        and "neighborhood" not in filters,
        "filter_chips": active_filter_chips(filters, request.path),
    }
    return render(request, "hotspots/map.html", context)


@require_GET
def detail(request, pk):
    hotspot = get_object_or_404(Hotspot, pk=pk, is_active=True)
    all_reviews = visible_reviews().filter(hotspot=hotspot)
    summary = rating_summary(all_reviews)
    availability = hotspot_availability(hotspot)
    reviews = list(
        all_reviews.select_related("author").annotate(
            upvote_count=Count("votes", filter=Q(votes__value=ReviewVote.UP)),
            downvote_count=Count("votes", filter=Q(votes__value=ReviewVote.DOWN)),
        )
    )
    _attach_replies(reviews, request.user)
    voted_ids = set()
    downvoted_ids = set()
    user_review = None
    user_report = None
    is_following = False
    if request.user.is_authenticated:
        for review_id, value in ReviewVote.objects.filter(
            user=request.user, review__hotspot=hotspot
        ).values_list("review_id", "value"):
            (voted_ids if value == ReviewVote.UP else downvoted_ids).add(review_id)
        user_review = Review.objects.filter(
            hotspot=hotspot, author=request.user, is_demo=False
        ).first()
        user_report = AvailabilityReport.objects.filter(
            hotspot=hotspot, reporter=request.user
        ).first()
        is_following = HotspotFollow.objects.filter(
            user=request.user,
            hotspot=hotspot,
        ).exists()
    context = {
        **_map_settings(),
        "hotspot": hotspot,
        "reviews": reviews,
        "voted_ids": voted_ids,
        "downvoted_ids": downvoted_ids,
        "flagged_ids": flagged_ids(request.user, REVIEW),
        "flagged_reply_ids": flagged_ids(request.user, REVIEW_REPLY),
        "reply_form": ReviewReplyForm(),
        "user_review": user_review,
        "user_report": user_report,
        "is_following": is_following,
        "rating_summary": summary,
        "availability": availability,
        "profile_map_data": _serialize_hotspot(hotspot, summary, availability),
    }
    return render(request, "hotspots/detail.html", context)


@require_GET
def hotspot_data(request):
    filters = read_params(request.GET)
    records, location, spatial = _search_map_data(
        Hotspot.objects.filter(is_active=True), filters
    )
    payload = {"count": len(records), "filters": filters, "hotspots": records}
    status = 200
    if location is not None:
        payload["location"] = location
        payload["search"] = spatial
        payload["search_performed"] = spatial is not None
        status = {"unavailable": 503, "throttled": 429, "invalid": 400}.get(
            location.get("status"), 200
        )
    response = JsonResponse(payload, status=status)
    retry_after = location.get("retry_after") if location else None
    if isinstance(retry_after, int) and retry_after > 0:
        response["Retry-After"] = str(retry_after)
    return response


@require_POST
def follow(request, pk):
    hotspot = get_object_or_404(Hotspot, pk=pk, is_active=True)
    if not request.user.is_authenticated:
        # Login redirects with GET; return to the profile to retry the action.
        return redirect_to_login(hotspot.get_absolute_url())
    HotspotFollow.objects.get_or_create(
        user=request.user,
        hotspot=hotspot,
    )
    return redirect(hotspot.get_absolute_url())


@require_POST
def unfollow(request, pk):
    hotspot = get_object_or_404(Hotspot, pk=pk, is_active=True)
    if not request.user.is_authenticated:
        return redirect_to_login(hotspot.get_absolute_url())
    HotspotFollow.objects.filter(
        user=request.user,
        hotspot=hotspot,
    ).delete()
    return redirect(hotspot.get_absolute_url())


@login_required
@require_GET
def followed(request):
    hotspots = (
        Hotspot.objects.filter(
            followers__user=request.user,
            is_active=True,
        )
        .distinct()
        .order_by("borough", "name", "hotspot_id")
    )

    return render(
        request,
        "hotspots/followed.html",
        {"hotspots": hotspots},
    )
