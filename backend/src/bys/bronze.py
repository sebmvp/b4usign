from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .config import DATA_ROOT
from .hashing import content_hash


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def write_bronze(
    source_id: str,
    run_id: str,
    pages: list[dict[str, Any]],
    query_text: str,
) -> tuple[Path, str]:
    dest = DATA_ROOT / "bronze" / source_id / run_id
    dest.mkdir(parents=True, exist_ok=True)
    hasher_parts: list[str] = []
    for index, page in enumerate(pages):
        raw = json.dumps(page, sort_keys=True, separators=(",", ":"), default=str)
        path = dest / f"page_{index:04d}.json"
        path.write_text(raw)
        hasher_parts.append(content_hash(raw))
    manifest = {
        "source_id": source_id,
        "run_id": run_id,
        "query": query_text,
        "pages": len(pages),
        "retrieved_at": utcnow().isoformat(),
    }
    (dest / "manifest.json").write_text(json.dumps(manifest, indent=2))
    return dest, content_hash(hasher_parts)


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w") as handle:
        for row in rows:
            handle.write(json.dumps(row, default=str) + "\n")


def archive_response(
    source_id: str,
    *,
    endpoint: str,
    params: dict[str, Any],
    payload: Any,
    run_id: str,
    record_count: int,
    source_edited_at: str | None = None,
    schema_meta: dict[str, Any] | None = None,
) -> tuple[Path, str, bool]:
    """Store one original response. The same hash is not rewritten.

    A later run that sees the same payload appends a run line. A changed
    payload gets a new directory. Historical response.json files stay put.
    """
    digest = content_hash(payload)
    dest = DATA_ROOT / "bronze" / source_id / digest
    response_path = dest / "response.json"
    created = not response_path.exists()
    if created:
        dest.mkdir(parents=True, exist_ok=True)
        response_path.write_text(
            json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
        )
        manifest = {
            "source_id": source_id,
            "endpoint": endpoint,
            "params": params,
            "content_hash": digest,
            "record_count": record_count,
            "retrieved_at": utcnow().isoformat(),
            "source_edited_at": source_edited_at,
            "schema": schema_meta or {},
            "run_id": run_id,
        }
        (dest / "manifest.json").write_text(json.dumps(manifest, indent=2, default=str))
    run_line = {
        "run_id": run_id,
        "retrieved_at": utcnow().isoformat(),
        "record_count": record_count,
        "source_edited_at": source_edited_at,
    }
    with (dest / "runs.jsonl").open("a") as handle:
        handle.write(json.dumps(run_line) + "\n")
    return dest, digest, created
