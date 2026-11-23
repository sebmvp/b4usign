"""Silver contracts for the sources this app actually queries.

A contract keeps the original value beside the normalized value. A folio is
only accepted as a 13-digit string. A float or int is rejected, because a
number has already dropped a leading zero.
"""

from __future__ import annotations

import json
from typing import Any

from .geo import FOLIO_RE


def folio_text(value: Any) -> str | None:
    if value is None or isinstance(value, bool) or isinstance(value, (int, float)):
        return None
    text = str(value).strip()
    if not FOLIO_RE.fullmatch(text):
        return None
    return text


def raw_text(value: Any) -> str | None:
    if value is None:
        return None
    return str(value)


def _attrs(feature: dict[str, Any]) -> dict[str, Any]:
    if "attributes" in feature:
        return feature.get("attributes") or {}
    return feature


def _row(source_id: str, source_record_id: str, raw: dict[str, Any], **fields: Any) -> dict[str, Any]:
    row = {
        "source_id": source_id,
        "source_record_id": source_record_id,
        "raw_json": json.dumps(raw, sort_keys=True, default=str),
        "reason_code": None,
    }
    row.update(fields)
    return row


def split_property_points(features: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    return _split("mdc_property_points", features, _point)


def split_property_polygons(features: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    return _split("mdc_property_polygons", features, _polygon)


def split_buildings(features: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    return _split("mdc_buildings", features, _building)


def split_municipalities(features: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    return _split("mdc_municipalities", features, _municipality)


def split_permits(features: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    return _split("miami_permits", features, _permit)


def split_flood_samples(samples: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    accepted: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []
    for sample in samples:
        row, reason = _flood(sample)
        if reason:
            row["reason_code"] = reason
            rejected.append(row)
        else:
            accepted.append(row)
    return accepted, rejected


def _split(source_id: str, features: list[dict[str, Any]], builder) -> tuple[list[dict], list[dict]]:
    accepted: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []
    for feature in features:
        row, reason = builder(source_id, feature)
        if reason:
            row["reason_code"] = reason
            rejected.append(row)
        else:
            accepted.append(row)
    return accepted, rejected


def _point(source_id: str, feature: dict[str, Any]) -> tuple[dict[str, Any], str | None]:
    raw = _attrs(feature)
    folio = folio_text(raw.get("FOLIO"))
    parent = folio_text(raw.get("PARENT_FOLIO")) if raw.get("PARENT_FOLIO") else None
    row = _row(
        source_id,
        str(raw.get("OBJECTID") or ""),
        raw,
        folio=folio,
        folio_raw=raw_text(raw.get("FOLIO")),
        parent_folio=parent,
        parent_folio_raw=raw_text(raw.get("PARENT_FOLIO")),
        site_address=raw.get("TRUE_SITE_ADDR"),
        condo_flag=raw.get("CONDO_FLAG"),
    )
    if not folio:
        return row, "invalid_folio"
    if raw.get("PARENT_FOLIO") not in (None, "") and parent is None:
        return row, "invalid_parent_folio"
    return row, None


def _polygon(source_id: str, feature: dict[str, Any]) -> tuple[dict[str, Any], str | None]:
    raw = _attrs(feature)
    folio = folio_text(raw.get("FOLIO"))
    geometry = feature.get("geometry") if "attributes" in feature else None
    row = _row(
        source_id,
        str(raw.get("OBJECTID") or raw.get("PID") or ""),
        raw,
        folio=folio,
        folio_raw=raw_text(raw.get("FOLIO")),
        condo_flag=raw.get("CONDOFLG") or raw.get("CONDO_FLAG"),
        has_polygon=bool(geometry),
    )
    if not folio:
        return row, "invalid_folio"
    return row, None


def _building(source_id: str, feature: dict[str, Any]) -> tuple[dict[str, Any], str | None]:
    raw = _attrs(feature)
    ubid = raw.get("UBID")
    ubid_text = str(ubid).strip() if isinstance(ubid, str) and ubid.strip() else None
    folio = folio_text(raw.get("FOLIO")) if raw.get("FOLIO") not in (None, "") else None
    year = raw.get("YEAR_BUILT")
    year_built = None if year in (0, "0", None, "") else year
    row = _row(
        source_id,
        ubid_text or str(raw.get("OBJECTID") or ""),
        raw,
        ubid=ubid_text,
        folio=folio,
        folio_raw=raw_text(raw.get("FOLIO")),
        parent_folio=folio_text(raw.get("PARENT_FOLIO")) if raw.get("PARENT_FOLIO") else None,
        address=raw.get("ADDRESS"),
        city=raw.get("CITY"),
        municipal_code=(raw.get("MUNICIPAL_CODE") or "").strip() or None,
        year_built=year_built,
        year_built_raw=raw_text(year),
        bldg_type=raw.get("BLDG_TYPE"),
    )
    if not ubid_text:
        return row, "missing_ubid"
    if raw.get("FOLIO") not in (None, "") and folio is None:
        return row, "invalid_folio"
    return row, None


def _municipality(source_id: str, feature: dict[str, Any]) -> tuple[dict[str, Any], str | None]:
    raw = _attrs(feature)
    code = str(raw.get("MUNICID") or "").strip()
    row = _row(
        source_id,
        str(raw.get("FID") or raw.get("OBJECTID") or ""),
        raw,
        municipal_code=code or None,
        name=raw.get("NAME"),
        fips=str(raw.get("FIPSCODE") or "") or None,
    )
    if not code:
        return row, "missing_municipal_code"
    return row, None


def _permit(source_id: str, feature: dict[str, Any]) -> tuple[dict[str, Any], str | None]:
    raw = _attrs(feature)
    number = raw.get("PermitNumber")
    if isinstance(number, str):
        number = number.strip() or None
    else:
        number = None
    folio = folio_text(raw.get("Folio"))
    status = raw.get("PermitStatus")
    row = _row(
        source_id,
        str(raw.get("OBJECTID") or ""),
        raw,
        permit_number=number,
        folio=folio,
        folio_raw=raw_text(raw.get("Folio")),
        permit_status=status,
        permit_status_normalized=str(status).strip() if status is not None else None,
        permit_type=raw.get("PermitType"),
        full_address=raw.get("FULLADDR"),
    )
    if not number:
        return row, "missing_permit_number"
    if folio is None:
        return row, "invalid_folio"
    return row, None


def _flood(sample: dict[str, Any]) -> tuple[dict[str, Any], str | None]:
    raw = sample.get("attributes") or sample
    elev = raw.get("ELEV", sample.get("elevation"))
    elev_raw = raw_text(elev)
    published = elev
    if isinstance(elev, (int, float)) and elev <= -999:
        published = None
    zone = (raw.get("FZONE") or sample.get("zone_code") or "")
    zone = str(zone).strip() or None
    row = _row(
        "mdc_fema_flood",
        str(raw.get("FID") or raw.get("GlobalID") or sample.get("source_feature_id") or ""),
        raw if isinstance(raw, dict) else {"raw": raw},
        zone_code=zone,
        zone_subtype=(raw.get("ZONESUBTY") or sample.get("zone_subtype") or "") or None,
        elevation=published,
        elevation_raw=elev_raw,
        queried_lon=sample.get("queried_lon"),
        queried_lat=sample.get("queried_lat"),
    )
    if not zone:
        return row, "missing_zone"
    return row, None


CONTRACTS = {
    "mdc_property_points": {
        "grain": "parcel or condominium unit point",
        "key": "folio",
        "scope": "folio",
        "split": split_property_points,
    },
    "mdc_property_polygons": {
        "grain": "parcel polygon",
        "key": "folio",
        "scope": "folio",
        "split": split_property_polygons,
    },
    "mdc_buildings": {
        "grain": "building footprint",
        "key": "ubid",
        "scope": "folio",
        "split": split_buildings,
    },
    "mdc_municipalities": {
        "grain": "municipality polygon part",
        "key": "source_record_id",
        "scope": "layer",
        "split": split_municipalities,
    },
    "miami_permits": {
        "grain": "permit or application point",
        "key": "source_record_id",
        "scope": "folio",
        "split": split_permits,
    },
    "mdc_fema_flood": {
        "grain": "flood zone sampled at a property point",
        "key": "source_record_id",
        "scope": "point",
        "split": split_flood_samples,
    },
}
