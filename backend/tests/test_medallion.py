from bys.bronze import archive_response
from bys.capture import replay_bronze
from bys.contracts import folio_text, split_buildings, split_permits
from bys.report import assemble
from bys.silver import read_parquet, write_standardized


IDENTITY = {
    "property_id": "mdc-folio-0141210131000",
    "folio": "0141210131000",
    "parent_folio": None,
    "site_address": "3598 AVOCADO AVE",
    "condo_flag": "N",
    "jurisdiction_name": "MIAMI",
    "jurisdiction_id": "mdc-muni-01",
    "match_status": "resolved",
    "match_method": "official_folio",
    "lon": -80.2,
    "lat": 25.7,
    "geometry_kind": "parcel",
    "limitations": "",
    "retrieved_at": None,
}


def _flood_finding(report):
    return next(row for row in report["findings"] if row["theme"] == "Flood hazard designation")


def test_failed_flood_is_not_a_clean_check():
    report = assemble(
        IDENTITY,
        [],
        None,
        [],
        [
            {
                "source_id": "mdc_fema_flood",
                "status": "temporarily_unavailable",
                "detail": "connection reset",
                "checked_at": None,
            }
        ],
        [],
        "buy",
        "house",
    )
    finding = _flood_finding(report)
    assert finding["status"] == "temporarily_unavailable"
    assert finding["fields"]["FZONE"] is None
    assert "could not be checked" in finding["what"].lower()
    assert "no flood zone" not in finding["title"].lower()
    text = " ".join(item["text"] for item in report["checklist"])
    assert "could not be checked" in text.lower()


def test_prior_zone_is_not_reconfirmed_when_the_source_fails():
    report = assemble(
        IDENTITY,
        [],
        {"property_id": IDENTITY["property_id"], "zone_code": "AE", "elevation": 8},
        [],
        [{"source_id": "mdc_fema_flood", "status": "temporarily_unavailable", "detail": "timeout", "checked_at": None}],
        [],
        "buy",
        "house",
    )
    finding = _flood_finding(report)
    assert finding["status"] == "temporarily_unavailable"
    assert finding["fields"]["FZONE"] is None
    assert "not reconfirmed" in finding["what"].lower()
    assert "AE" in finding["what"]


def test_checked_none_is_not_a_failed_source():
    report = assemble(
        IDENTITY,
        [],
        None,
        [],
        [{"source_id": "mdc_fema_flood", "status": "checked_none", "detail": "no polygon", "checked_at": None}],
        [],
        "buy",
        "house",
    )
    finding = _flood_finding(report)
    assert finding["status"] == "checked_none"
    assert "returned no zone" in finding["what"].lower()


def test_missing_coverage_is_not_a_completed_check():
    report = assemble(IDENTITY, [], None, [], [], [], "buy", "house")
    finding = _flood_finding(report)
    assert finding["status"] == "not_checked"
    assert "not a determination" in finding["what"].lower()


def test_float_folio_is_rejected_and_text_folio_keeps_the_leading_zero():
    assert folio_text(141210131000.0) is None
    assert folio_text(141210131000) is None
    assert folio_text("0141210131000") == "0141210131000"
    accepted, rejected = split_permits(
        [
            {"attributes": {"OBJECTID": 1, "PermitNumber": "PZ-1", "Folio": "0141210131000"}},
            {"attributes": {"OBJECTID": 2, "PermitNumber": "PZ-2", "Folio": 141210131000}},
            {"attributes": {"OBJECTID": 3, "PermitNumber": "  ", "Folio": "0141210131000"}},
        ]
    )
    assert [row["folio"] for row in accepted] == ["0141210131000"]
    assert {row["reason_code"] for row in rejected} == {"invalid_folio", "missing_permit_number"}


def test_building_without_ubid_is_rejected():
    accepted, rejected = split_buildings(
        [{"attributes": {"OBJECTID": 9, "UBID": "  ", "FOLIO": "0141210131000"}}]
    )
    assert accepted == []
    assert rejected[0]["reason_code"] == "missing_ubid"


