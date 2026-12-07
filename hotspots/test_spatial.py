from decimal import Decimal
from math import degrees
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.urls import reverse

from .filters import apply_filters
from .models import Hotspot
from .sorting import EARTH_RADIUS_MILES, distance_miles
from .spatial import METERS_PER_MILE, nearby_hotspots
from .tests import make_hotspot

ORIGIN = (40.7484, -73.9857)


def at_distance(pk, meters, **overrides):
    latitude = ORIGIN[0] + degrees(meters / (EARTH_RADIUS_MILES * METERS_PER_MILE))
    return make_hotspot(
        pk,
        latitude=Decimal(str(latitude)),
        longitude=Decimal(str(ORIGIN[1])),
        **overrides,
    )


class NearbySearchTests(TestCase):
    def test_adaptive_search_expands_once_over_one_set_of_measured_rows(self):
        for number, distance in enumerate(
            (100, 300, 700, 800, 900, 4900, 5100), start=1
        ):
            at_distance(number, distance)
        with patch("hotspots.spatial.distance_miles", wraps=distance_miles) as measured:
            result = nearby_hotspots(Hotspot.objects.all(), ORIGIN)
        self.assertEqual(result["radius_m"], 1000)
        self.assertEqual(result["initial_radius_m"], 500)
        self.assertEqual(result["expansion_steps"], [500, 1000])
        self.assertTrue(result["expanded"])
        self.assertEqual(result["total_count"], 5)
        self.assertEqual(measured.call_count, 6)
        self.assertEqual([item.pk for item in result["hotspots"]], [1, 2, 3, 4, 5])

    def test_adaptive_stops_at_500_when_enough_and_at_5000_when_sparse(self):
        for number in range(1, 6):
            at_distance(number, number * 50)
        result = nearby_hotspots(Hotspot.objects.all(), ORIGIN)
        self.assertEqual(result["radius_m"], 500)
        self.assertFalse(result["expanded"])
        Hotspot.objects.all().delete()
        at_distance(10, 4900)
        at_distance(11, 5100)
        result = nearby_hotspots(Hotspot.objects.all(), ORIGIN)
        self.assertEqual(result["radius_m"], 5000)
        self.assertEqual(result["total_count"], 1)
        self.assertEqual(result["expansion_steps"], [500, 1000, 2000, 5000])

    def test_all_explicit_radii_are_hard_cutoffs(self):
        for radius in (500, 1000, 2000, 5000, 10000):
            with self.subTest(radius=radius):
                Hotspot.objects.all().delete()
                at_distance(1, radius - 0.01)
                at_distance(2, radius + 0.01)
                result = nearby_hotspots(Hotspot.objects.all(), ORIGIN, radius)
                self.assertEqual([item.pk for item in result["hotspots"]], [1])
                self.assertEqual(result["radius_m"], radius)
                self.assertFalse(result["expanded"])
                self.assertEqual(result["expansion_steps"], [radius])

    def test_filtering_happens_before_adaptive_target_and_empty_stays_empty(self):
        for number in range(1, 7):
            at_distance(number, 100, provider="Other")
        at_distance(10, 1500, provider="Chosen", name="Nearby hotspot")
        filtered = apply_filters(
            Hotspot.objects.filter(is_active=True), {"provider": "Chosen"}
        )
        result = nearby_hotspots(filtered, ORIGIN)
        self.assertEqual(result["radius_m"], 5000)
        self.assertEqual([item.pk for item in result["hotspots"]], [10])
        empty = nearby_hotspots(filtered, ORIGIN, 500)
        self.assertEqual(empty["total_count"], 0)
        self.assertFalse(empty["expanded"])

    def test_invalid_radii_are_rejected_and_nearest_ties_use_id(self):
        at_distance(2, 100)
        at_distance(1, 100)
        result = nearby_hotspots(Hotspot.objects.all(), ORIGIN, 500)
        self.assertEqual([item.pk for item in result["hotspots"]], [1, 2])
        for radius in (0, 750, 10001, True, "500"):
            with self.subTest(radius=radius), self.assertRaises(ValueError):
                nearby_hotspots(Hotspot.objects.all(), ORIGIN, radius)


@override_settings(GEOCODING_ENABLED=False, DEMO_MODE=False)
class AgentSharedDiscoveryTests(TestCase):
    def test_verified_location_id_uses_same_adaptive_search_and_drops_place_keyword(
        self,
    ):
        origin = make_hotspot(
            1, name="Empire State Building", latitude=ORIGIN[0], longitude=ORIGIN[1]
        )
        for number in range(2, 7):
            at_distance(
                number, 700, name=f"Different hotspot {number}", provider="Chosen"
            )
        params = {
            "location_id": f"hotspot:{origin.pk}",
            "q": "Empire State Building",
            "provider": "Chosen",
            "limit": 10,
        }
        result = self.client.get(reverse("concierge:hotspots"), params).json()
        self.assertEqual(result["total_count"], 5)
        self.assertEqual(result["radius_m"], 1000)
        self.assertEqual(result["expansion_steps"], [500, 1000])
        self.assertNotIn("q", result["filters"])
        self.assertEqual(result["origin"]["candidate_id"], "hotspot:1")
        self.assertTrue(all(item["distance_m"] == 700 for item in result["hotspots"]))

    def test_location_and_coordinates_cannot_disagree_or_reference_retired_hotspot(
        self,
    ):
        make_hotspot(1, is_active=False)
        for params in (
            {"location_id": "hotspot:1"},
            {"location_id": "made-up"},
            {"location_id": "hotspot:1", "near": "40.7,-73.9"},
        ):
            with self.subTest(params=params):
                self.assertEqual(
                    self.client.get(reverse("concierge:hotspots"), params).status_code,
                    400,
                )

    def test_plain_keyword_search_and_provider_filter_never_resolve_locations(self):
        make_hotspot(1, name="Empire State Building", provider="Chosen")
        with patch("hotspots.geocoding.requests.get") as fetch:
            result = self.client.get(
                reverse("concierge:hotspots"),
                {"q": "Empire State Building", "provider": "Chosen"},
            ).json()
        fetch.assert_not_called()
        self.assertEqual(result["count"], 1)
        self.assertNotIn("radius_m", result)
