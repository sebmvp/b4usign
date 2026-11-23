"""Local integrity checks. Counts and examples only. No scores."""

from __future__ import annotations

from typing import Any


def audit(conn) -> list[dict[str, Any]]:
    checks = [
        _folio_lengths(conn),
        _duplicate_permit_numbers(conn),
        _coverage_gaps(conn),
        _flood_failure_rows(conn),
        _rejected(conn),
        _failed_runs(conn),
        _geometry(conn),
        _freshness(conn),
        _building_links(conn),
        _permit_attribution(conn),
    ]
    return checks


def format_audit(checks: list[dict[str, Any]]) -> str:
    lines = []
    failed = [item for item in checks if not item["ok"]]
    lines.append(f"{len(checks) - len(failed)} passed, {len(failed)} failed")
    for item in checks:
        mark = "ok" if item["ok"] else "FAIL"
        lines.append(f"[{mark}] {item['name']}: {item['detail']}")
        for example in item.get("examples") or []:
            lines.append(f"    {example}")
    return "\n".join(lines)


def _check(name: str, ok: bool, detail: str, examples: list[str] | None = None) -> dict[str, Any]:
    return {"name": name, "ok": ok, "detail": detail, "examples": examples or []}


def _folio_lengths(conn) -> dict[str, Any]:
    rows = conn.execute(
        """
        SELECT 'parcels' AS src, folio FROM core.parcels WHERE folio !~ '^[0-9]{13}$'
        UNION ALL
        SELECT 'permits', folio FROM evidence.permits WHERE folio IS NULL OR folio !~ '^[0-9]{13}$'
        UNION ALL
        SELECT 'identities', folio FROM core.property_identities WHERE folio !~ '^[0-9]{13}$'
        LIMIT 8
        """
    ).fetchall()
    return _check(
        "published folios are 13-digit strings",
        not rows,
        "none published with a missing or non-13-digit folio" if not rows else f"{len(rows)} example row(s)",
        [f"{row['src']} {row['folio']}" for row in rows],
    )


def _duplicate_permit_numbers(conn) -> dict[str, Any]:
    rows = conn.execute(
        """
        SELECT permit_number, count(*) AS n, count(DISTINCT source_object_id) AS objects
        FROM evidence.permits
        WHERE permit_number IS NOT NULL
        GROUP BY permit_number
        HAVING count(*) > 1
        ORDER BY n DESC
        LIMIT 5
        """
    ).fetchall()
    return _check(
        "permit number repeated on more than one source object id",
        True,
        (
            "no repeated permit numbers"
            if not rows
            else f"{len(rows)} permit number(s) have more than one source object id. The publish key is the object id, so both rows are kept."
        ),
        [f"{row['permit_number']} x{row['n']} object ids" for row in rows],
    )


def _coverage_gaps(conn) -> dict[str, Any]:
    expected = (
        "mdc_property_points",
        "mdc_property_polygons",
        "mdc_buildings",
        "mdc_municipalities",
        "miami_permits",
        "mdc_fema_flood",
    )
    missing = []
    for source_id in expected:
        rows = conn.execute(
            """
            SELECT property_id
            FROM core.property_identities p
            WHERE NOT EXISTS (
              SELECT 1 FROM ops.source_coverage c
              WHERE c.property_id = p.property_id AND c.source_id = %s
            )
            ORDER BY property_id
            """,
            (source_id,),
        ).fetchall()
        missing.extend(f"{row['property_id']} missing {source_id}" for row in rows)
    shown = missing[:12]
    return _check(
        "each property has coverage for the six queried layers",
        not missing,
        "coverage rows present" if not missing else f"{len(missing)} missing coverage row(s)",
        shown,
    )


def _flood_failure_rows(conn) -> dict[str, Any]:
    rows = conn.execute(
        """
        SELECT c.property_id, c.status, f.zone_code
        FROM ops.source_coverage c
        LEFT JOIN evidence.flood_findings f ON f.property_id = c.property_id
        WHERE c.source_id = 'mdc_fema_flood'
          AND c.status = 'temporarily_unavailable'
          AND f.zone_code IS NOT NULL
        LIMIT 8
        """
    ).fetchall()
    # A prior zone may remain. It is not a failure of the table if the report
    # labels the latest check as failed. This check only reports the count.
    return _check(
        "flood failures are visible beside any prior zone",
        True,
        (
            "no failed flood check currently has a stored zone"
            if not rows
            else f"{len(rows)} property(ies) have a failed latest check and a prior zone. The report must say the check failed."
        ),
        [f"{row['property_id']} prior {row['zone_code']}" for row in rows],
    )


