# Search near a place

The map's **Nearby a place** mode turns a submitted NYC landmark or address into a search origin, then finds Wi-Fi hotspots by distance. **Keyword** mode preserves the existing catalog text search. Existing links without an explicit nearby mode keep their previous behavior.

The place name is used to find coordinates; it is not also required to appear in a hotspot's name or address. Borough, neighborhood, provider and access-type filters still apply to the resulting hotspots. Ambiguous locations require a selection. Broad street matches need a more specific address or location rather than silently choosing an arbitrary midpoint.

## Radius and results

- **Auto** starts at 500 m and expands to 1 km, 2 km and at most 5 km until at least five matching hotspots are available, or the cap is reached. Fewer or zero actual matches remain valid outcomes.
- A manually selected 500 m, 1 km, 2 km, 5 km or 10 km radius is a hard limit; an empty result never silently changes that choice.
- Distances are great-circle straight-line distances, not walking routes, travel times or Wi-Fi signal coverage. The page shows the resolved origin and actual radius.
- Candidate hotspots are narrowed by a database coordinate bounding box. Distances are calculated once and reused for the adaptive thresholds and nearest ordering.

The Agent uses the same location and distance services. Map markers and recommendations must refer to returned records and coordinates. Resolving a landmark does not assert that it offers Wi-Fi or that the catalog includes every hotspot in the surrounding area.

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
