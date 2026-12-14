"""Build the offline NYC intersection index from public Centerline export pages."""

import argparse
import gzip
import json
from collections import defaultdict
from pathlib import Path


def intersections(paths):
    nodes = defaultdict(set)
    for path in paths:
        opener = gzip.open if path.suffix == ".gz" else open
        with opener(path, "rt", encoding="utf-8") as source:
            rows = json.load(source)
        for row in rows:
            if row.get("rw_type") != "1" or row.get("status") != "2":
                continue
            street = " ".join(row.get("full_street_name", "").upper().split())
            borough = row.get("boroughcode")
            if not street or borough not in {"1", "2", "3", "4", "5"}:
                continue
            lines = row.get("the_geom", {}).get("coordinates", [])
            if not lines or not lines[0] or not lines[-1]:
                continue
            ends = (("from", lines[0][0]), ("to", lines[-1][-1]))
            for side, (lon, lat) in ends:
                level = row.get(f"{side}_level_code")
                if level and 40.4774 <= lat <= 40.9176 and -74.2591 <= lon <= -73.7002:
                    nodes[borough, lat, lon, level].add(street)
    # Require a common segment endpoint and level. A visual overlap between
    # a bridge and a surface street does not establish an intersection.
    for (borough, lat, lon, _level), names in nodes.items():
        if len(names) > 1:
            yield "\t".join([borough, f"{lat:.7f}", f"{lon:.7f}", *sorted(names)])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pages", nargs="+", type=Path)
    args = parser.parse_args()
    lines = sorted(set(intersections(args.pages)))
    if not lines:
        parser.error("No matching street endpoints in the input.")
    data = ("\n".join(lines) + "\n").encode("utf-8")
    output = Path(__file__).resolve().parents[1] / "data" / "nyc-intersections.tsv.gz"
    output.write_bytes(gzip.compress(data, compresslevel=9, mtime=0))
    print(f"Wrote {len(lines):,} intersections to {output.name}")


if __name__ == "__main__":
    main()
