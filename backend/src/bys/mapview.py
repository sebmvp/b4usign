"""Map coverage for the desktop explorer.

Municipality polygons are official boundaries, including water. A line is not a
flood zone and not proof that every record was checked.
"""

from __future__ import annotations

from .db import connect
from .sources import CITY_OF_MIAMI_CODE

# Cameras, not official polygons. Brickell and Downtown sit inside Miami.
PLACES = [
    {
        "id": "brickell",
        "name": "Brickell",
        "code": CITY_OF_MIAMI_CODE,
        "lon": -80.172,
        "lat": 25.766,
        "zoom": 13.5,
        "property_id": "mdc-folio-0141381500010",
        "fact": "Zone AE",
        "line": "495 Brickell Ave 401. A place inside Miami, not its own city.",
    },
    {
        "id": "downtown",
        "name": "Downtown",
        "code": CITY_OF_MIAMI_CODE,
        "lon": -80.188,
        "lat": 25.776,
        "zoom": 14.1,
        "property_id": None,
        "fact": "City of Miami",
        "line": "County records and City of Miami permits. Not a separate city.",
    },
    {
        "id": "grove",
        "name": "Coconut Grove",
        "code": CITY_OF_MIAMI_CODE,
        "lon": -80.251,
        "lat": 25.723,
        "zoom": 14.4,
        "property_id": "mdc-folio-0141210131000",
        "fact": "Zone X",
        "line": "3598 Avocado Ave. A Miami house, not its own city.",
    },
    {
        "id": "miami-beach",
        "name": "Miami Beach",
        "code": "02",
        "lon": -80.145,
        "lat": 25.788,
        "zoom": 13.1,
        "property_id": None,
        "fact": "Not searched",
        "line": "City of Miami permits do not apply here.",
    },
    {
        "id": "coral-gables",
        "name": "Coral Gables",
        "code": "03",
        "lon": -80.248,
        "lat": 25.752,
        "zoom": 13.3,
        "property_id": "mdc-folio-0341080770010",
        "fact": "Not searched",
        "line": "City of Miami permits were not searched.",
    },
]


def permit_search(code: str) -> str:
    if code == CITY_OF_MIAMI_CODE:
        return "city_of_miami"
    return "not_applicable"


def coverage_line(code: str, name: str) -> str:
    title = name.title()
    if code == CITY_OF_MIAMI_CODE:
        return "County records and City of Miami permits are searched in Miami."
    return (
        f"County records cover {title}. City of Miami permits are not searched. "
        "That is not a clean result."
    )


def display_address(value: str | None) -> str:
    if not value:
        return "Address not published"
    return value.title()


def load_map_coverage() -> dict:
    conn = connect()
    try:
        rows = conn.execute(
            """
            SELECT source_code, name,
                   ST_AsGeoJSON(ST_SimplifyPreserveTopology(geom, 0.0005))::json AS geometry
            FROM core.jurisdictions
            WHERE geom IS NOT NULL
            ORDER BY source_code
            """
        ).fetchall()
        pins = conn.execute(
            """
            SELECT p.property_id, p.folio, p.site_address, p.condo_flag,
                   p.lon, p.lat, j.source_code, j.name AS municipality, f.zone_code
            FROM core.property_identities p
            JOIN core.jurisdictions j ON j.jurisdiction_id = p.jurisdiction_id
            LEFT JOIN evidence.flood_findings f ON f.property_id = p.property_id
            WHERE p.folio IN ('0141381500010', '0141210131000', '0341080770010')
            ORDER BY p.site_address
            """
        ).fetchall()
    finally:
        conn.close()

    features = []
    for row in rows:
        code = row["source_code"]
        features.append(
            {
                "type": "Feature",
                "id": code,
                "geometry": row["geometry"],
                "properties": {
                    "code": code,
                    "name": row["name"].title(),
                    "permit_search": permit_search(code),
                    "coverage": coverage_line(code, row["name"]),
                },
            }
        )
    return {
        "municipalities": {"type": "FeatureCollection", "features": features},
        "places": PLACES,
        "pins": [_pin(row) for row in pins],
        "legend": [
            {
                "stroke": "solid",
                "label": "Miami",
                "detail": "County records and City of Miami permits.",
            },
            {
                "stroke": "dashed",
                "label": "Other cities",
                "detail": "County records. City of Miami permits do not apply.",
            },
        ],
        "not_drawn": "Flood is a point class, not an outline. Code enforcement and 311 are not in this map.",
    }


def _pin(row: dict) -> dict:
    code = row["source_code"]
    zone = row["zone_code"]
    return {
        "property_id": row["property_id"],
        "folio": row["folio"],
        "address": display_address(row["site_address"]),
        "kind": "condominium unit" if row["condo_flag"] == "Y" else "house",
        "lon": row["lon"],
        "lat": row["lat"],
        "municipality": row["municipality"].title() if row["municipality"] else None,
        "code": code,
        "zone": zone,
        "permit_search": permit_search(code),
    }
