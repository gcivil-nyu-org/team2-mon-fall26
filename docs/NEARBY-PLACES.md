# Explore nearby places

This E01 extension helps a visitor decide what to do near a selected Wi-Fi hotspot. Public browsing does not require an account or browser geolocation.

## User journey

1. Select a hotspot on the main map and choose **Explore nearby**, or open its profile and expand the nearby-places section.
2. Choose All, Cafes, Libraries, Bookstores, or Arts & galleries, and a radius of 500 m, 1 km, 2 km, 5 km, or 10 km.
3. Compare the nearest matching places in the list and on the map. Selecting a card highlights its marker; the hotspot remains the search origin.
4. Open a venue's website when available, inspect its OpenStreetMap entry, or open directions from the hotspot to the venue.

Distances are straight-line distances, not walking routes or travel times. Nearby venues do not imply that the selected Wi-Fi signal reaches them. Arts & galleries lists gallery and museum venues; scheduled exhibitions require a separate event source. Listed opening hours are source text, not a live open/closed assertion. Missing details stay missing.

## Data and import

OpenStreetMap data is kept in the independent `places.PointOfInterest` table. The existing official NYC hotspot data, user reviews and availability reports remain separate. A place's stable identity is its OSM object type and ID; a hotspot-to-place association is computed by distance, not stored as a permanent foreign key.

The import consumes an Overpass JSON export with node coordinates and way/relation centers. Centers approximate a venue location and are not necessarily entrances. Supported tags are `amenity=cafe`, `amenity=library`, `shop=books`, and `tourism=gallery` or `tourism=museum`. Only named, supported places are imported. Record identity makes repeated imports update existing rows rather than duplicate them; unrelated rows are retained.

```sh
python manage.py migrate
python manage.py import_places data/places/nyc-pois.json
```

Use `--if-empty` to preserve an already populated catalog during initialization. A snapshot's timezone-aware `acquired_at` field records its acquisition time; `--acquired-at` can supply that value for an unannotated export. Refreshing the snapshot is a deliberate maintenance action. No public Overpass request is made during page rendering or when a visitor changes a filter.

The container entrypoint automatically imports the bundled snapshot only when the place catalog is empty. Other deployment entrypoints need the explicit migration/import commands above. A later refresh uses `import_places` without `--if-empty`.

The snapshot's query, acquisition details, coverage and license are recorded in [the data README](../data/places/README.md). Display attribution to [OpenStreetMap contributors](https://www.openstreetmap.org/copyright). The data is available under the [Open Database License](https://opendatacommons.org/licenses/odbl/1-0/).

## API and interface behavior

`GET /api/hotspots/<id>/places/?category=all&radius=500` queries the local database. Supported categories are `all`, `cafes`, `libraries`, `bookstores` and `arts`; supported radii are `500`, `1000`, `2000`, `5000`, and `10000` meters. Invalid filters return 400; missing or retired hotspots return 404. The response returns at most 100 nearest matching places and includes the full matching count.

A coordinate bounding box narrows the database query before exact great-circle distance filtering. There is no paid map API, new external Python dependency, or change to hotspot rating/reliability calculations. The frontend uses the existing Leaflet map library and tile configuration.

Loading, retry, empty results and an uninitialized catalog have distinct states. Category and radius changes do not request the visitor's coordinates. Stale responses must not replace results for a more recent selection.
