from __future__ import annotations

from pathlib import Path

import duckdb


def split_permits(jsonl_path: Path, valid_path: Path, rejected_path: Path) -> dict[str, int]:
    """DuckDB is the silver boundary: type checks and the publish/reject split."""
    valid_path.parent.mkdir(parents=True, exist_ok=True)
    if not jsonl_path.exists() or jsonl_path.stat().st_size == 0:
        return {"read": 0, "valid": 0, "rejected": 0}
    con = duckdb.connect()
    con.execute(
        "CREATE TABLE raw AS SELECT * FROM read_json_auto(?)",
        [str(jsonl_path)],
    )
    counts = con.execute(
        """
        SELECT
          count(*) AS read,
          count(*) FILTER (
            WHERE permit_number IS NOT NULL
              AND length(trim(permit_number)) > 0
              AND folio ~ '^[0-9]{13}$'
          ) AS valid,
          count(*) FILTER (
            WHERE permit_number IS NULL OR length(trim(permit_number)) = 0
          ) AS missing_number,
          count(*) FILTER (
            WHERE folio IS NULL OR folio !~ '^[0-9]{13}$'
          ) AS bad_folio
        FROM raw
        """
    ).fetchone()
    if counts[1]:
        con.execute(
            """
            COPY (
              SELECT * FROM raw
              WHERE permit_number IS NOT NULL
                AND length(trim(permit_number)) > 0
                AND folio ~ '^[0-9]{13}$'
            ) TO ? (FORMAT PARQUET)
            """,
            [str(valid_path)],
        )
    if counts[0] - counts[1]:
        con.execute(
            """
            COPY (
              SELECT *,
                CASE
                  WHEN permit_number IS NULL OR length(trim(permit_number)) = 0
                    THEN 'missing_permit_number'
                  WHEN folio IS NULL OR folio !~ '^[0-9]{13}$'
                    THEN 'invalid_folio'
                  ELSE 'rejected'
                END AS reason_code
              FROM raw
              WHERE NOT (
                permit_number IS NOT NULL
                AND length(trim(permit_number)) > 0
                AND folio ~ '^[0-9]{13}$'
              )
            ) TO ? (FORMAT PARQUET)
            """,
            [str(rejected_path)],
        )
    con.close()
    return {
        "read": int(counts[0]),
        "valid": int(counts[1]),
        "rejected": int(counts[0] - counts[1]),
        "missing_number": int(counts[2]),
        "bad_folio": int(counts[3]),
    }


def read_parquet(path: Path) -> list[dict]:
    if not path.exists() or path.stat().st_size == 0:
        return []
    con = duckdb.connect()
    cursor = con.execute("SELECT * FROM read_parquet(?)", [str(path)])
    columns = [item[0] for item in cursor.description]
    rows = [dict(zip(columns, row, strict=True)) for row in cursor.fetchall()]
    con.close()
    return rows


def write_standardized(
    source_id: str,
    run_id: str,
    accepted: list[dict],
    rejected: list[dict],
) -> dict[str, int]:
    """Write one run's Silver files. A different run keeps its own directory."""
    dest = Path(run_id) if Path(run_id).is_absolute() else _silver_dir(source_id, run_id)
    dest.mkdir(parents=True, exist_ok=True)
    _copy(accepted, dest / "accepted.parquet")
    _copy(rejected, dest / "rejected.parquet")
    return {"read": len(accepted) + len(rejected), "valid": len(accepted), "rejected": len(rejected)}


def _silver_dir(source_id: str, run_id: str) -> Path:
    from .config import DATA_ROOT

    return DATA_ROOT / "silver" / source_id / run_id


def _copy(rows: list[dict], path: Path) -> None:
    if not rows:
        if path.exists():
            path.unlink()
        return
    columns = list(rows[0].keys())
    # Folio columns stay text. DuckDB must not infer a number from digits.
    specs = []
    for name in columns:
        if "folio" in name or name in {"raw_json", "reason_code", "source_id", "source_record_id"}:
            specs.append(f"{name} VARCHAR")
        elif name in {"queried_lon", "queried_lat", "elevation"}:
            specs.append(f"{name} DOUBLE")
        elif name in {"has_polygon"}:
            specs.append(f"{name} BOOLEAN")
        else:
            specs.append(f"{name} VARCHAR")
    con = duckdb.connect()
    con.execute(f"CREATE TABLE staged ({', '.join(specs)})")
    placeholders = ", ".join(["?"] * len(columns))
    values = []
    for row in rows:
        item = []
        for name in columns:
            value = row.get(name)
            if name in {"queried_lon", "queried_lat", "elevation"}:
                item.append(None if value is None else float(value))
            elif name == "has_polygon":
                item.append(bool(value))
            elif value is None:
                item.append(None)
            else:
                item.append(str(value))
        values.append(tuple(item))
    con.executemany(f"INSERT INTO staged VALUES ({placeholders})", values)
    con.execute("COPY staged TO ? (FORMAT PARQUET)", [str(path)])
    con.close()
