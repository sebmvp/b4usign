"""Consumer research topics built from stored findings and coverage.

A topic is a question a buyer or renter can read. It is not a database table.
Synthetic demo records never enter this function.
"""

from __future__ import annotations

from typing import Any

TOPIC_ORDER = (
    "property",
    "renovations",
    "flood",
    "condition",
    "legal",
    "association",
)

SOURCE_EXPLAIN = {
    "mdc_property_points": "Helps identify the official property being investigated.",
    "mdc_property_polygons": "Shows the parcel outline. For a condo unit, that outline is the parent land, not the inside of the unit.",
    "mdc_buildings": "Shows a building footprint when one is linked by folio. No match does not mean the building is missing.",
    "mdc_municipalities": "Shows which city the point falls in, and therefore which city's permits can be searched.",
    "miami_permits": "Shows work recorded with the City of Miami. A status does not prove the current condition of the property.",
    "mdc_fema_flood": "Shows a government-mapped flood class at this point. It does not predict whether this property will flood.",
    "code_enforcement": "Would show official violation cases. It is not connected, so a blank here is not a clean building.",
    "miami_311": "Would show city service requests. It is not connected, and a nearby request would not prove a defect here.",
}

NOT_INTEGRATED = {
    "condition": [
        "Structural inspection reports",
        "Building recertification",
        "Maintenance complaints",
    ],
    "legal": [
        "Recorded liens",
        "Deed and ownership filings",
    ],
    "association": [
        "Association budget",
        "Reserve study",
        "Special-assessment notices",
    ],
}


def _place(official_use: str) -> str:
    return "house" if official_use == "house" else "unit"


def _by_attr(findings: list[dict[str, Any]], attribution: str) -> list[dict[str, Any]]:
    return [row for row in findings if row.get("attribution") == attribution]


def _coverage(coverage: list[dict[str, Any]], source_id: str) -> dict[str, Any] | None:
    for row in coverage:
        if row.get("source_id") == source_id:
            return row
    return None


def _status_label(status: str | None) -> str:
    labels = {
        "available": "Records found",
        "available_with_limitations": "Records found, with limits",
        "checked_none": "Checked, no matching records",
        "temporarily_unavailable": "Needs verification",
        "not_applicable": "Not available for this city",
        "not_covered": "Not yet included",
        "outdated": "Previously checked, not reconfirmed",
    }
    return labels.get(status or "", status or "Unknown")


def _source_card(row: dict[str, Any] | None, source_id: str, record_count: int | None = None) -> dict[str, Any]:
    status = (row or {}).get("status") or "not_covered"
    return {
        "source_id": source_id,
        "status": status,
        "status_label": _status_label(status),
        "detail": (row or {}).get("detail") or "",
        "checked_at": (row or {}).get("checked_at"),
        "explain": SOURCE_EXPLAIN.get(source_id, ""),
        "record_count": record_count,
        "integrated": status != "not_covered",
    }


