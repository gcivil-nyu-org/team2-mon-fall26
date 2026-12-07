# Nearby places: OpenStreetMap snapshot

`nyc-pois.json` is a real OpenStreetMap export for Connect NYC's nearby-places feature. It contains **4,082 OSM objects** with names and coordinates. These are mapped points of interest, not verified Wi-Fi hotspots.

## Provenance

- Source: [OpenStreetMap](https://www.openstreetmap.org/), through the public [Overpass API](https://overpass-api.de/api/interpreter).
- Download completed: **2026-12-07T19:40:19.580568Z**.
- Source database timestamp: **2026-12-07T19:38:35Z**, preserved in `osm3s.timestamp_osm_base`.
- Generator: `Overpass API 0.7.62.11 87bfad18`.
- Selection: one bounded query for named nodes, ways, and relations tagged `amenity=cafe`, `amenity=library`, `shop=books`, `tourism=gallery`, or `tourism=museum`.
- Bounding box, in south/west/north/east order: `40.4774,-74.2591,40.9176,-73.7002`.
- The exact successful query is in [query.overpassql](query.overpassql); acquisition details and SHA-256 checksums are in [acquisition.json](acquisition.json).

The snapshot adds the top-level `acquired_at` field from the recorded successful download time and reformats JSON whitespace. All original Overpass fields, source timestamps, object IDs, tags, and coordinates are preserved. The application can use `acquired_at` as the acquisition time rather than the time of a later import.

## Contents and validation

| Category | Source tag | Matching OSM objects |
| --- | --- | ---: |
| Cafés | `amenity=cafe` | 2,981 |
| Libraries | `amenity=library` | 362 |
| Bookstores | `shop=books` | 190 |
| Galleries | `tourism=gallery` | 357 |
| Museums | `tourism=museum` | 202 |

Category counts overlap: an object can carry more than one selected tag. The export contains 3,579 nodes, 498 ways, and 5 relations, with no repeated `(type, id)` pairs. Every object has a nonblank name, finite valid coordinates, and at least one selected category. The response has no Overpass `remark` indicating a partial result or runtime failure.

Nodes use their `lat` and `lon`. Ways and relations use the `center` returned by `out tags center`; this is the center of the object's bounding box, not a verified entrance or precise visitor location. Two returned centers lie just outside the selection box because the underlying objects intersect it. See the official [Overpass output documentation](https://dev.overpass-api.de/overpass-doc/en/targets/formats.html).

## Coverage limits

The rectangular selection includes parts of neighboring areas, including New Jersey and Nassau County. It is not a clipped NYC administrative boundary or a claim to contain every venue in NYC. Objects without a `name` or without one of the five selected category tags are excluded. Distinct OSM objects can represent related parts of a venue; the object count is not a verified count of distinct businesses or institutions.

OpenStreetMap is community maintained and may contain incomplete, outdated, or incorrect names, categories, addresses, access information, and hours. Preserved `opening_hours` tags are source data, not a statement that a venue is open now. Venue access and admission details should be checked on the venue website; inclusion does not establish Wi-Fi availability. Nearby distances computed from these coordinates are straight-line distances, not walking routes.

## Attribution and license

**© OpenStreetMap contributors.** This data is available under the [Open Data Commons Open Database License (ODbL) 1.0](https://opendatacommons.org/licenses/odbl/1-0/). See [OpenStreetMap's copyright and license notice](https://www.openstreetmap.org/copyright).

Display OpenStreetMap contributor attribution with a link to the copyright/license notice wherever these places are presented, and retain the attribution and license information when distributing the dataset. This directory's provenance documentation does not replace visible product attribution.

## Refreshing

Reuse this checked-in snapshot for local import and application queries. Refresh manually with the bounded query only when a new snapshot is needed; inspect the response for valid JSON, source timestamp, errors, names, coordinates, and expected categories before replacing it. Record the new download time and checksums. Do not use the public endpoint as a per-page, per-user, or per-hotspot runtime backend.

The [Overpass public-instance usage guidance](https://dev.overpass-api.de/overpass-doc/en/preface/commons.html) explains shared capacity and load shedding. Honor server errors and rate limits rather than repeatedly retrying or splitting this request into many individual venue queries.
