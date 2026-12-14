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
