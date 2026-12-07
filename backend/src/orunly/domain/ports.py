"""Hexagonal ports (Protocols) implemented by outer adapters."""

from collections.abc import Sequence
from typing import Protocol

from orunly.domain.models import MetricDef, MetricValue, Region, Source


class RegionRepository(Protocol):
    def list_regions(self, city_id: str) -> Sequence[Region]: ...

    def get_region(self, region_id: str) -> Region | None: ...

    def list_metric_values(self, city_id: str) -> Sequence[MetricValue]: ...

    def list_region_metrics(self, region_id: str) -> Sequence[MetricValue]: ...

    def list_metric_defs(self, city_id: str) -> Sequence[MetricDef]: ...

    def list_sources(self, city_id: str) -> Sequence[Source]: ...


class DataSource(Protocol):
    """Ingestion adapter contract: fetch -> normalize -> load."""

    @property
    def source_id(self) -> str: ...

    async def run(self) -> int: ...
