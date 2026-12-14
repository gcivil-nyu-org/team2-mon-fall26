"""Resolve a pair of street names against the offline NYC Centerline index."""

import gzip
import hashlib
import re
from functools import lru_cache

from django.conf import settings

SOURCE = {
    "name": "NYC Open Data · Centerline",
    "url": "https://data.cityofnewyork.us/d/inkn-q76z",
}
BOROUGHS = {
    "1": "Manhattan",
    "2": "Bronx",
    "3": "Brooklyn",
    "4": "Queens",
    "5": "Staten Island",
}
STREET_WORDS = {
    "first": "1st",
    "second": "2nd",
    "third": "3rd",
    "fourth": "4th",
    "fifth": "5th",
    "sixth": "6th",
    "seventh": "7th",
    "eighth": "8th",
    "ninth": "9th",
    "tenth": "10th",
    "eleventh": "11th",
    "twelfth": "12th",
    "avenue": "ave",
    "street": "st",
    "road": "rd",
    "boulevard": "blvd",
    "place": "pl",
    "drive": "dr",
    "lane": "ln",
    "parkway": "pkwy",
    "east": "e",
    "west": "w",
    "north": "n",
    "south": "s",
}


def _street(text):
    words = text.casefold().replace(".", "").split()
    name = " ".join(STREET_WORDS.get(word, word) for word in words)
    return re.sub(r"\b(\d+)(?:th|st|nd|rd)\b", r"\1", name).upper()


@lru_cache(maxsize=1)
def _rows():
    # IDs survive reordering the file. Changes to a node invalidate its old ID.
    with gzip.open(
        settings.BASE_DIR / "data" / "nyc-intersections.tsv.gz", "rt", encoding="utf-8"
    ) as source:
        return {
            hashlib.sha256(row.encode()).hexdigest()[:16]: row.rstrip("\n")
            for row in source
        }


def _candidate(key, row, name=None):
    borough, latitude, longitude, *streets = row.split("\t")
    name = name or " & ".join(streets)
    return {
        "id": f"crossing:{key}",
        "candidate_id": f"crossing:{key}",
        "name": name,
        "label": f"{name}, {BOROUGHS[borough]}",
        "source": "intersection",
        "latitude": float(latitude),
        "longitude": float(longitude),
    }


def _variants(street):
    # A missing direction may match several distinct crossings. Return them
    # for selection rather than choosing a side of Manhattan by default.
    if re.fullmatch(r"\d+ ST", street):
        return {street, "E " + street, "W " + street}
    return {street}


def candidates(query, limit):
    name, *qualifiers = re.split(r",|\s+in\s+", query, flags=re.I)
    parts = re.split(r"\s+(?:and|at)\s+|\s*&\s*", name, flags=re.I)
    if len(parts) != 2:
        return []
    borough = None
    for qualifier in qualifiers:
        value = qualifier.strip().casefold()
        if value in {"ny", "nyc", "new york", "new york city"}:
            continue
        matched = next(
            (k for k, name in BOROUGHS.items() if name.casefold() == value), None
        )
        if not matched or (borough and matched != borough):
            return []
        borough = matched
    first = _variants(_street(parts[0]))
    other = _variants(_street(parts[1]))
    if first & other or "" in first | other:
        return []
    matches = []
    for key, row in _rows().items():
        if (borough and row[0] != borough) or not any(
            street in row for street in first
        ):
            continue
        streets = row.split("\t")[3:]
        if first.intersection(streets) and other.intersection(streets):
            matches.append(_candidate(key, row, name.strip()))
            if len(matches) == limit:
                break
    return matches


def get_candidate(candidate_id, query, limit):
    key = candidate_id.removeprefix("crossing:")
    row = _rows().get(key)
    if not row:
        return None
    if query is not None:
        return next(
            (
                item
                for item in candidates(query, limit)
                if item["candidate_id"] == candidate_id
            ),
            None,
        )
    return _candidate(key, row)
