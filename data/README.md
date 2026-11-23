Local data. Not committed.

- `bronze/<source_id>/<content_hash>/` — original service response. Not rewritten when the hash matches. A changed payload gets a new directory.
- `bronze/property_resolve/<run_id>/` — older combined snapshot from a property fetch. Still kept.
- `silver/<source_id>/<run_id>/` — DuckDB Parquet for that run. `accepted.parquet` and `rejected.parquet`, or `held` files, are the contract split.
- `silver/miami_permits/<run_id>/valid.parquet` — the permit file the publisher still reads. The contract copy for that run is under `standardized/`.
- `gold/` — reserved. The serving copy is PostgreSQL, not a file in this folder.
- `documents/` — not used. Private uploads are not enabled.
