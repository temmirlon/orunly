"""SQLAlchemy 2.x + PostGIS ORM models matching TZ section 4.3."""

from datetime import datetime
from typing import Any

from geoalchemy2 import Geometry
from sqlalchemy import DateTime, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class SourceORM(Base):
    __tablename__ = "source"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    url: Mapped[str] = mapped_column(Text, nullable=False)
    license: Mapped[str] = mapped_column(String(64), nullable=False)
    attribution: Mapped[str] = mapped_column(Text, nullable=False)
    terms_status: Mapped[str] = mapped_column(String(32), nullable=False)


class RegionORM(Base):
    __tablename__ = "region"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    country_code: Mapped[str] = mapped_column(String(8), nullable=False, index=True)
    level: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    parent_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("region.id", ondelete="SET NULL"), nullable=True, index=True
    )
    name_i18n: Mapped[dict[str, str]] = mapped_column(JSONB, nullable=False)
    center_lat: Mapped[float] = mapped_column(Float, nullable=False)
    center_lon: Mapped[float] = mapped_column(Float, nullable=False)
    geometry: Mapped[Any] = mapped_column(Geometry("GEOMETRY", srid=4326), nullable=True)
    external_ids: Mapped[dict[str, str]] = mapped_column(JSONB, nullable=False, default=dict)


class MetricDefORM(Base):
    __tablename__ = "metric_def"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    category: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    unit: Mapped[str] = mapped_column(String(32), nullable=False)
    higher_is_better: Mapped[bool] = mapped_column(nullable=False)
    decimals: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    label_i18n: Mapped[dict[str, str]] = mapped_column(JSONB, nullable=False)
    description_i18n: Mapped[dict[str, str]] = mapped_column(JSONB, nullable=False)


class MetricValueORM(Base):
    __tablename__ = "metric_value"
    __table_args__ = (
        Index("ix_metric_value_region_metric", "region_id", "metric_key", unique=True),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    region_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("region.id", ondelete="CASCADE"), nullable=False, index=True
    )
    metric_key: Mapped[str] = mapped_column(
        String(64), ForeignKey("metric_def.key", ondelete="CASCADE"), nullable=False, index=True
    )
    value: Mapped[float] = mapped_column(Float, nullable=False)
    period: Mapped[str] = mapped_column(String(32), nullable=False)
    source_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("source.id", ondelete="RESTRICT"), nullable=False
    )
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    confidence: Mapped[str] = mapped_column(String(32), nullable=False)
    data_kind: Mapped[str] = mapped_column(String(32), nullable=False, default="statistics")


class ScoreProfileORM(Base):
    __tablename__ = "score_profile"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name_i18n: Mapped[dict[str, str]] = mapped_column(JSONB, nullable=False)
    weights: Mapped[dict[str, float]] = mapped_column(JSONB, nullable=False)


class IngestionRunORM(Base):
    __tablename__ = "ingestion_run"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    source_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("source.id", ondelete="CASCADE"), nullable=False, index=True
    )
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    stats: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
