"""PostGIS-backed RegionRepository adapter using SQLAlchemy 2.x."""

import json
from collections.abc import Sequence
from typing import Any

from sqlalchemy import Engine, create_engine, func, select
from sqlalchemy.orm import Session

from orunly.domain.models import (
    ConfidenceLevel,
    MetricCategory,
    MetricDef,
    MetricValue,
    Region,
    RegionLevel,
    Source,
    TermsStatus,
)
from orunly.geo.db_models import MetricDefORM, MetricValueORM, RegionORM, SourceORM


class PostGISRegionRepository:
    """Implements ``RegionRepository`` over PostgreSQL + PostGIS."""

    def __init__(self, database_url: str) -> None:
        self._engine: Engine = create_engine(database_url, pool_pre_ping=True)

    @property
    def engine(self) -> Engine:
        return self._engine

    def list_regions(self, city_id: str) -> Sequence[Region]:
        with Session(self._engine) as session:
            stmt = select(
                RegionORM,
                func.ST_AsGeoJSON(RegionORM.geometry).label("geom_json"),
            ).where(RegionORM.parent_id == city_id)
            rows = session.execute(stmt).all()
            return [self._to_region(row[0], row[1]) for row in rows]

    def get_region(self, region_id: str) -> Region | None:
        with Session(self._engine) as session:
            stmt = select(
                RegionORM,
                func.ST_AsGeoJSON(RegionORM.geometry).label("geom_json"),
            ).where(RegionORM.id == region_id)
            row = session.execute(stmt).first()
            if row is None:
                return None
            return self._to_region(row[0], row[1])

    def list_metric_values(self, city_id: str) -> Sequence[MetricValue]:
        with Session(self._engine) as session:
            stmt = (
                select(MetricValueORM)
                .join(RegionORM, MetricValueORM.region_id == RegionORM.id)
                .where(RegionORM.parent_id == city_id)
            )
            return [self._to_metric_value(m) for m in session.scalars(stmt).all()]

    def list_region_metrics(self, region_id: str) -> Sequence[MetricValue]:
        with Session(self._engine) as session:
            stmt = select(MetricValueORM).where(MetricValueORM.region_id == region_id)
            return [self._to_metric_value(m) for m in session.scalars(stmt).all()]

    def list_metric_defs(self, city_id: str) -> Sequence[MetricDef]:
        del city_id
        with Session(self._engine) as session:
            rows = session.scalars(select(MetricDefORM)).all()
            return [
                MetricDef(
                    key=m.key,
                    category=MetricCategory(m.category),
                    unit=m.unit,
                    higher_is_better=m.higher_is_better,
                    label_i18n=m.label_i18n,
                    description_i18n=m.description_i18n,
                    decimals=m.decimals,
                )
                for m in rows
            ]

    def list_sources(self, city_id: str) -> Sequence[Source]:
        del city_id
        with Session(self._engine) as session:
            rows = session.scalars(select(SourceORM)).all()
            return [
                Source(
                    id=s.id,
                    name=s.name,
                    url=s.url,
                    license=s.license,
                    attribution=s.attribution,
                    terms_status=TermsStatus(s.terms_status),
                )
                for s in rows
            ]

    @staticmethod
    def _to_region(row: RegionORM, geom_json: str | None) -> Region:
        geom: dict[str, Any] | None = json.loads(geom_json) if geom_json else None
        return Region(
            id=row.id,
            country_code=row.country_code,
            level=RegionLevel(row.level),
            parent_id=row.parent_id,
            name_i18n=row.name_i18n,
            center_lat=row.center_lat,
            center_lon=row.center_lon,
            geometry=geom,
            external_ids=row.external_ids,
        )

    @staticmethod
    def _to_metric_value(row: MetricValueORM) -> MetricValue:
        return MetricValue(
            region_id=row.region_id,
            metric_key=row.metric_key,
            value=row.value,
            period=row.period,
            source_id=row.source_id,
            fetched_at=row.fetched_at,
            confidence=ConfidenceLevel(row.confidence),
            data_kind=row.data_kind,
        )
