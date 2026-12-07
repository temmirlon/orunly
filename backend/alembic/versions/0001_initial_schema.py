"""Initial PostGIS schema for orunly.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-07
"""

from collections.abc import Sequence

from alembic import op
import geoalchemy2
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0001_initial_schema"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS postgis")

    op.create_table(
        "source",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("url", sa.Text(), nullable=False),
        sa.Column("license", sa.String(64), nullable=False),
        sa.Column("attribution", sa.Text(), nullable=False),
        sa.Column("terms_status", sa.String(32), nullable=False),
    )

    op.create_table(
        "region",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("country_code", sa.String(8), nullable=False),
        sa.Column("level", sa.String(32), nullable=False),
        sa.Column("parent_id", sa.String(64), sa.ForeignKey("region.id", ondelete="SET NULL")),
        sa.Column("name_i18n", postgresql.JSONB(), nullable=False),
        sa.Column("center_lat", sa.Float(), nullable=False),
        sa.Column("center_lon", sa.Float(), nullable=False),
        sa.Column("geometry", geoalchemy2.Geometry("GEOMETRY", srid=4326), nullable=True),
        sa.Column("external_ids", postgresql.JSONB(), nullable=False),
    )
    op.create_index("ix_region_country_code", "region", ["country_code"])
    op.create_index("ix_region_level", "region", ["level"])
    op.create_index("ix_region_parent_id", "region", ["parent_id"])

    op.create_table(
        "metric_def",
        sa.Column("key", sa.String(64), primary_key=True),
        sa.Column("category", sa.String(32), nullable=False),
        sa.Column("unit", sa.String(32), nullable=False),
        sa.Column("higher_is_better", sa.Boolean(), nullable=False),
        sa.Column("decimals", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("label_i18n", postgresql.JSONB(), nullable=False),
        sa.Column("description_i18n", postgresql.JSONB(), nullable=False),
    )

    op.create_table(
        "metric_value",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "region_id",
            sa.String(64),
            sa.ForeignKey("region.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "metric_key",
            sa.String(64),
            sa.ForeignKey("metric_def.key", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("value", sa.Float(), nullable=False),
        sa.Column("period", sa.String(32), nullable=False),
        sa.Column(
            "source_id",
            sa.String(64),
            sa.ForeignKey("source.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("fetched_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("confidence", sa.String(32), nullable=False),
        sa.Column("data_kind", sa.String(32), nullable=False, server_default="statistics"),
    )
    op.create_index(
        "ix_metric_value_region_metric",
        "metric_value",
        ["region_id", "metric_key"],
        unique=True,
    )

    op.create_table(
        "score_profile",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("name_i18n", postgresql.JSONB(), nullable=False),
        sa.Column("weights", postgresql.JSONB(), nullable=False),
    )

    op.create_table(
        "ingestion_run",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "source_id",
            sa.String(64),
            sa.ForeignKey("source.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("stats", postgresql.JSONB(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("ingestion_run")
    op.drop_table("score_profile")
    op.drop_table("metric_value")
    op.drop_table("metric_def")
    op.drop_table("region")
    op.drop_table("source")
