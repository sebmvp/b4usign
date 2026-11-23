"""Freshness columns and a source freshness table.

Revision ID: 002_freshness
Revises: 001_initial
"""

from alembic import op

revision = "002_freshness"
down_revision = "001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        ALTER TABLE ops.ingest_runs
          ADD COLUMN IF NOT EXISTS upstream_count integer,
          ADD COLUMN IF NOT EXISTS source_edited_at timestamptz,
          ADD COLUMN IF NOT EXISTS scope text;

        CREATE TABLE IF NOT EXISTS ops.source_freshness (
          source_id text PRIMARY KEY,
          upstream_count integer,
          retrieved_count integer,
          accepted_count integer,
          rejected_count integer,
          published_count integer,
          last_attempt_at timestamptz,
          last_success_at timestamptz,
          last_status text NOT NULL,
          source_edited_at timestamptz,
          scope text NOT NULL,
          note text NOT NULL
        );
        """
    )


def downgrade() -> None:
    op.execute(
        """
        DROP TABLE IF EXISTS ops.source_freshness;
        ALTER TABLE ops.ingest_runs DROP COLUMN IF EXISTS scope;
        ALTER TABLE ops.ingest_runs DROP COLUMN IF EXISTS source_edited_at;
        ALTER TABLE ops.ingest_runs DROP COLUMN IF EXISTS upstream_count;
        """
    )
