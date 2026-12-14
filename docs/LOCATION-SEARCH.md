# Search near a place

The map's **Nearby a place** mode turns a submitted NYC landmark or address into a search origin, then finds Wi-Fi hotspots by distance. **Keyword** mode preserves the existing catalog text search. Existing links without an explicit nearby mode keep their previous behavior.

The place name is used to find coordinates; it is not also required to appear in a hotspot's name or address. Borough, neighborhood, provider and access-type filters still apply to the resulting hotspots. Ambiguous locations require a selection. Broad street matches need a more specific address or location rather than silently choosing an arbitrary midpoint.

## Radius and results

- **Auto** starts at 500 m and expands to 1 km, 2 km and at most 5 km until at least five matching hotspots are available, or the cap is reached. Fewer or zero actual matches remain valid outcomes.
- A manually selected 500 m, 1 km, 2 km, 5 km or 10 km radius is a hard limit; an empty result never silently changes that choice.
- Distances are great-circle straight-line distances, not walking routes, travel times or Wi-Fi signal coverage. The page shows the resolved origin and actual radius.
- Candidate hotspots are narrowed by a database coordinate bounding box. Distances are calculated once and reused for the adaptive thresholds and nearest ordering.

The Agent uses the same location and distance services. Map markers and recommendations must refer to returned records and coordinates. Resolving a landmark does not assert that it offers Wi-Fi or that the catalog includes every hotspot in the surrounding area.

Numbered addresses are checked against local venue addresses before external lookup. For example, `476 Fifth Avenue, New York, NY 10018` matches `476 5th Avenue, New York, 10018`. The house number and any supplied ZIP must agree. Named landmarks accept NYC suffixes and check borough qualifiers. When multiple access points share a park name, the resolver can use a matching park from the configured geocoder. Otherwise the user chooses a specific location. A single partial match still requires confirmation.

`New York Public Library` and `NYPL` offer branch choices using the library operator and local name in the OpenStreetMap snapshot. The resolver presents up to five choices. A specific branch name or address can reach other branches. Migration `places.0002` fills the two new fields for matching OSM identities in existing databases. Future imports refresh the same fields.

## Street intersections

The resolver looks up both street names in a local [NYC Open Data Centerline](https://data.cityofnewyork.us/d/inkn-q76z) snapshot. For example, `Fifth Avenue and 42nd Street` offers Manhattan and Brooklyn, while `Fifth Avenue and 42nd Street, Manhattan` selects a single crossing. The result is a street reference point. It does not establish pedestrian access, directions or signal coverage. Unmatched pairs continue through the configured resolver.

The December 14, 2026 extract contains 49,267 shared endpoints derived from 122,360 street segments. The build uses `rw_type=1` and `status=2`, and requires distinct street names at the same endpoint, borough and level. It excludes unmatched endpoints. The index covers a subset of crossings and street aliases. The uncompressed UTF-8 TSV has SHA-256 `df82fd7678b7cd0b13489257a7d05763d83d062b1c48dd4faf3ff0e7481198af`.

To refresh the snapshot, download JSON pages from [the public Centerline API](https://data.cityofnewyork.us/resource/inkn-q76z.json) with `$select=objectid,boroughcode,full_street_name,status,from_level_code,to_level_code,rw_type,the_geom`, `$order=objectid`, `$limit=20000` and successive offsets starting at zero. Verify the final short page and unique object IDs before rebuilding.

```sh
python3 scripts/build_intersections.py .local/centerline-20261214/*.json.gz
```

Each row of `data/nyc-intersections.tsv.gz` contains the borough code, latitude, longitude and street names separated by tabs. Include the generated file in the deployment image, then restart the web workers to refresh the in-memory index. The application makes no runtime Centerline API calls.

## Geocoding configuration

External lookup is an explicit deployment opt-in:

```text
GEOCODING_ENABLED=1
GEOCODING_URL=https://nominatim.openstreetmap.org/search
GEOCODING_USER_AGENT=ConnectNYC/1.0 (https://github.com/gcivil-nyu-org/team2-mon-fall26)
```

For production, set these values in the Elastic Beanstalk environment properties; a local `.env` file does not configure the deployed environment. `GEOCODING_ENABLED` must be the literal value `1`. Ordinary place search runs in Django with MySQL and needs no model API key or Node runtime.

The URL is configurable so a compatible hosted or self-hosted service can replace the default provider without a code change. The provider must support Nominatim's JSON search response. Local exact catalog locations and cached resolutions are reused.

The public [Nominatim usage policy](https://operations.osmfoundation.org/policies/nominatim/) limits the whole application to at most one request per second, requires identification and attribution, and prohibits autocomplete and systematic downloads. Enable it only after reviewing that policy. This implementation sends submitted searches, never per-keystroke requests. OpenStreetMap attribution and source links accompany the location results. It does not download POIs through geocoding; nearby venues continue to use the separately imported OSM snapshot.

Positive results are cached for seven days and empty results for five minutes in MySQL. A shared provider throttle coordinates web workers; timeouts, throttling and provider failures are not presented as a successful empty search. Requests and response sizes are bounded. The NYC bounds prevent unrelated same-name places outside the supported area from becoming search origins.

External lookup sends the submitted place/address text to the configured provider. Do not enter private account details or other confidential information. Clearing or refreshing cached location data is separate from community reviews and hotspot availability reports.

## Deployment and verification

Run migrations before serving the feature. The normal Docker entrypoint does this automatically. Without external geocoding enabled, the existing catalog and keyword search remain available; unmatched place searches explain the limitation.

Verify a previously missing landmark such as Empire State Building, an ambiguous name, an explicit small radius, adaptive expansion, combined provider filters and a provider timeout. Confirm that the original place text does not eliminate nearby hotspots whose names differ. Test cached repeat searches and the shared rate limit without calling the public service repeatedly from automated tests.
