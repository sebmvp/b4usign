# Architecture

Official service → bronze JSON on disk, keyed by the hash of the original response → DuckDB Parquet for the records that fetch actually returned → PostgreSQL/PostGIS → FastAPI → React.

DuckDB standardizes the fetched rows and splits rejected identifiers out of the publish set. It does not hold the serving database. PostgreSQL is what the app reads. PostGIS holds parcel geometry, building footprints that matched a folio, and municipal polygons. A flood zone is a point sample, not a stored polygon.

A folio fetch is not a county extract. Upstream counts from `returnCountOnly` are layer totals. Local row counts are what this app stored.

Iceberg, Spark, Trino, Airflow, and a separate vector database are not used. They are not needed for a property-scoped fetch. A scheduler, if one is added later, has to call the same CLI commands. Nothing runs while the Mac is asleep.

Identity is the folio the person selected. A parent folio is stored beside it. Address similarity does not create a link. That decision is written to `ops.match_reviews`.

Ask This Property does not call a model by default. It classifies the question and answers from the findings already on the report, or it abstains. `BYS_USE_OLLAMA=1` may rewrite the answer. The rewrite is dropped if it cites an id that was not retrieved, or if it adds a claim the records do not support.
