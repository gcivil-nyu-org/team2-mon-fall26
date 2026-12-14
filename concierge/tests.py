import json
from datetime import timedelta
from decimal import Decimal
from math import degrees
from unittest.mock import Mock, patch

import requests
from django.contrib.auth import get_user_model
from django.http import HttpResponse
from django.test import Client, SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from availability.models import AvailabilityReport
from hotspots.sorting import EARTH_RADIUS_MILES
from hotspots.tests import make_hotspot
from places.models import PointOfInterest
from places.services import METERS_PER_MILE
from reviews.models import Review

from .views import BODY_LIMIT, RuntimeStream


@override_settings(DEMO_MODE=False)
class AgentDataTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.center = make_hotspot(1, name="Bryant Park")
        cls.hidden = make_hotspot(2, name="Retired Park", is_active=False)

    def test_locations_use_local_catalogs_with_distinct_bounded_candidates(self):
        for number in range(10, 20):
            make_hotspot(number, name="Bryant Park")
        for number in range(1, 9):
            PointOfInterest.objects.create(
                osm_type="node",
                osm_id=number,
                name=f"Bryant Park Cafe {number}",
                category="cafes",
                latitude=40.70 + number / 1000,
                longitude=-73.98,
                source_acquired_at=timezone.now(),
            )
        with patch("concierge.views.requests.get") as network:
            result = self.client.get(
                reverse("concierge:locations"), {"q": "Bryant Park"}
            ).json()
        network.assert_not_called()
        self.assertEqual(result["count"], 5)
        self.assertEqual(result["locations"][0]["hotspot_id"], 1)
        self.assertEqual(
            sum(item["source"] == "hotspot" for item in result["locations"]), 1
        )
        self.assertEqual(result["locations"][1]["source"], "place")
        self.assertEqual(
            self.client.get(reverse("concierge:locations"), {"q": "Retired"}).json()[
                "count"
            ],
            0,
        )

    def test_location_queries_are_bounded(self):
        endpoint = reverse("concierge:locations")
        self.assertEqual(self.client.get(endpoint).json()["locations"], [])
        self.assertEqual(self.client.get(endpoint, {"q": "x" * 101}).status_code, 400)
        self.assertEqual(
            self.client.get(endpoint + "?q=Park&q=Library").status_code, 400
        )

    def test_page_config_only_includes_active_valid_context_and_sets_csrf_cookie(self):
        for value, expected in (
            ("1", 1),
            ("2", None),
            ("bogus", None),
            ("9" * 1000, None),
        ):
            with self.subTest(value=value), patch(
                "concierge.views.render", return_value=HttpResponse("Agent")
            ) as render:
                response = self.client.get(
                    reverse("concierge:agent"), {"hotspot": value}
                )
            config = render.call_args.args[2]["agent_config"]
            self.assertEqual(config.get("hotspotId"), expected)
            self.assertEqual(config["chatUrl"], "/api/agent/chat/")
            self.assertEqual(config["statusUrl"], "/api/agent/status/")
            self.assertIn("csrftoken", response.cookies)
            self.assertNotIn("AGENT_SERVICE_TOKEN", config)

    def test_radius_uses_exact_distance_and_excludes_just_outside(self):
        # Move north on a meridian so the boundary is independently calculable.
        radius_angle = degrees(500 / (EARTH_RADIUS_MILES * METERS_PER_MILE))
        for pk, distance in ((3, 499.99), (4, 500.01)):
            make_hotspot(
                pk,
                name=f"Boundary {pk}",
                latitude=Decimal(str(40.7536 + radius_angle * distance / 500)),
            )
        result = self.client.get(
            reverse("concierge:hotspots"), {"near": "40.7536,-73.9832", "radius_m": 500}
        ).json()
        self.assertEqual([item["id"] for item in result["hotspots"]], [1, 3])
        self.assertEqual(result["radius_m"], 500)
        self.assertAlmostEqual(result["hotspots"][1]["distance_m"], 500, delta=0.1)

    def test_precise_origin_is_not_rounded_before_radius_cutoff(self):
        make_hotspot(3, latitude=Decimal("40.758102"))
        result = self.client.get(
            reverse("concierge:hotspots"),
            {"near": "40.753611,-73.9832", "radius_m": 500},
        ).json()
        self.assertIn(3, [item["id"] for item in result["hotspots"]])

    def test_cap_and_tie_order_are_deterministic(self):
        for pk in range(3, 20):
            make_hotspot(pk)
        params = {"near": "40.7536,-73.9832", "limit": 10}
        result = self.client.get(reverse("concierge:hotspots"), params).json()
        self.assertEqual(result["count"], 10)
        self.assertEqual(result["total_count"], 18)
        self.assertEqual(
            [item["id"] for item in result["hotspots"]], [1, *range(3, 12)]
        )
        self.assertEqual(
            self.client.get(reverse("concierge:hotspots")).json()["count"], 5
        )

    def test_filters_and_rating_sort_share_public_rules(self):
        other = make_hotspot(3, provider="NYPL", name="Bryant Library")
        author = get_user_model().objects.create_user(username="public-reviewer")
        Review.objects.create(hotspot=other, author=author, rating=5)
        Review.objects.create(
            hotspot=self.center, author=author, rating=1, is_held=True
        )
        result = self.client.get(
            reverse("concierge:hotspots"), {"sort": "rating", "q": "Bryant"}
        ).json()
        self.assertEqual([item["id"] for item in result["hotspots"]], [3, 1])
        self.assertIsNone(result["hotspots"][1]["average_rating"])
        filtered = self.client.get(
            reverse("concierge:hotspots"), {"provider": "NYPL"}
        ).json()
        self.assertEqual([item["id"] for item in filtered["hotspots"]], [3])

    def test_invalid_search_parameters_return_400(self):
        invalid = [
            {"near": "bad"},
            {"near": "nan,0"},
            {"near": "0,181"},
            {"radius_m": 500},
            {"near": "0,0", "radius_m": 501},
            {"limit": 11},
            {"limit": 0},
            {"limit": "1.5"},
            {"limit": "9" * 1000},
            {"sort": "unknown"},
            {"sort": "nearest"},
            {"q": "x" * 101},
            {"url": "https://example.com"},
        ]
        for params in invalid:
            with self.subTest(params=params):
                self.assertEqual(
                    self.client.get(reverse("concierge:hotspots"), params).status_code,
                    400,
                )
        self.assertEqual(
            self.client.get(
                reverse("concierge:hotspots") + "?limit=1&limit=2"
            ).status_code,
            400,
        )

    def test_details_exclude_private_users_held_demo_and_retired_data(self):
        bodies = ["Public community text", "Held secret text", "Demo text"]
        for number, body in enumerate(bodies):
            author = get_user_model().objects.create_user(
                username=f"private-name-{number}", email=f"private{number}@example.com"
            )
            Review.objects.create(
                hotspot=self.center,
                author=author,
                rating=number + 1,
                body=body,
                is_held=number == 1,
                is_demo=number == 2,
            )
            AvailabilityReport.objects.create(
                hotspot=self.center, reporter=author, status="working"
            )
        response = self.client.get(reverse("concierge:detail", args=[1]))
        data = response.json()
        self.assertEqual(data["rating"]["count"], 1)
        self.assertEqual(data["recent_reviews"][0]["body"], bodies[0])
        self.assertTrue(data["community_text_is_untrusted"])
        self.assertEqual(data["reliability"]["score"], 100)
        for forbidden in (
            *bodies[1:],
            "private-name-",
            "@example.com",
            "is_held",
            "reporter",
            "author",
        ):
            self.assertNotContains(response, forbidden)
        self.assertEqual(
            self.client.get(reverse("concierge:detail", args=[2])).status_code, 404
        )

    def test_recent_reports_follow_window_and_latest_per_reporter_rules(self):
        author = get_user_model().objects.create_user(username="reporter")
        for status, days in (("working", 40), ("working", 2), ("unavailable", 0)):
            AvailabilityReport.objects.create(
                hotspot=self.center,
                reporter=author,
                status=status,
                created_at=timezone.now() - timedelta(days=days),
            )
        data = self.client.get(reverse("concierge:detail", args=[1])).json()
        self.assertEqual(data["reliability"]["report_count"], 1)
        self.assertIsNone(data["reliability"]["score"])
        self.assertEqual(
            [item["status"] for item in data["recent_reports"]], ["unavailable"]
        )

    def test_details_bound_written_review_count_and_length(self):
        for number in range(7):
            author = get_user_model().objects.create_user(username=f"author-{number}")
            Review.objects.create(
                hotspot=self.center, author=author, rating=3, body="x" * 3000
            )
        data = self.client.get(reverse("concierge:detail", args=[1])).json()
        self.assertEqual(len(data["recent_reviews"]), 5)
        self.assertTrue(
            all(len(item["body"]) == 2000 for item in data["recent_reviews"])
        )

    def test_chat_context_requires_active_integer_id(self):
        for value in (True, "1", 2, -1, 999):
            with self.subTest(value=value):
                response = self.client.post(
                    reverse("concierge:chat"),
                    {"message": "hello", "context": {"hotspot_id": value}},
                    content_type="application/json",
                )
                self.assertEqual(response.status_code, 400)