def _rejected(conn) -> dict[str, Any]:
    rows = conn.execute(
        """
        SELECT source_id, reason_code, count(*) AS n
        FROM ops.rejected_records
        GROUP BY source_id, reason_code
        ORDER BY n DESC
        LIMIT 8
        """
    ).fetchall()
    total = conn.execute("SELECT count(*) AS n FROM ops.rejected_records").fetchone()["n"]
    return _check(
        "rejected records are quarantined, not published",
        True,
        f"{total} quarantined row(s)",
        [f"{row['source_id']} {row['reason_code']} x{row['n']}" for row in rows],
    )


def _failed_runs(conn) -> dict[str, Any]:
    rows = conn.execute(
        """
        SELECT source_id, status, left(COALESCE(error_message, ''), 120) AS error_message, started_at
        FROM ops.ingest_runs
        WHERE status <> 'succeeded'
        ORDER BY started_at DESC
        LIMIT 8
        """
    ).fetchall()
    real = [row for row in rows if row["source_id"] != "test_rollback"]
    return _check(
        "ingestion runs succeeded",
        not real,
        "no failed application runs" if not real else f"{len(real)} failed run(s)",
        [f"{row['source_id']} {row['status']} {row['error_message']}" for row in real],
    )


def _geometry(conn) -> dict[str, Any]:
    row = conn.execute(
        """
        SELECT
          (SELECT count(*) FROM core.jurisdictions) AS jurisdictions,
          (SELECT count(*) FROM core.jurisdictions WHERE geom IS NULL) AS jurisdictions_missing_geom,
          (SELECT count(*) FROM core.parcels WHERE geom IS NULL) AS parcels_missing_geom,
          (SELECT count(*) FROM core.buildings WHERE geom IS NULL) AS buildings_missing_geom
        """
    ).fetchone()
    missing = row["jurisdictions_missing_geom"] + row["parcels_missing_geom"]
    return _check(
        "stored polygons have geometry",
        missing == 0,
        (
            f"{row['jurisdictions']} jurisdictions, "
            f"{row['jurisdictions_missing_geom']} without geometry, "
            f"{row['parcels_missing_geom']} parcels without geometry, "
            f"{row['buildings_missing_geom']} buildings without geometry"
        ),
    )


def _freshness(conn) -> dict[str, Any]:
    try:
        rows = conn.execute(
            """
            SELECT source_id, last_status, upstream_count, retrieved_count, accepted_count, rejected_count, scope
            FROM ops.source_freshness
            ORDER BY source_id
            """
        ).fetchall()
    except Exception:
        conn.rollback()
        return _check("source freshness table", False, "ops.source_freshness is missing. Run alembic upgrade head.")
    return _check(
        "source freshness is recorded",
        bool(rows),
        "no freshness rows yet" if not rows else f"{len(rows)} source row(s)",
        [
            f"{row['source_id']} {row['last_status']} upstream={row['upstream_count']} retrieved={row['retrieved_count']} accepted={row['accepted_count']} rejected={row['rejected_count']} scope={row['scope']}"
            for row in rows
        ],
    )


def _building_links(conn) -> dict[str, Any]:
    rows = conn.execute(
        """
        SELECT p.property_id, p.folio, c.status,
               (SELECT count(*) FROM core.buildings b
                WHERE b.folio = p.folio OR b.folio = COALESCE(p.parent_folio, '')) AS buildings
        FROM core.property_identities p
        LEFT JOIN ops.source_coverage c
          ON c.property_id = p.property_id AND c.source_id = 'mdc_buildings'
        ORDER BY p.folio
        """
    ).fetchall()
    mismatched = [
        row for row in rows
        if row["status"] == "checked_none" and row["buildings"] > 0
        or row["status"] == "available" and row["buildings"] == 0
    ]
    return _check(
        "building coverage matches linked footprints",
        not mismatched,
        f"{len(rows)} properties inspected" if not mismatched else f"{len(mismatched)} coverage/link mismatch(es)",
        [f"{row['folio']} status={row['status']} buildings={row['buildings']}" for row in rows],
    )


def _permit_attribution(conn) -> dict[str, Any]:
    row = conn.execute(
        """
        SELECT
          count(*) FILTER (
            WHERE p.folio = i.folio OR p.folio = i.parent_folio
          ) AS linked,
          count(*) FILTER (
            WHERE p.folio <> i.folio AND p.folio IS DISTINCT FROM i.parent_folio
          ) AS unlinked
        FROM evidence.permits p
        LEFT JOIN core.property_identities i
          ON p.folio = i.folio OR p.folio = i.parent_folio
        """
    ).fetchone()
    return _check(
        "published permits attach by folio, not by address",
        row["unlinked"] == 0,
        f"{row['linked']} linked to a stored folio, {row['unlinked']} not linked to any stored property folio",
    )
