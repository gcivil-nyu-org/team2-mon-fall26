"""The ordinary map distinguishes a resolved place from keyword matching."""

from decimal import Decimal
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from django.test import TestCase, override_settings
from django.urls import reverse

from .tests import make_hotspot


@override_settings(GEOCODING_ENABLED=False)
class NearbyMapSearchTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.origin = make_hotspot(
            1,
            name="Library Garden",
            latitude=Decimal("40.7500"),
            longitude=Decimal("-73.9800"),
            provider="Park Partner",
        )
        make_hotspot(
            2,
            name="Street kiosk",
            latitude=Decimal("40.7510"),
            longitude=Decimal("-73.9800"),
            provider="City Network",
        )
        make_hotspot(
            3,
            name="Distant library",
            latitude=Decimal("40.7700"),
            longitude=Decimal("-73.9800"),
            provider="City Network",
        )
        make_hotspot(
            4,
            name="Retired kiosk",
            latitude=Decimal("40.7505"),
            longitude=Decimal("-73.9800"),
            is_active=False,
        )

    def nearby(self, **params):
        return self.client.get(
            reverse("hotspots:map"),
            {
                "mode": "nearby",
                "q": "Library Garden",
                **params,
            },
        )

    def test_landing_form_defaults_to_nearby_without_changing_old_q_links(self):
        landing = self.client.get(reverse("hotspots:map"))
        self.assertEqual(landing.context["search_mode"], "nearby")
        self.assertFalse(landing.context["is_filtered"])
        legacy = self.client.get(reverse("hotspots:map"), {"q": "Library Garden"})
        self.assertEqual(legacy.context["search_mode"], "keyword")
        self.assertEqual([row["id"] for row in legacy.context["map_data"]], [1])
        self.assertIsNone(legacy.context["search_origin"])

    def test_nearby_query_is_not_applied_as_hotspot_name_filter(self):
        page = self.nearby(radius="500")
        self.assertEqual([row["id"] for row in page.context["map_data"]], [1, 2])
        self.assertEqual(page.context["search_origin"]["candidate_id"], "hotspot:1")
        self.assertEqual(page.context["spatial_search"]["radius_m"], 500)
        self.assertFalse(page.context["spatial_search"]["expanded"])
        self.assertContains(page, "This fixed radius is a firm limit")
        self.assertContains(page, 'id="search-origin"')
        self.assertContains(page, 'name="location_id" value="hotspot:1"')

    def test_auto_expansion_uses_actual_radius_and_keeps_nearest_order(self):
        page = self.nearby()
        self.assertEqual([row["id"] for row in page.context["map_data"]], [1, 2, 3])
        self.assertEqual(page.context["spatial_search"]["radius_m"], 5000)
        self.assertEqual(page.context["search_origin"]["radius_m"], 5000)
        self.assertContains(page, "Auto expanded the search from 500 m to 5 km")
        distances = [row["distance_m"] for row in page.context["map_data"]]
        self.assertEqual(distances, sorted(distances))

    def test_ordinary_filters_combine_with_nearby_without_hiding_the_origin(self):
        page = self.nearby(radius="500", provider="City Network")
        self.assertEqual([row["id"] for row in page.context["map_data"]], [2])
        self.assertEqual(page.context["search_origin"]["name"], "Library Garden")
        chips = {chip["name"]: chip for chip in page.context["filter_chips"]}
        preserved = parse_qs(urlsplit(chips["provider"]["remove_url"]).query)
        self.assertEqual(preserved["location_id"], ["hotspot:1"])
        self.assertEqual(preserved["radius"], ["500"])
        removed_place = parse_qs(urlsplit(chips["q"]["remove_url"]).query)
        self.assertNotIn("location_id", removed_place)

    def test_ambiguous_places_show_choices_with_current_filters_and_radius(self):
        make_hotspot(5, name="Garden Annex")
        page = self.nearby(q="Garden", radius="1000", provider="City Network")
        self.assertEqual(page.context["location_result"]["status"], "ambiguous")
        self.assertEqual(page.context["map_data"], [])
        self.assertContains(page, "Which place did you mean?")
        self.assertNotContains(page, "No hotspots match your search")
        choice = page.context["location_choices"][0]
        query = parse_qs(urlsplit(choice["select_url"]).query)
        self.assertEqual(query["q"], ["Garden"])
        self.assertEqual(query["radius"], ["1000"])
        self.assertEqual(query["provider"], ["City Network"])
        self.assertEqual(query["location_id"], [choice["candidate_id"]])

    def test_selected_candidate_and_radius_are_preserved_in_api(self):
        payload = self.client.get(
            reverse("hotspots:data"),
            {
                "mode": "nearby",
                "q": "Garden",
                "location_id": "hotspot:1",
                "radius": "500",
                "provider": "City Network",
            },
        ).json()
        self.assertEqual(payload["location"]["status"], "resolved")
        self.assertEqual(payload["location"]["origin"]["candidate_id"], "hotspot:1")
        self.assertEqual(payload["search"]["radius_m"], 500)
        self.assertEqual([row["id"] for row in payload["hotspots"]], [2])
        self.assertGreater(payload["hotspots"][0]["distance_m"], 0)

    def test_empty_radius_results_keep_the_resolved_map_center(self):
        page = self.nearby(radius="500", provider="No matching provider")
        self.assertEqual(page.context["map_data"], [])
        self.assertIsNotNone(page.context["search_origin"])
        self.assertContains(page, "No hotspots within 500 m")
        self.assertContains(page, 'id="hotspot-map"')
        self.assertNotContains(page, "We could not identify that place")

    @patch("hotspots.views.resolve_location")
    def test_geocoder_unavailability_is_not_a_zero_hotspot_claim(self, resolve):
        resolve.return_value = {
            "status": "unavailable",
            "origin": None,
            "locations": [],
            "message": "Location lookup timed out. Try again.",
            "source": {
                "name": "OpenStreetMap / Nominatim",
                "url": "https://www.openstreetmap.org/copyright",
            },
        }
        page = self.nearby(q="476 Fifth Avenue")
        self.assertContains(page, "Location lookup is unavailable")
        self.assertContains(page, "No nearby hotspot search has been completed")
        self.assertContains(page, "OpenStreetMap / Nominatim")
        self.assertNotContains(page, "No hotspots within")
        self.assertNotContains(page, "No hotspots match your search")
        response = self.client.get(
            reverse("hotspots:data"),
            {
                "mode": "nearby",
                "q": "476 Fifth Avenue",
            },
        )
        self.assertEqual(response.status_code, 503)
        payload = response.json()
        self.assertEqual(payload["location"]["status"], "unavailable")
        self.assertIsNone(payload["search"])
        self.assertFalse(payload["search_performed"])

    @patch("hotspots.views.resolve_location")
    def test_invalid_explicit_radius_does_not_expand_or_make_a_lookup(self, resolve):
        page = self.nearby(radius="20000")
        resolve.assert_not_called()
        self.assertEqual(page.context["location_result"]["status"], "invalid")
        self.assertContains(page, "Choose a search radius")
        self.assertIsNone(page.context["search_origin"])
        response = self.client.get(
            reverse("hotspots:data"),
            {
                "mode": "nearby",
                "q": "Library Garden",
                "radius": "20000",
            },
        )
        self.assertEqual(response.status_code, 400)
        self.assertFalse(response.json()["search_performed"])
        resolve.assert_not_called()

    @patch("hotspots.views.resolve_location")
    def test_throttled_api_returns_retry_after_without_claiming_a_search(self, resolve):
        resolve.return_value = {
            "status": "throttled",
            "origin": None,
            "locations": [],
            "message": "Location search is busy. Please try again shortly.",
            "retry_after": 2,
        }
        response = self.client.get(
            reverse("hotspots:data"),
            {
                "mode": "nearby",
                "q": "476 Fifth Avenue",
            },
        )
        self.assertEqual(response.status_code, 429)
        self.assertEqual(response["Retry-After"], "2")
        self.assertFalse(response.json()["search_performed"])

    @patch("hotspots.views.resolve_location")
    def test_street_only_search_asks_for_an_address_instead_of_using_midpoint(
        self, resolve
    ):
        resolve.return_value = {
            "status": "needs_address",
            "origin": None,
            "locations": [],
            "message": "Add a building number or name a landmark on this street.",
        }
        page = self.nearby(q="Broadway")
        self.assertContains(page, "Use a full street address")
        self.assertContains(page, "Add a building number")
        self.assertIsNone(page.context["search_origin"])
        self.assertNotContains(page, 'id="hotspot-map"')

    def test_keyword_search_remains_available_for_a_provider(self):
        page = self.client.get(
            reverse("hotspots:map"),
            {
                "mode": "keyword",
                "q": "City Network",
                "radius": "500",
            },
        )
        self.assertEqual({row["id"] for row in page.context["map_data"]}, {2, 3})
        self.assertIsNone(page.context["location_result"])
        self.assertNotIn("radius", page.context["filters"])

    def test_nearby_mode_does_not_reuse_a_previous_browser_location(self):
        page = self.nearby(radius="500", near="40.7000,-73.9000")
        self.assertNotIn("near", page.context["filters"])
        self.assertContains(page, "Search center · 500 m radius")
        self.assertNotContains(page, "Showing distances from your location")