def test_same_bronze_hash_is_not_rewritten(tmp_path, monkeypatch):
    from bys import bronze

    monkeypatch.setattr(bronze, "DATA_ROOT", tmp_path)
    payload = {"features": [{"attributes": {"FOLIO": "0141210131000"}}]}
    first, digest, created = archive_response(
        "mdc_property_points",
        endpoint="https://example.test/0",
        params={"where": "FOLIO = '0141210131000'"},
        payload=payload,
        run_id="run-a",
        record_count=1,
    )
    assert created is True
    written = (first / "response.json").read_text()
    _second, same, created_again = archive_response(
        "mdc_property_points",
        endpoint="https://example.test/0",
        params={"where": "FOLIO = '0141210131000'"},
        payload=payload,
        run_id="run-b",
        record_count=1,
    )
    assert created_again is False
    assert same == digest
    assert (first / "response.json").read_text() == written
    assert sum(1 for _ in (first / "runs.jsonl").open()) == 2
    changed, other, created_changed = archive_response(
        "mdc_property_points",
        endpoint="https://example.test/0",
        params={"where": "FOLIO = '0141210131000'"},
        payload={"features": [{"attributes": {"FOLIO": "0141210131000", "TRUE_SITE_ADDR": "NEW"}}]},
        run_id="run-c",
        record_count=1,
    )
    assert created_changed is True
    assert other != digest
    assert changed != first


def test_silver_replay_keeps_folio_text(tmp_path, monkeypatch):
    import bys.config as config
    from bys import bronze

    monkeypatch.setattr(bronze, "DATA_ROOT", tmp_path)
    monkeypatch.setattr(config, "DATA_ROOT", tmp_path)
    payload = [
        {
            "params": {"where": "FOLIO = '0141210131000'"},
            "payload": {
                "features": [
                    {
                        "attributes": {
                            "OBJECTID": 200574,
                            "UBID": "C4XVX7XW+XQX-0-0-0-0",
                            "FOLIO": "0141210131000",
                            "ADDRESS": "3598 AVOCADO AVE",
                            "YEAR_BUILT": 1934,
                        }
                    }
                ]
            },
        }
    ]
    _path, digest, _created = archive_response(
        "mdc_buildings",
        endpoint="https://example.test/buildings",
        params={"where": "FOLIO = '0141210131000'"},
        payload=payload,
        run_id="run-a",
        record_count=1,
    )
    stats = replay_bronze("mdc_buildings", digest, "replay-test")
    assert stats["valid"] == 1
    rows = read_parquet(tmp_path / "silver" / "mdc_buildings" / "replay-test" / "accepted.parquet")
    assert rows[0]["folio"] == "0141210131000"
    assert rows[0]["year_built"] == "1934"


def test_standardized_parquet_round_trip(tmp_path):
    accepted, rejected = split_permits(
        [{"attributes": {"OBJECTID": 1, "PermitNumber": "PZ-1", "Folio": "0141210131000", "PermitStatus": "Issued "}}]
    )
    write_standardized("miami_permits", str(tmp_path / "out"), accepted, rejected)
    rows = read_parquet(tmp_path / "out" / "accepted.parquet")
    assert rows[0]["folio"] == "0141210131000"
    assert rows[0]["permit_status"] == "Issued "
    assert rows[0]["permit_status_normalized"] == "Issued"
    assert not (tmp_path / "out" / "rejected.parquet").exists()


def test_repeated_permit_number_is_one_record():
    report = assemble(
        IDENTITY,
        [
            {
                "source_object_id": "1",
                "permit_number": "PZ-1",
                "folio": IDENTITY["folio"],
                "permit_status": "Approved",
                "permit_type": None,
                "scope_of_work": None,
                "status_at": None,
                "retrieved_at": None,
                "source_url": None,
                "full_address": None,
            },
            {
                "source_object_id": "2",
                "permit_number": "PZ-1",
                "folio": IDENTITY["folio"],
                "permit_status": "Approved",
                "permit_type": None,
                "scope_of_work": None,
                "status_at": None,
                "retrieved_at": None,
                "source_url": None,
                "full_address": None,
            },
        ],
        None,
        [],
        [],
        [],
        "buy",
        "house",
    )
    permits = [row for row in report["findings"] if row["theme"] == "Permit history"]
    assert len(permits) == 1
    assert permits[0]["source_record_id"] == "PZ-1"
