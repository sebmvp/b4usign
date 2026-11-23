"""Archive an original response and write the matching Silver split."""

from __future__ import annotations

from typing import Any

from .bronze import archive_response
from .contracts import CONTRACTS
from .silver import write_standardized


def keep_pages(
    source_id: str,
    endpoint: str,
    raw_pages: list[dict[str, Any]],
    run_id: str,
    info: dict[str, Any] | None = None,
) -> tuple[str, int]:
    info = info or {}
    features = []
    for item in raw_pages:
        features.extend((item.get("payload") or {}).get("features") or [])
    _path, digest, _created = archive_response(
        source_id,
        endpoint=endpoint,
        params={"page_count": len(raw_pages)},
        payload=raw_pages,
        run_id=run_id,
        record_count=len(features),
        source_edited_at=info.get("edited_at"),
        schema_meta={
            "name": info.get("name"),
            "fields": info.get("fields") or [],
            "max_record_count": info.get("max_record_count"),
        },
    )
    return digest, len(features)


def standardize(source_id: str, run_id: str, records: list[dict[str, Any]]) -> dict[str, int]:
    accepted, rejected = CONTRACTS[source_id]["split"](records)
    return write_standardized(source_id, run_id, accepted, rejected)


def replay_bronze(source_id: str, digest: str, run_id: str) -> dict[str, int]:
    import json

    from .config import DATA_ROOT

    payload = json.loads((DATA_ROOT / "bronze" / source_id / digest / "response.json").read_text())
    return standardize(source_id, run_id, _records(payload))


def _records(payload: Any) -> list[dict[str, Any]]:
    if isinstance(payload, dict) and payload.get("error") and "features" not in payload:
        return []
    if isinstance(payload, dict) and "features" in payload:
        return list(payload.get("features") or [])
    if isinstance(payload, list) and payload and isinstance(payload[0], dict) and "payload" in payload[0]:
        records: list[dict[str, Any]] = []
        for item in payload:
            records.extend((item.get("payload") or {}).get("features") or [])
        return records
    if isinstance(payload, list):
        return payload
    return []
