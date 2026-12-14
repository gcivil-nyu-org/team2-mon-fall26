import json
import threading
from datetime import timedelta
from email.utils import format_datetime
from unittest.mock import MagicMock, patch

import requests
from django.db import close_old_connections
from django.test import TestCase, TransactionTestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from places.models import PointOfInterest

from .geocoding import MAX_RESPONSE_BYTES, get_candidate, resolve_location
from .models import GeocodeCache, GeocoderThrottle
from .tests import make_hotspot


def provider_row(name="Empire State Building", **overrides):
    return {
        "name": name,
        "display_name": f"{name}, 20 West 34th Street, Manhattan, New York",
        "lat": "40.7484",
        "lon": "-73.9857",
        "osm_type": "way",
        "osm_id": 1234,
        "category": "tourism",
        "type": "attraction",
        "addresstype": "tourism",
        **overrides,
    }


def provider_response(rows=None, status=200, raw=None, headers=None):
    response = MagicMock(status_code=status, headers=headers or {})
    response.__enter__.return_value = response
    payload = (
        raw
        if raw is not None
        else json.dumps(rows if rows is not None else [provider_row()]).encode()
    )
    response.iter_content.return_value = [payload[:13], payload[13:]]
    return response


@override_settings(
    GEOCODING_ENABLED=True,
    GEOCODING_URL="https://nominatim.openstreetmap.org/search",
    GEOCODING_USER_AGENT="ConnectNYC tests (https://github.com/gcivil-nyu-org/team2-mon-fall26)",
    GEOCODING_TIMEOUT=5,
)
class GeocodingTests(TestCase):
    def test_intersections_use_both_streets_and_validate_the_borough(self):
        query = "Fifth Avenue and 42nd Street"
        with patch("hotspots.geocoding.requests.get") as network:
            result = resolve_location(query)
            self.assertEqual(result["status"], "ambiguous")
            self.assertIsNone(result["origin"])
            self.assertEqual(
                [item["label"] for item in result["locations"]],
                [query + ", Manhattan", query + ", Brooklyn"],
            )
            manhattan, brooklyn = result["locations"]
            choice = manhattan["candidate_id"]
            self.assertEqual(resolve_location(query, choice)["origin"], manhattan)
            self.assertEqual(get_candidate(choice)["source"], "intersection")
            self.assertIsNone(
                get_candidate(choice, "5th Ave and 42nd Street, Brooklyn")
            )
            self.assertIsNone(get_candidate(choice, "5th Ave and W 41st St"))
            self.assertIsNone(get_candidate("crossing:0000000000000000"))
            self.assertEqual(
                resolve_location("W 42nd St & 5th Ave")["origin"]["candidate_id"],
                choice,
            )
            self.assertEqual(
                resolve_location(query + " in Brooklyn")["origin"], brooklyn
            )
            selected = self.client.get(
                reverse("concierge:hotspots"), {"location_id": choice, "radius_m": 500}
            )
            self.assertEqual(selected.status_code, 200)
            self.assertEqual(selected.json()["radius_m"], 500)
        network.assert_not_called()

    def test_library_system_shows_branches_and_rechecks_the_selected_id(self):
        def library(
            number, name, address, local_name="", operator="New York Public Library"
        ):
            return PointOfInterest.objects.create(
                osm_type="way",
                osm_id=number,
                category="libraries",
                name=name,
                operator=operator,
                local_name=local_name,
                address=address,
                latitude=40.75 + number / 1000,
                longitude=-73.98,
                source_acquired_at=timezone.now(),
            )

        island = library(
            1, "New York Public Library", "320 City Island Avenue, Bronx, 10464"
        )
        main = library(
            2,
            "Stephen A. Schwarzman Building",
            "476 5th Avenue, New York, 10018",
            "New York Public Library",
        )
        other = library(
            3, "Other Library", "12 Main St", operator="Queens Public Library"
        )
        with patch("hotspots.geocoding.requests.get") as network:
            for query in (
                "New York Public Library",
                "the New York Public Library",
                "NYPL",
            ):
                result = resolve_location(query)
                self.assertEqual(result["status"], "ambiguous")
                self.assertIsNone(result["origin"])
                self.assertEqual(
                    [item["id"] for item in result["locations"]],
                    [main.source_id, island.source_id],
                )
                chosen = resolve_location(query, f"place:{main.pk}")
                self.assertEqual(chosen["origin"]["id"], main.source_id)
                self.assertIsNone(get_candidate(f"place:{other.pk}", query))
            self.assertEqual(
                resolve_location("476 Fifth Avenue, NY 10018")["origin"]["id"],
                main.source_id,
            )
        network.assert_not_called()

    @override_settings(GEOCODING_ENABLED=False)
    def test_city_qualifiers_use_local_names_without_ignoring_the_borough(self):
        park = make_hotspot()
        for query in ("Bryant Park, New York, NY", "Bryant Park, Manhattan, NYC"):
            result = resolve_location(query)
            self.assertEqual(result["status"], "resolved")
            self.assertEqual(result["origin"]["hotspot_id"], park.pk)
            self.assertEqual(
                get_candidate(f"hotspot:{park.pk}", query), result["origin"]
            )
        self.assertFalse(resolve_location("Bryant Park, Queens")["locations"])
        self.assertIsNone(get_candidate(f"hotspot:{park.pk}", "Bryant Park, Queens"))

    def test_numbered_address_finds_local_library_without_guessing_a_branch(self):
        library = PointOfInterest.objects.create(
            osm_type="way",
            osm_id=265302076,
            name="Stephen A. Schwarzman Building",
            address="476 5th Avenue, New York, 10018",
            category="libraries",
            latitude=40.753218,
            longitude=-73.982245,
            source_acquired_at=timezone.now(),
        )
        query = "476 Fifth Avenue, New York, NY 10018"
        with patch("hotspots.geocoding.requests.get") as network:
            result = resolve_location(query)
            self.assertEqual(result["status"], "resolved")
            choice = result["origin"]["candidate_id"]
            self.assertEqual(choice, f"place:{library.pk}")
            self.assertEqual(get_candidate(choice, query), result["origin"])
            self.assertIsNone(get_candidate(choice, "476 Fifth Avenue, NY 10464"))
            self.assertIsNone(get_candidate(choice, "477 Fifth Avenue"))
            self.assertIsNone(get_candidate(choice, "476 Fifth Street"))
            PointOfInterest.objects.create(
                osm_type="node",
                osm_id=2,
                name="Library Cafe",
                category="cafes",
                address=library.address,
                latitude=40.7531,
                longitude=-73.9822,
                source_acquired_at=timezone.now(),
            )
            self.assertEqual(resolve_location("476 5th Ave.")["status"], "ambiguous")
            self.assertEqual(
                resolve_location(query, choice)["origin"], result["origin"]
            )
        network.assert_not_called()

    def test_qualified_park_name_checks_every_part_of_the_label(self):
        row = provider_row(
            "Bryant Park",
            display_name="Bryant Park, Manhattan, New York, 10018, United States",
        )
        with patch(
            "hotspots.geocoding.requests.get",
            side_effect=lambda *a, **kw: provider_response([row]),
        ):
            query = "Bryant Park, Manhattan, New York"
            self.assertEqual(resolve_location(query)["status"], "resolved")
            self.assertEqual(resolve_location(query)["status"], "resolved")
            GeocoderThrottle.objects.all().delete()
            mismatch = resolve_location("Bryant Park, Queens")
            self.assertEqual(mismatch["status"], "ambiguous")
            self.assertIsNone(mismatch["origin"])

    def test_several_park_access_points_can_use_the_actual_park(self):
        make_hotspot(1)
        make_hotspot(2, latitude=40.754)
        row = provider_row(
            "Bryant Park",
            category="leisure",
            type="park",
            lat="40.7535",
            lon="-73.9836",
        )
        with patch(
            "hotspots.geocoding.requests.get", return_value=provider_response([row])
        ) as fetch:
            result = resolve_location("Bryant Park")
            self.assertEqual(result["origin"]["source"], "geocoder")
            self.assertEqual(result["origin"]["latitude"], 40.7535)
            self.assertTrue(resolve_location("Bryant Park")["cached"])
            self.assertEqual(fetch.call_count, 1)
        with self.settings(GEOCODING_ENABLED=False):
            self.assertEqual(resolve_location("Bryant Park")["status"], "ambiguous")

    def test_local_exact_name_and_provider_keywords_do_not_call_geocoder(self):
        hotspot = make_hotspot(provider="City Provider")
        with patch("hotspots.geocoding.requests.get") as fetch:
            resolved = resolve_location("Bryant Park")
            self.assertEqual(resolved["status"], "resolved")
            self.assertEqual(
                resolved["origin"]["candidate_id"], f"hotspot:{hotspot.pk}"
            )
            self.assertEqual(resolve_location("City Provider")["status"], "keyword")
            self.assertEqual(resolve_location("wifi")["status"], "keyword")
            self.assertEqual(resolve_location("   ")["status"], "empty")
        fetch.assert_not_called()

    def test_external_origin_is_real_bounded_and_identifies_provider(self):
        with patch(
            "hotspots.geocoding.requests.get", return_value=provider_response()
        ) as fetch:
            result = resolve_location("Empire State Building")
        self.assertEqual(result["status"], "resolved")
        self.assertEqual(result["origin"]["latitude"], 40.7484)
        self.assertEqual(result["origin"]["source"], "geocoder")
        self.assertEqual(
            get_candidate(result["origin"]["candidate_id"]), result["origin"]
        )
        options = fetch.call_args.kwargs
        self.assertFalse(options["allow_redirects"])
        self.assertEqual(options["timeout"], (3, 5))
        self.assertIn("ConnectNYC", options["headers"]["User-Agent"])
        self.assertEqual(
            options["params"]["viewbox"], "-74.2591,40.9176,-73.7002,40.4774"
        )
        self.assertEqual(options["params"]["bounded"], 1)
        self.assertEqual(options["params"]["limit"], 5)

    def test_positive_cache_is_shared_case_insensitively_for_seven_days(self):
        with patch(
            "hotspots.geocoding.requests.get", return_value=provider_response()
        ) as fetch:
            first = resolve_location("Empire State Building")
            second = resolve_location("  empire state building  ")
        self.assertEqual(fetch.call_count, 1)
        self.assertTrue(second["cached"])
        self.assertEqual(
            second["origin"]["candidate_id"], first["origin"]["candidate_id"]
        )
        remaining = GeocodeCache.objects.get().expires_at - timezone.now()
        self.assertAlmostEqual(
            remaining.total_seconds(), timedelta(days=7).total_seconds(), delta=3
        )

    def test_empty_results_are_cached_for_five_minutes(self):
        with patch(
            "hotspots.geocoding.requests.get", return_value=provider_response([])
        ) as fetch:
            first = resolve_location("Missing Place")
            second = resolve_location("Missing Place")
        self.assertEqual(first["status"], "not_found")
        self.assertTrue(second["cached"])
        self.assertEqual(fetch.call_count, 1)
        self.assertAlmostEqual(
            (GeocodeCache.objects.get().expires_at - timezone.now()).total_seconds(),
            300,
            delta=3,
        )

    def test_expired_cache_selection_is_rejected_and_search_can_refresh(self):
        with patch("hotspots.geocoding.requests.get", return_value=provider_response()):
            first = resolve_location("Empire State Building")
        GeocodeCache.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
        GeocoderThrottle.objects.update(
            next_request_at=timezone.now() - timedelta(seconds=1)
        )
        self.assertIsNone(get_candidate(first["origin"]["candidate_id"]))
        with patch(
            "hotspots.geocoding.requests.get", return_value=provider_response()
        ) as fetch:
            self.assertEqual(
                resolve_location("Empire State Building")["status"], "resolved"
            )
        self.assertEqual(fetch.call_count, 1)

    def test_ambiguous_names_require_a_verified_matching_choice(self):
        rows = [
            provider_row("Cafe Union"),
            provider_row("Cafe Union", lat="40.75", osm_id=5678),
        ]
        with patch(
            "hotspots.geocoding.requests.get", return_value=provider_response(rows)
        ) as fetch:
            ambiguous = resolve_location("Cafe Union")
            self.assertEqual(ambiguous["status"], "ambiguous")
            self.assertIsNone(ambiguous["origin"])
            candidate = ambiguous["locations"][1]
            chosen = resolve_location("Cafe Union", candidate["candidate_id"])
            self.assertEqual(chosen["origin"], candidate)
            self.assertEqual(chosen["status"], "resolved")
            self.assertEqual(
                resolve_location("Other cafe", candidate["candidate_id"])["status"],
                "ambiguous",
            )
        self.assertEqual(fetch.call_count, 1)
        self.assertIsNone(get_candidate("geo:invented:0"))

    def test_unmatched_single_address_requires_confirmation(self):
        with patch(
            "hotspots.geocoding.requests.get",
            return_value=provider_response(
                [
                    provider_row(
                        "350", category="building", address={"house_number": "350"}
                    )
                ]
            ),
        ):
            result = resolve_location("350 Fifth Avenue")
        self.assertEqual(result["status"], "ambiguous")
        selected = resolve_location(
            "350 Fifth Avenue", result["locations"][0]["candidate_id"]
        )
        self.assertEqual(selected["status"], "resolved")

    def test_broad_street_or_area_is_not_a_selectable_midpoint(self):
        for changes in (
            {"category": "highway", "type": "primary", "addresstype": "road"},
            {
                "category": "boundary",
                "type": "administrative",
                "addresstype": "borough",
            },
        ):
            GeocodeCache.objects.all().delete()
            GeocoderThrottle.objects.all().delete()
            with patch(
                "hotspots.geocoding.requests.get",
                return_value=provider_response([provider_row("Broadway", **changes)]),
            ) as fetch:
                result = resolve_location("Broadway")
                self.assertEqual(result["status"], "needs_address")
                self.assertEqual(result["locations"], [])
                self.assertIsNone(result["origin"])
                self.assertEqual(
                    resolve_location("Broadway")["status"], "needs_address"
                )
            self.assertEqual(fetch.call_count, 1)

    def test_outside_nyc_and_invalid_coordinates_are_never_candidates(self):
        rows = [
            provider_row(lat="51.5", lon="-0.12"),
            provider_row(lat="nan"),
            provider_row(lat="not-a-number"),
        ]
        with patch(
            "hotspots.geocoding.requests.get", return_value=provider_response(rows)
        ):
            result = resolve_location("Empire State Building")
        self.assertEqual(result["status"], "not_found")
        self.assertEqual(result["locations"], [])

    def test_timeout_is_safe_and_applies_global_failure_cooldown(self):
        with patch(
            "hotspots.geocoding.requests.get",
            side_effect=requests.Timeout("private detail"),
        ) as fetch:
            result = resolve_location("Empire State Building")
            next_result = resolve_location("Another Place")
        self.assertEqual(result["status"], "unavailable")
        self.assertNotIn("private detail", result["message"])
        self.assertEqual(next_result["status"], "throttled")
        self.assertGreaterEqual(next_result["retry_after"], 29)
        self.assertEqual(fetch.call_count, 1)
        self.assertFalse(GeocodeCache.objects.exists())

    def test_provider_requests_are_spaced_but_cache_hits_are_immediate(self):
        with patch(
            "hotspots.geocoding.requests.get", return_value=provider_response()
        ) as fetch:
            resolve_location("Empire State Building")
            self.assertEqual(
                resolve_location("Empire State Building")["status"], "resolved"
            )
            self.assertEqual(resolve_location("Another Place")["status"], "throttled")
        self.assertEqual(fetch.call_count, 1)
        remaining = GeocoderThrottle.objects.get().next_request_at - timezone.now()
        self.assertGreater(remaining.total_seconds(), 0.9)

    def test_retry_after_seconds_and_date_are_not_shortened(self):
        for retry_after in (
            "3600",
            format_datetime(timezone.now() + timedelta(hours=2)),
        ):
            GeocoderThrottle.objects.all().delete()
            with patch(
                "hotspots.geocoding.requests.get",
                return_value=provider_response(
                    status=429, headers={"Retry-After": retry_after}
                ),
            ):
                self.assertEqual(
                    resolve_location("Empire State Building")["status"], "unavailable"
                )
            self.assertGreater(
                (
                    GeocoderThrottle.objects.get().next_request_at - timezone.now()
                ).total_seconds(),
                3598,
            )

    def test_large_invalid_redirected_and_slow_responses_are_bounded(self):
        for response in (
            provider_response(raw=b"x" * (MAX_RESPONSE_BYTES + 1)),
            provider_response(raw=b"not json"),
            provider_response(status=302),
        ):
            GeocoderThrottle.objects.all().delete()
            with patch("hotspots.geocoding.requests.get", return_value=response):
                self.assertEqual(
                    resolve_location("Empire State Building")["status"], "unavailable"
                )
        GeocoderThrottle.objects.all().delete()
        with patch(
            "hotspots.geocoding.requests.get", return_value=provider_response()
        ), patch("hotspots.geocoding.time.monotonic", side_effect=[0, 6]):
            self.assertEqual(
                resolve_location("Empire State Building")["status"], "unavailable"
            )

    def test_disabled_invalid_provider_and_long_input_never_call_network(self):
        with patch("hotspots.geocoding.requests.get") as fetch:
            with override_settings(GEOCODING_ENABLED=False):
                self.assertEqual(
                    resolve_location("Empire State Building")["status"], "unavailable"
                )
            with override_settings(GEOCODING_URL="http://untrusted.example/search"):
                self.assertEqual(
                    resolve_location("Empire State Building")["status"], "unavailable"
                )
            with self.assertRaises(ValueError):
                resolve_location("x" * 101)
        fetch.assert_not_called()

    def test_agent_location_endpoint_exposes_failures_without_empty_success(self):
        endpoint = reverse("concierge:locations")
        with patch("hotspots.geocoding.requests.get", side_effect=requests.Timeout):
            unavailable = self.client.get(endpoint, {"q": "Empire State Building"})
            throttled = self.client.get(endpoint, {"q": "Another Place"})
        self.assertEqual(unavailable.status_code, 503)
        self.assertEqual(unavailable.json()["resolution"]["status"], "unavailable")
        self.assertEqual(throttled.status_code, 429)
        self.assertGreaterEqual(int(throttled["Retry-After"]), 29)

    def test_map_api_exposes_failures_without_empty_success(self):
        endpoint = reverse("hotspots:data")
        with patch("hotspots.geocoding.requests.get", side_effect=requests.Timeout):
            unavailable = self.client.get(
                endpoint, {"mode": "nearby", "q": "Empire State Building"}
            )
            throttled = self.client.get(
                endpoint, {"mode": "nearby", "q": "Another Place"}
            )
        self.assertEqual(unavailable.status_code, 503)
        self.assertEqual(unavailable.json()["location"]["status"], "unavailable")
        self.assertEqual(throttled.status_code, 429)
        self.assertGreaterEqual(int(throttled["Retry-After"]), 29)


@override_settings(
    GEOCODING_ENABLED=True, GEOCODING_URL="https://nominatim.openstreetmap.org/search"
)
class GeocoderConcurrencyTests(TransactionTestCase):
    def test_other_worker_returns_throttled_without_waiting_for_provider(self):
        entered, release = threading.Event(), threading.Event()
        worker_result = []

        def network(*_args, **_kwargs):
            entered.set()
            if not release.wait(5):
                raise requests.Timeout("Test worker was not released.")
            return provider_response()

        def worker():
            close_old_connections()
            try:
                worker_result.append(resolve_location("Empire State Building"))
            except Exception as error:
                worker_result.append(error)
            finally:
                close_old_connections()

        with patch("hotspots.geocoding.requests.get", side_effect=network) as fetch:
            thread = threading.Thread(target=worker)
            thread.start()
            try:
                self.assertTrue(entered.wait(3))
                result = resolve_location("Other Landmark")
                self.assertEqual(result["status"], "throttled")
            finally:
                release.set()
                thread.join(timeout=5)
        self.assertFalse(thread.is_alive())
        self.assertEqual(fetch.call_count, 1)
        self.assertEqual(worker_result[0]["status"], "resolved")
