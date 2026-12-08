import json
from pathlib import Path

from bys.topics import build_topics, overview_lines


def _finding(**kwargs):
    base = {
        "id": "f1",
        "title": "Permit",
        "what": "A permit is on file.",
        "why": "Ask if the work is finished.",
        "status": "available",
        "source_name": "City of Miami",
        "source_record_id": "BD1",
        "source_url": "https://example.test/permit",
        "attribution": "unit_folio",
        "fields": {"PermitStatus": "Active"},
        "theme": "Permits",
        "event_date": None,
        "retrieved_at": None,
        "caveat": "A status is not an inspection.",
    }
    base.update(kwargs)
    return base


def test_house_topic_does_not_say_unit():
    topics = build_topics(
        {"folio": "0141210131000", "parent_folio": None},
        "house",
        "buy",
        [_finding(fields={"PermitStatus": "Approved"})],
        [{"source_id": "miami_permits", "status": "available", "detail": "checked"}],
    )
    reno = next(row for row in topics if row["id"] == "renovations")
    assert "this house" in reno["summary"]
    assert "this unit" not in reno["summary"]
    assert all(row.get("synthetic") is not True for row in reno["evidence"])


def test_failed_flood_is_not_called_clear():
    topics = build_topics(
        {"folio": "0341080770010"},
        "condo",
        "buy",
        [_finding(theme="Flood map", status="temporarily_unavailable", attribution="source_failed", fields={"prior_zone": "X"})],
        [{"source_id": "mdc_fema_flood", "status": "temporarily_unavailable", "detail": "token"}],
    )
    flood = next(row for row in topics if row["id"] == "flood")
    assert "could not be verified" in flood["summary"]
    assert "no flood zone" not in flood["summary"].lower()
    assert "Token Required" not in flood["summary"]


def test_other_city_permits_are_not_a_clean_building():
    topics = build_topics(
        {"folio": "0341080770010"},
        "condo",
        "buy",
        [],
        [{"source_id": "miami_permits", "status": "not_applicable", "detail": "not searched"}],
    )
    reno = next(row for row in topics if row["id"] == "renovations")
    assert "not searched" in reno["summary"].lower() or "not a clean building" in reno["summary"].lower()
    assert "not a clean building" in reno["summary"]


def test_overview_names_the_gap_without_inventing_a_finding():
    topics = build_topics(
        {"folio": "0141381500010", "parent_folio": "0141381500001"},
        "condo",
        "buy",
        [
            _finding(),
            _finding(id="p1", attribution="parent_folio", source_record_id="BD2"),
        ],
        [{"source_id": "miami_permits", "status": "available", "detail": "checked"}],
    )
    lines = overview_lines(topics)
    assert any("not included" in line for line in lines)
    assert all("demo:" not in line for line in lines)


def test_demo_fixture_is_labeled_and_not_a_folio():
    path = Path(__file__).resolve().parents[2] / "fixtures" / "demo" / "sample.json"
    payload = json.loads(path.read_text())
    assert payload["mode"] == "illustrative"
    assert payload["property"]["folio"] == "demo-folio"
    blob = json.dumps(payload)
    assert "Synthetic example" in blob
    assert "0141381500010" not in blob
    assert "Fictional" in payload["label"] or "fictional" in payload["label"]
