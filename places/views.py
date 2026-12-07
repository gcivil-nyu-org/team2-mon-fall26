from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_GET

from hotspots.models import Hotspot

from .models import PointOfInterest
from .services import RADII, nearby_places


@require_GET
def nearby(request, pk):
    hotspot = get_object_or_404(Hotspot, pk=pk, is_active=True)
    category = request.GET.get("category", "all")
    radius = request.GET.get("radius", "500")
    if category not in {"all", *PointOfInterest.Category.values}:
        return JsonResponse({"error": "Choose a supported place category."}, status=400)
    if radius not in {str(value) for value in RADII}:
        return JsonResponse(
            {"error": f"Radius must be one of {', '.join(map(str, RADII))} meters."},
            status=400,
        )
    return JsonResponse(nearby_places(hotspot, category, int(radius)))
