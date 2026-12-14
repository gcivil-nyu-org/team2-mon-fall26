import json
from datetime import datetime, timezone
from io import StringIO
from math import degrees
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import IntegrityError
from django.test import TestCase
from django.urls import reverse

from hotspots.sorting import EARTH_RADIUS_MILES
from hotspots.tests import make_hotspot

from .models import PointOfInterest
from .services import METERS_PER_MILE

ACQUIRED_AT = datetime(2026, 12, 7, 15, 30, tzinfo=timezone.utc)


def make_place(osm_id=1, **overrides):
    fields = {
        "osm_type": "node",
        "name": f"Cafe {osm_id}",
        "category": "cafes",
        "latitude": 40.7536,
        "longitude": -73.9832,
        "source_acquired_at": ACQUIRED_AT,
    }
    fields.update(overrides)
    return PointOfInterest.objects.create(osm_id=osm_id, **fields)


def element(osm_id=1, **overrides):
    fields = {
        "type": "node",
        "id": osm_id,
        "lat": 40.7536,
        "lon": -73.9832,
        "tags": {"amenity": "cafe", "name": f"Cafe {osm_id}"},
    }
    fields.update(overrides)
    return fields


class NearbyPlacesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.hotspot = make_hotspot()

    def nearby(self, **query):
        return self.client.get(
            reverse("places:nearby", kwargs={"pk": self.hotspot.pk}), query
        )

    def test_public_results_have_distances_identity_and_source(self):
        farther = make_place(2, latitude=40.7556)
        nearest = make_place(
            1,
            address="10 Main Street",
            website="https://example.org/",
            opening_hours="Mo-Fr 09:00-17:00",
        )
        response = self.nearby()
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["hotspot"]["id"], self.hotspot.pk)
        self.assertEqual(data["radius_m"], 500)
        self.assertEqual(data["category"], "all")
        self.assertEqual(data["count"], 2)
        self.assertEqual(data["total_count"], 2)
        self.assertTrue(data["has_data"])
        self.assertEqual(data["source"]["name"], "OpenStreetMap")
        self.assertEqual(data["source"]["acquired_at"], ACQUIRED_AT.isoformat())
        self.assertEqual(
            [place["id"] for place in data["places"]],
            [nearest.source_id, farther.source_id],
        )
        self.assertEqual(data["places"][0]["distance_m"], 0)
        self.assertAlmostEqual(data["places"][1]["distance_m"], 222, delta=1)
        self.assertEqual(data["places"][0]["website"], "https://example.org/")
        self.assertEqual(data["places"][0]["address"], "10 Main Street")
        self.assertEqual(data["places"][0]["opening_hours"], "Mo-Fr 09:00-17:00")
        self.assertEqual(data["places"][0]["category_label"], "Cafes")
        self.assertEqual(
            data["places"][0]["osm_url"], "https://www.openstreetmap.org/node/1"
        )

    def test_exact_distance_removes_bounding_box_corners_and_outside_edge(self):
        make_place(1, latitude=40.7576, longitude=-73.9792)
        edge = degrees(499.9 / (EARTH_RADIUS_MILES * METERS_PER_MILE))
        outside = degrees(500.1 / (EARTH_RADIUS_MILES * METERS_PER_MILE))
        inside = make_place(2, latitude=float(self.hotspot.latitude) + edge)
        make_place(3, latitude=float(self.hotspot.latitude) + outside)
        make_place(4, latitude=41.7536)
        self.assertEqual(
            [place["id"] for place in self.nearby().json()["places"]],
            [inside.source_id],
        )

    def test_category_and_radius_combine(self):
        make_place(1)
        library = make_place(2, category="libraries", latitude=40.7596)
        make_place(3, category="bookstores")
        make_place(4, category="arts")
        self.assertEqual(self.nearby(category="libraries").json()["count"], 0)
        data = self.nearby(category="libraries", radius="1000").json()
        self.assertEqual([place["id"] for place in data["places"]], [library.source_id])
        self.assertEqual(self.nearby(radius="2000").json()["count"], 4)

    def test_empty_catalog_differs_from_no_matches(self):
        data = self.nearby().json()
        self.assertEqual(data["places"], [])
        self.assertFalse(data["has_data"])
        self.assertIsNone(data["source"]["acquired_at"])
        make_place(latitude=41.7536)
        data = self.nearby().json()
        self.assertTrue(data["has_data"])
        self.assertEqual(data["total_count"], 0)

    def test_extended_radii_keep_exact_boundaries_and_category_filter(self):
        for index, meters in enumerate((4999, 5001, 9999, 10001), start=1):
            make_place(
                index,
                category="libraries",
                latitude=float(self.hotspot.latitude)
                + degrees(meters / (EARTH_RADIUS_MILES * METERS_PER_MILE)),
                longitude=float(self.hotspot.longitude),
            )
        make_place(5, category="cafes")
        for radius, expected in (
            ("5000", ["node/1"]),
            ("10000", ["node/1", "node/2", "node/3"]),
        ):
            with self.subTest(radius=radius):
                response = self.nearby(category="libraries", radius=radius)
                self.assertEqual(response.status_code, 200)
                data = response.json()
                self.assertEqual(data["radius_m"], int(radius))
                self.assertEqual([place["id"] for place in data["places"]], expected)

    def test_invalid_queries_and_non_get_are_rejected(self):
        for query in (
            {"radius": "-500"},
            {"radius": "501"},
            {"radius": "500.0"},
            {"radius": ""},
            {"radius": "NaN"},
            {"radius": "10001"},
            {"category": "cafe"},
            {"category": ""},
        ):
            with self.subTest(query=query):
                self.assertEqual(self.nearby(**query).status_code, 400)
        url = reverse("places:nearby", kwargs={"pk": self.hotspot.pk})
        self.assertEqual(self.client.post(url).status_code, 405)

    def test_missing_and_retired_hotspots_return_404(self):
        self.assertEqual(
            self.client.get("/api/hotspots/987654/places/").status_code, 404
        )
        self.hotspot.is_active = False
        self.hotspot.save(update_fields=["is_active"])
        self.assertEqual(self.nearby().status_code, 404)

    def test_result_limit_preserves_total_and_nearest_order(self):
        PointOfInterest.objects.bulk_create(
            [
                PointOfInterest(
                    osm_type="node",
                    osm_id=index,
                    name=f"Cafe {index}",
                    category="cafes",
                    latitude=40.7536 + index * 0.00001,
                    longitude=-73.9832,
                    source_acquired_at=ACQUIRED_AT,
                )
                for index in range(1, 102)
            ]
        )
        data = self.nearby().json()
        self.assertEqual(data["count"], 100)
        self.assertEqual(data["total_count"], 101)
        self.assertEqual(data["places"][0]["id"], "node/1")
        self.assertEqual(data["places"][-1]["id"], "node/100")

    def test_bounds_cross_date_line_in_both_directions(self):
        for origin, destination in ((179.999, -179.999), (-179.999, 179.999)):
            with self.subTest(origin=origin):
                self.hotspot.latitude, self.hotspot.longitude = 0, origin
                self.hotspot.save(update_fields=["latitude", "longitude"])
                PointOfInterest.objects.all().delete()
                make_place(latitude=0, longitude=destination)
                self.assertEqual(self.nearby().json()["count"], 1)

    def test_bounds_cover_all_longitudes_near_a_pole(self):
        self.hotspot.latitude, self.hotspot.longitude = 89.999, 0
        self.hotspot.save(update_fields=["latitude", "longitude"])
        make_place(latitude=89.999, longitude=180)
        self.assertEqual(self.nearby().json()["count"], 1)