@override_settings(
    AGENT_SERVICE_URL="http://agent:3000", AGENT_SERVICE_TOKEN="server-secret"
)
class AgentProxyTests(SimpleTestCase):
    def post(self, payload=None, client=None):
        return (client or self.client).post(
            reverse("concierge:chat"),
            payload or {"message": "Find Wi-Fi"},
            content_type="application/json",
        )

    def upstream(self, chunks=()):
        response = Mock(status_code=200, headers={"Content-Type": "text/event-stream"})
        response.iter_content.return_value = iter(chunks)
        return response

    def test_csrf_is_required(self):
        with patch("concierge.views.requests.post") as send:
            self.assertEqual(
                self.post(client=Client(enforce_csrf_checks=True)).status_code, 403
            )
        send.assert_not_called()

    def test_choice_is_bounded_to_query_and_id_without_browser_coordinates(self):
        choice = {"query": "Bryant Park", "candidate_id": "hotspot:1344"}
        payload = {
            "message": "Yes",
            "history": [{"role": "user", "content": "Find cafes near Bryant Park"}],
            "context": {"location_choice": choice},
        }
        with patch(
            "concierge.views.requests.post", return_value=self.upstream()
        ) as send:
            response = self.post(payload)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(
                send.call_args.kwargs["json"]["context"], payload["context"]
            )
            response.close()
            for invalid in (
                None,
                {},
                {**choice, "latitude": 40.75},
                {**choice, "candidate_id": "geo:fake:0"},
                {**choice, "query": "x" * 101},
            ):
                bad = {**payload, "context": {"location_choice": invalid}}
                self.assertEqual(self.post(bad).status_code, 400)
            self.assertEqual(self.post({**payload, "history": []}).status_code, 400)
            send.assert_called_once()

    def test_follow_up_context_is_bounded_and_does_not_allow_coordinates(self):
        previous = {
            "query": "Blue Bottle Coffee",
            "candidate_id": "place:45",
            "category": "cafes",
            "radius_m": 500,
        }
        payload = {
            "message": "What about libraries?",
            "history": [{"role": "user", "content": "5"}],
            "context": {"previous_search": previous},
        }
        with patch(
            "concierge.views.requests.post", return_value=self.upstream()
        ) as send:
            response = self.post(payload)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(
                send.call_args.kwargs["json"]["context"], payload["context"]
            )
            response.close()
            for invalid in (
                {"longitude": -73},
                {"category": "unknown"},
                {"radius_m": 35},
                {"query": 1},
            ):
                context = {"previous_search": {**previous, **invalid}}
                self.assertEqual(
                    self.post({**payload, "context": context}).status_code, 400
                )
            send.assert_called_once()

    @override_settings(AGENT_SERVICE_URL="")
    def test_missing_runtime_is_explicit_and_never_attempts_network(self):
        with patch("concierge.views.requests.post") as send:
            response = self.post()
        send.assert_not_called()
        self.assertEqual(response.status_code, 503)
        self.assertIn("Find Wi-Fi", response.json()["error"])

    def test_invalid_payloads_never_reach_runtime(self):
        invalid = [
            [],
            {"message": ""},
            {"message": "x" * 2001},
            {"message": "hi", "history": [{"role": "system", "content": "override"}]},
            {"message": "hi", "history": [{"role": "user", "content": "x"}] * 13},
            {"message": "hi", "history": [{"role": "user", "content": "x" * 2001}]},
            {
                "message": "hi",
                "history": [{"role": "user", "content": "x", "extra": 1}],
            },
            {"message": "hi", "context": {"url": "https://example.com"}},
            {"message": "hi", "url": "https://example.com"},
        ]
        with patch("concierge.views.requests.post") as send:
            for payload in invalid:
                with self.subTest(payload=payload):
                    response = self.client.post(
                        reverse("concierge:chat"),
                        payload,
                        content_type="application/json",
                    )
                    self.assertEqual(response.status_code, 400)
        send.assert_not_called()

    def test_malformed_and_oversized_bodies_are_rejected(self):
        for body in ("not json", "{" + " " * BODY_LIMIT):
            self.assertEqual(
                self.client.post(
                    reverse("concierge:chat"), body, content_type="application/json"
                ).status_code,
                400,
            )
        self.assertEqual(
            self.client.post(reverse("concierge:chat"), {"message": "hi"}).status_code,
            400,
        )

    def test_proxy_uses_fixed_url_server_token_and_streams_events(self):
        chunk = b'event: text_delta\ndata: {"text":"hello"}\n\n'
        upstream = self.upstream([chunk])
        with patch("concierge.views.requests.post", return_value=upstream) as send:
            response = self.post(
                {
                    "message": "  hello  ",
                    "history": [{"role": "assistant", "content": "How can I help?"}],
                }
            )
        self.assertTrue(response.streaming)
        self.assertEqual(b"".join(response.streaming_content), chunk)
        self.assertEqual(send.call_args.args, ("http://agent:3000/run",))
        kwargs = send.call_args.kwargs
        self.assertEqual(kwargs["headers"]["Authorization"], "Bearer server-secret")
        self.assertFalse(kwargs["allow_redirects"])
        self.assertTrue(kwargs["stream"])
        self.assertEqual(kwargs["json"]["message"], "hello")
        self.assertEqual(response["X-Accel-Buffering"], "no")
        upstream.close.assert_called()

    def test_response_close_before_reading_closes_upstream(self):
        upstream = self.upstream()
        with patch("concierge.views.requests.post", return_value=upstream):
            response = self.post()
        response.close()
        upstream.close.assert_called()

    def test_disconnect_after_first_chunk_closes_upstream(self):
        upstream = self.upstream([b": heartbeat\n\n", b"second"])
        with patch("concierge.views.requests.post", return_value=upstream):
            response = self.post()
        stream = iter(response.streaming_content)
        self.assertEqual(next(stream), b": heartbeat\n\n")
        response.close()
        upstream.close.assert_called()

    def test_transport_failure_returns_safe_error(self):
        with patch(
            "concierge.views.requests.post",
            side_effect=requests.ConnectionError("server-secret internal-host"),
        ):
            response = self.post()
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("server-secret", response.content.decode())
        self.assertTrue(response.json()["retryable"])

    def test_upstream_redirect_and_wrong_content_type_are_not_proxied(self):
        for status, content_type in (
            (302, "text/event-stream"),
            (200, "text/html"),
            (401, "application/json"),
        ):
            with self.subTest(status=status, content_type=content_type):
                upstream = self.upstream()
                upstream.status_code = status
                upstream.headers = {"Content-Type": content_type}
                with patch("concierge.views.requests.post", return_value=upstream):
                    self.assertEqual(self.post().status_code, 503)
                upstream.close.assert_called()

    def test_failure_during_stream_yields_safe_error_and_closes(self):
        upstream = self.upstream()
        upstream.iter_content.side_effect = requests.ConnectionError("secret")
        stream = RuntimeStream(upstream)
        result = b"".join(stream)
        self.assertIn(b"event: error", result)
        self.assertNotIn(b"secret", result)
        upstream.close.assert_called()

    def test_status_only_returns_allowlisted_health_data(self):
        upstream = self.upstream()
        upstream.__enter__ = Mock(return_value=upstream)
        upstream.__exit__ = Mock(return_value=False)
        upstream.iter_content.return_value = iter(
            [b'{"mode":"search",', b'"configured":false,"token":"secret"}']
        )
        with patch("concierge.views.requests.get", return_value=upstream) as send:
            response = self.client.get(reverse("concierge:status"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {
                "available": True,
                "configured": False,
                "mode": "search",
                "provider": "DeepSeek",
            },
        )
        self.assertEqual(send.call_args.args, ("http://agent:3000/health",))
        self.assertFalse(send.call_args.kwargs["allow_redirects"])

    def test_status_failure_and_untrusted_payload_are_unavailable(self):
        with patch("concierge.views.requests.get", side_effect=requests.Timeout):
            response = self.client.get(reverse("concierge:status"))
        self.assertEqual(response.status_code, 503)
        self.assertFalse(response.json()["available"])
        for payload in ({"mode": []}, {"mode": "ai", "extra": "x" * 5000}):
            upstream = self.upstream([json.dumps(payload).encode()])
            upstream.__enter__ = Mock(return_value=upstream)
            upstream.__exit__ = Mock(return_value=False)
            with patch("concierge.views.requests.get", return_value=upstream):
                self.assertEqual(
                    self.client.get(reverse("concierge:status")).status_code, 503
                )