def _evidence(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out = []
    for row in rows:
        out.append(
            {
                "id": row.get("id"),
                "title": row.get("title"),
                "what": row.get("what"),
                "why": row.get("why"),
                "status": row.get("status"),
                "source_name": row.get("source_name"),
                "source_record_id": row.get("source_record_id"),
                "source_url": row.get("source_url"),
                "attribution": row.get("attribution"),
                "fields": row.get("fields") or {},
                "event_date": row.get("event_date"),
                "retrieved_at": row.get("retrieved_at"),
                "caveat": row.get("caveat"),
                "synthetic": False,
            }
        )
    return out


def build_topics(
    identity: dict[str, Any],
    official_use: str,
    intent: str,
    findings: list[dict[str, Any]],
    coverage: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    place = _place(official_use)
    unit = _by_attr(findings, "unit_folio")
    parent = _by_attr(findings, "parent_folio")
    flood = next((row for row in findings if str(row.get("theme", "")).startswith("Flood")), None)
    refused = next((row for row in findings if row.get("attribution") == "refused_address_match"), None)
    footprint = next((row for row in findings if "footprint" in str(row.get("title", "")).lower() or row.get("theme") == "Building"), None)
    identity_rows = [row for row in findings if row.get("theme") == "Property identity"]
    permits_cov = _coverage(coverage, "miami_permits")
    flood_cov = _coverage(coverage, "mdc_fema_flood")

    topics = [
        _property_topic(identity, place, identity_rows, refused, footprint, coverage),
        _permit_topic(place, unit, parent, permits_cov),
        _flood_topic(flood, flood_cov),
        _gap_topic(
            "condition",
            "Building condition",
            "Is there information about condition or maintenance?",
            "Inspection and maintenance records are not yet included.",
            footprint,
            ["code_enforcement", "miami_311"],
            coverage,
            "Consider requesting inspection reports and asking about significant repairs. Age alone is not a condition.",
        ),
        _gap_topic(
            "legal",
            "Legal and compliance",
            "Are there public legal records worth reviewing?",
            "These records are not yet checked by b4usign.",
            None,
            ["code_enforcement"],
            coverage,
            "Ask the building department whether any cases are open. A missing feed is not legal clearance.",
        ),
    ]
    if official_use == "condo":
        topics.append(_association_topic(intent))
    return topics


def _property_topic(identity, place, rows, refused, footprint, coverage) -> dict[str, Any]:
    summary = f"This is a {place} record, folio {identity.get('folio')}."
    if identity.get("parent_folio"):
        summary += " The map line is the parent parcel, not the inside of the unit."
    if refused:
        summary += " Another folio on this street was not linked."
    return {
        "id": "property",
        "name": "Property and building",
        "question": "Are we looking at the right property and building?",
        "summary": summary,
        "status": "available_with_limitations" if identity.get("parent_folio") else "available",
        "status_label": "Unit, not the building" if identity.get("parent_folio") else "Records found",
        "finding_count": len(rows),
        "questions": [
            "Ask which folio a listing means if it only shows the street address.",
        ],
        "not_integrated": [],
        "sources": [
            _source_card(_coverage(coverage, "mdc_property_points"), "mdc_property_points", 1),
            _source_card(_coverage(coverage, "mdc_property_polygons"), "mdc_property_polygons", 1),
            _source_card(_coverage(coverage, "mdc_buildings"), "mdc_buildings"),
            _source_card(_coverage(coverage, "mdc_municipalities"), "mdc_municipalities", 1),
        ],
        "evidence": _evidence(rows + ([footprint] if footprint else [])),
    }


def _permit_topic(place, unit, parent, permits_cov) -> dict[str, Any]:
    status = (permits_cov or {}).get("status") or "not_covered"
    if status == "not_applicable":
        summary = "City of Miami permits were not searched here. That is not a clean building."
        label = "Not available for this city"
    elif unit:
        lead = unit[0]
        status_word = str((lead.get("fields") or {}).get("PermitStatus") or "recorded")
        summary = (
            f"A city permit on this {place} is recorded as {status_word}. "
            "Ask whether the work was finished. That status is not an inspection."
        )
        if parent:
            summary += (
                f" {len(parent)} other permit records are on the parent parcel, not this {place}. "
                "They are not confirmed work on one physical building."
            )
        label = "Records found"
    elif status == "checked_none":
        summary = "No City of Miami permit was published for this folio. That is not a clean building."
        label = "Checked, no matching records"
    else:
        summary = "Permit records were not confirmed for this property."
        label = _status_label(status)
    return {
        "id": "renovations",
        "name": "Renovations and permits",
        "question": "What work has been recorded, and what should I verify?",
        "summary": summary,
        "status": status,
        "status_label": label,
        "finding_count": len(unit) + len(parent),
        "questions": [
            "Ask for evidence that the recorded work was finished, and for any final inspection papers.",
            "Ask which parent-parcel permits, if any, affect this place.",
        ],
        "not_integrated": [],
        "sources": [_source_card(permits_cov, "miami_permits", len(unit) + len(parent))],
        "evidence": _evidence(unit + parent),
    }


def _flood_topic(flood, flood_cov) -> dict[str, Any]:
    failed = not flood or flood.get("status") == "temporarily_unavailable" or flood.get("attribution") == "source_failed"
    prior = ""
    if flood:
        prior = str((flood.get("fields") or {}).get("prior_zone") or (flood.get("fields") or {}).get("FZONE") or "")
    if failed:
        summary = "Current flood information could not be verified."
        if prior and flood and flood.get("status") == "temporarily_unavailable":
            summary += f" An older result said {prior}. It was not reconfirmed."
        label = "Needs verification"
        status = "temporarily_unavailable"
    else:
        zone = str((flood.get("fields") or {}).get("FZONE") or "")
        summary = f"The county flood layer places this point in zone {zone}. That is a map class, not a forecast."
        label = "Records found, with limits"
        status = flood.get("status") or "available_with_limitations"
    return {
        "id": "flood",
        "name": "Flood exposure",
        "question": "What do available maps say about flood exposure?",
        "summary": summary,
        "status": status,
        "status_label": label,
        "finding_count": 1 if flood else 0,
        "questions": [
            "Confirm the current flood map before you decide on insurance. This page is not a quote.",
        ],
        "not_integrated": ["National flood map host", "Elevation certificate"],
        "sources": [_source_card(flood_cov, "mdc_fema_flood", 1 if flood and not failed else 0)],
        "evidence": _evidence([flood] if flood else []),
    }


def _gap_topic(topic_id, name, question, summary, finding, source_ids, coverage, ask) -> dict[str, Any]:
    return {
        "id": topic_id,
        "name": name,
        "question": question,
        "summary": summary,
        "status": "not_covered",
        "status_label": "Not yet included",
        "finding_count": 1 if finding and finding.get("status") == "available" else 0,
        "questions": [ask],
        "not_integrated": NOT_INTEGRATED.get(topic_id, []),
        "sources": [_source_card(_coverage(coverage, source_id), source_id) for source_id in source_ids],
        "evidence": _evidence([finding] if finding else []),
    }


def _association_topic(intent: str) -> dict[str, Any]:
    if intent == "rent":
        question_text = "Ask the landlord which repairs are the association's and which are theirs."
    else:
        question_text = "Request the association budget, reserve study, and any special-assessment notice. None of those are in this report."
    return {
        "id": "association",
        "name": "Association finances",
        "question": "What should I know about the association's money?",
        "summary": "Association budgets and reserve studies are not yet included. No balance is shown because none was retrieved.",
        "status": "not_covered",
        "status_label": "Not yet included",
        "finding_count": 0,
        "questions": [question_text],
        "not_integrated": NOT_INTEGRATED["association"],
        "sources": [],
        "evidence": [],
    }


def overview_lines(topics: list[dict[str, Any]]) -> list[str]:
    by_id = {topic["id"]: topic for topic in topics}
    lines: list[str] = []
    reno = by_id.get("renovations")
    if reno:
        parts = [part.strip().rstrip(".") for part in str(reno["summary"]).split(". ") if part.strip()]
        if parts:
            lines.append(parts[0] + ".")
        for part in parts[1:]:
            if "parent parcel" in part:
                lines.append(part + ".")
                break
    flood = by_id.get("flood")
    if flood:
        first = str(flood["summary"]).split(". ")[0].strip().rstrip(".")
        lines.append(first + ".")
    lines.append("Inspection, code, and association records are not included.")
    return lines[:4]