class ImportPlacesTests(TestCase):
    def import_elements(self, elements, **options):
        return self.import_payload(
            {
                "elements": elements,
                "acquired_at": ACQUIRED_AT.isoformat(),
            },
            **options,
        )

    def import_payload(self, payload, **options):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "places.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            output = StringIO()
            call_command("import_places", str(path), stdout=output, **options)
            return output.getvalue()

    def test_import_classifies_named_nodes_ways_and_relations(self):
        records = [
            element(
                1,
                tags={
                    "amenity": "cafe",
                    "name": "Local name",
                    "name:en": "English name",
                    "addr:housenumber": "10",
                    "addr:street": "Main Street",
                    "addr:city": "New York",
                    "addr:postcode": "10001",
                    "contact:website": "https://example.org/",
                    "opening_hours": "24/7",
                },
            ),
            element(
                2,
                type="way",
                center={"lat": 40.75, "lon": -73.98},
                tags={
                    "amenity": "library",
                    "name": "Library",
                    "operator": "New York Public Library",
                    "loc_name": "NYPL",
                },
            ),
            element(
                3,
                type="relation",
                center={"lat": 40.75, "lon": -73.98},
                tags={"shop": "books", "name": "Bookshop"},
            ),
            element(4, tags={"tourism": "gallery", "name": "Gallery"}),
            element(5, tags={"tourism": "museum", "name": "Museum"}),
            element(6, tags={"amenity": "cafe"}),
            element(7, tags={"amenity": "restaurant", "name": "Restaurant"}),
        ]
        self.assertIn("5 created, 0 updated", self.import_elements(records))
        self.assertEqual(PointOfInterest.objects.count(), 5)
        cafe = PointOfInterest.objects.get(osm_id=1)
        self.assertEqual(cafe.name, "English name")
        self.assertEqual(cafe.address, "10 Main Street, New York, 10001")
        self.assertEqual(cafe.website, "https://example.org/")
        self.assertEqual(cafe.opening_hours, "24/7")
        self.assertEqual(cafe.source_acquired_at, ACQUIRED_AT)
        self.assertEqual(
            list(
                PointOfInterest.objects.order_by("osm_id").values_list(
                    "category", flat=True
                )
            ),
            ["cafes", "libraries", "bookstores", "arts", "arts"],
        )
        branch = PointOfInterest.objects.get(osm_type="way")
        self.assertEqual(branch.latitude, 40.75)
        self.assertEqual(branch.operator, "New York Public Library")
        self.assertEqual(branch.local_name, "NYPL")

    def test_upsert_preserves_identity_and_omitted_places(self):
        existing = make_place(1)
        omitted = make_place(999)
        records = [element(1, tags={"amenity": "cafe", "name": "Updated cafe"})]
        self.assertIn("0 created, 1 updated", self.import_elements(records))
        self.import_elements(records)
        existing.refresh_from_db()
        self.assertEqual(existing.name, "Updated cafe")
        self.assertEqual(PointOfInterest.objects.count(), 2)
        self.assertTrue(PointOfInterest.objects.filter(pk=omitted.pk).exists())

    def test_type_is_part_of_source_identity(self):
        self.import_elements(
            [
                element(),
                element(type="way", center={"lat": 40.75, "lon": -73.98}),
            ]
        )
        self.assertEqual(PointOfInterest.objects.count(), 2)

    def test_invalid_later_element_does_not_update_existing_record(self):
        existing = make_place(name="Original")
        with self.assertRaisesMessage(CommandError, "Invalid element 2"):
            self.import_elements([element(), element(2, lat=91)])
        existing.refresh_from_db()
        self.assertEqual(existing.name, "Original")
        self.assertEqual(PointOfInterest.objects.count(), 1)

    def test_duplicate_identity_rejects_snapshot(self):
        with self.assertRaisesMessage(CommandError, "Duplicate OSM identity"):
            self.import_elements([element(), element()])
        self.assertFalse(PointOfInterest.objects.exists())

    def test_database_failure_rolls_back_all_writes(self):
        real_upsert = PointOfInterest.objects.update_or_create
        calls = 0

        def fail_second(*args, **kwargs):
            nonlocal calls
            calls += 1
            if calls == 2:
                raise IntegrityError("Simulated write failure")
            return real_upsert(*args, **kwargs)

        with patch.object(
            PointOfInterest.objects, "update_or_create", side_effect=fail_second
        ):
            with self.assertRaises(IntegrityError):
                self.import_elements([element(), element(2)])
        self.assertFalse(PointOfInterest.objects.exists())

    def test_unsafe_or_malformed_websites_are_excluded(self):
        for index, website in enumerate(
            [
                "javascript:alert(1)",
                "data:text/html,bad",
                "ftp://example.org",
                "/relative",
                "https://",
                "https://example.org/\n<script>",
            ],
            start=1,
        ):
            with self.subTest(website=website):
                self.import_elements(
                    [
                        element(
                            index,
                            tags={
                                "amenity": "cafe",
                                "name": "Cafe",
                                "website": website,
                            },
                        )
                    ]
                )
                self.assertEqual(PointOfInterest.objects.get(osm_id=index).website, "")

    def test_invalid_coordinates_identity_and_schema_are_rejected(self):
        records = [
            element(lat=91),
            element(lon=-181),
            element(lat=float("nan")),
            element(lat=float("inf")),
            element(lat=True),
            element(lat="40.7"),
            element(lat=10**1000),
            element(id=0),
            element(id=True),
            element(id="1"),
            element(type=[]),
            element(tags=[]),
            element(tags={"name": ["Cafe"]}),
            element(type="way"),
            element(type="relation", center=[]),
            [],
        ]
        for record in records:
            with self.subTest(record=record), self.assertRaises(CommandError):
                self.import_elements([record])
        self.assertFalse(PointOfInterest.objects.exists())

    def test_empty_bad_or_incomplete_snapshots_are_rejected(self):
        for payload in (
            {},
            [],
            {"elements": {}},
            {"elements": []},
            {"elements": [element()], "remark": "runtime error"},
        ):
            with self.subTest(payload=payload), self.assertRaises(CommandError):
                self.import_payload(payload)
        with TemporaryDirectory() as directory:
            path = Path(directory) / "bad.json"
            path.write_text("invalid JSON")
            with self.assertRaisesMessage(CommandError, "valid JSON"):
                call_command("import_places", str(path))
            with self.assertRaises(CommandError):
                call_command("import_places", str(path.with_name("missing.json")))

    def test_file_and_element_limits_reject_before_writes(self):
        with patch("places.importing.MAX_FILE_BYTES", 10):
            with self.assertRaisesMessage(CommandError, "20 MB"):
                self.import_elements([element()])
        with patch("places.importing.MAX_ELEMENTS", 1):
            with self.assertRaisesMessage(CommandError, "50,000-element"):
                self.import_elements([element(), element(2)])
        self.assertFalse(PointOfInterest.objects.exists())

    def test_acquisition_override_and_invalid_timestamp(self):
        timestamp = "2026-12-06T10:00:00-05:00"
        self.import_elements([element()], acquired_at=timestamp)
        self.assertEqual(
            PointOfInterest.objects.get().source_acquired_at.isoformat(),
            "2026-12-06T15:00:00+00:00",
        )
        for value in (
            "invalid",
            "2026-12-07",
            "2026-12-07T15:30:00",
            "2026-99-99T15:30:00Z",
        ):
            with self.subTest(value=value), self.assertRaises(CommandError):
                self.import_elements([element()], acquired_at=value)

    def test_if_empty_preserves_catalog_and_skips_reading_missing_path(self):
        existing = make_place(name="Preserved")
        call_command("import_places", "/missing.json", if_empty=True, stdout=StringIO())
        existing.refresh_from_db()
        self.assertEqual(existing.name, "Preserved")
        self.assertEqual(PointOfInterest.objects.count(), 1)
