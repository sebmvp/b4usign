from __future__ import annotations

import json
import sys
from pathlib import Path

from .config import DATA_ROOT
from .pipeline import resolve_property
from .quality import audit, format_audit
from .sources import BUILDINGS, FLOOD, GOLD_SET, MUNICIPALITIES, PA_POINTS, PA_POLYGONS, PERMITS


def main() -> None:
    command = sys.argv[1] if len(sys.argv) > 1 else "help"
    if command == "seed":
        failed = 0
        for item in GOLD_SET:
            print(f"resolving {item['folio']}  {item['label']}", flush=True)
            try:
                property_id = resolve_property(item["folio"])
            except Exception as exc:
                failed += 1
                print(f"failed {item['folio']}: {exc}", flush=True)
                continue
            print(f"loaded {property_id}", flush=True)
        raise SystemExit(failed)
    if command == "resolve" and len(sys.argv) > 2:
        print(resolve_property(sys.argv[2]))
        return
    if command == "audit":
        raise SystemExit(run_audit("--live" in sys.argv))
    if command == "parquet":
        target = sys.argv[2] if len(sys.argv) > 2 and not sys.argv[2].startswith("-") else None
        print(describe_parquet(target))
        return
    if command == "health":
        print(health())
        return
    if command == "replay" and len(sys.argv) > 3:
        from .capture import replay_bronze

        stats = replay_bronze(sys.argv[2], sys.argv[3], f"replay-{sys.argv[3][:12]}")
        print(json.dumps(stats))
        return
    if command == "create-reader":
        print(create_reader())
        return
    print(
        "usage: python -m bys.cli seed | resolve FOLIO | audit [--live] | "
        "parquet [PATH] | health | replay SOURCE HASH | create-reader"
    )
    raise SystemExit(2)


def health() -> str:
    from .db import connect

    conn = connect()
    try:
        row = conn.execute("SELECT PostGIS_Version() AS version").fetchone()
    finally:
        conn.close()
    return f"database ok postgis={row['version']}"


def run_audit(live: bool) -> int:
    from .db import connect

    conn = connect()
    try:
        if live:
            _record_upstream(conn)
            conn.commit()
        text = format_audit(audit(conn))
    finally:
        conn.close()
    print(text)
    failed = "\n[FAIL]" in f"\n{text}" or text.startswith("[FAIL]")
    return 1 if failed else 0


def _record_upstream(conn) -> None:
    from .arcgis import ArcGISClient

    layers = {
        "mdc_property_points": PA_POINTS,
        "mdc_property_polygons": PA_POLYGONS,
        "mdc_buildings": BUILDINGS,
        "mdc_municipalities": MUNICIPALITIES,
        "miami_permits": PERMITS,
        "mdc_fema_flood": FLOOD,
    }
    client = ArcGISClient(pause_s=0.05)
    try:
        for source_id, url in layers.items():
            info = client.layer_info(url)
            try:
                count = client.count(url)
            except Exception as exc:
                count = None
                print(f"upstream {source_id} count failed: {exc}", flush=True)
            conn.execute(
                """
                INSERT INTO ops.source_freshness (
                  source_id, upstream_count, last_attempt_at, last_status,
                  source_edited_at, scope, note
                ) VALUES (%s, %s, now(), 'succeeded', %s::timestamptz, 'layer-count',
                          'Upstream layer count from returnCountOnly. This is not a local extract.')
                ON CONFLICT (source_id) DO UPDATE SET
                  upstream_count = EXCLUDED.upstream_count,
                  source_edited_at = COALESCE(EXCLUDED.source_edited_at, ops.source_freshness.source_edited_at)
                """,
                (source_id, count, info.get("edited_at")),
            )
            print(f"upstream {source_id} count={count} edited={info.get('edited_at')}", flush=True)
    finally:
        client.close()


def describe_parquet(target: str | None) -> str:
    import duckdb

    paths = _parquet_paths(target)
    if not paths:
        return "no parquet files found"
    lines = []
    con = duckdb.connect()
    for path in paths:
        count = con.execute("SELECT count(*) FROM read_parquet(?)", [str(path)]).fetchone()[0]
        columns = con.execute("DESCRIBE SELECT * FROM read_parquet(?)", [str(path)]).fetchall()
        lines.append(f"{path}")
        lines.append(f"  rows {count}")
        lines.append("  columns " + ", ".join(f"{row[0]} {row[1]}" for row in columns))
        if count:
            preview = con.execute("SELECT * FROM read_parquet(?) LIMIT 1", [str(path)]).fetchone()
            lines.append(f"  preview {preview}")
    con.close()
    return "\n".join(lines)


def _parquet_paths(target: str | None) -> list[Path]:
    if target:
        path = Path(target)
        if path.is_file():
            return [path]
        root = path
    else:
        root = DATA_ROOT / "silver"
    if not root.exists():
        return []
    return sorted(root.rglob("*.parquet"))


def create_reader() -> str:
    import secrets

    from psycopg import sql

    from .config import REPO_ROOT
    from .db import connect

    env_path = REPO_ROOT / ".env"
    password = _env_value(env_path, "BYS_READER_PASSWORD")
    created = False
    if not password:
        password = secrets.token_urlsafe(18)
        created = True
        existing = env_path.read_text() if env_path.exists() else ""
        if existing and not existing.endswith("\n"):
            existing += "\n"
        env_path.write_text(existing + f"BYS_READER_PASSWORD={password}\n")
    conn = connect()
    try:
        conn.execute(
            """
            DO $$
            BEGIN
              IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'bys_reader') THEN
                CREATE ROLE bys_reader LOGIN;
              END IF;
            END
            $$
            """
        )
        conn.execute(sql.SQL("ALTER ROLE bys_reader PASSWORD {}").format(sql.Literal(password)))
        conn.execute("GRANT CONNECT ON DATABASE before_you_sign TO bys_reader")
        for schema in ("meta", "core", "evidence", "ops"):
            conn.execute(sql.SQL("GRANT USAGE ON SCHEMA {} TO bys_reader").format(sql.Identifier(schema)))
            conn.execute(
                sql.SQL("GRANT SELECT ON ALL TABLES IN SCHEMA {} TO bys_reader").format(sql.Identifier(schema))
            )
        conn.commit()
    finally:
        conn.close()
    where = "written to .env" if created else "already in .env"
    return f"bys_reader can SELECT on 127.0.0.1:5433/before_you_sign. Password {where}."


def _env_value(path: Path, key: str) -> str | None:
    if not path.exists():
        return None
    for line in path.read_text().splitlines():
        if line.startswith(f"{key}="):
            return line.split("=", 1)[1].strip() or None
    return None


if __name__ == "__main__":
    main()
