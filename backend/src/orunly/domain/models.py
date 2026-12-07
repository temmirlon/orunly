"""Domain-neutral entities for regions, metrics, sources, and scoring."""

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from typing import Any


class RegionLevel(StrEnum):
    COUNTRY = "country"
    STATE = "state"
    CITY = "city"
    DISTRICT = "district"
    NEIGHBORHOOD = "neighborhood"


class MetricCategory(StrEnum):
    PRICES = "prices"
    TRANSIT = "transit"
    EDUCATION = "education"
    INFRASTRUCTURE = "infrastructure"
    ENVIRONMENT = "environment"
    DEMOGRAPHICS = "demographics"


class ConfidenceLevel(StrEnum):
    OFFICIAL = "official"
    STATISTICAL = "statistical"
    ESTIMATE = "estimate"


class TermsStatus(StrEnum):
    VERIFIED_OPEN = "verified_open"
    USER_PRIVATE = "user_private"
    RESTRICTED = "restricted"


@dataclass(frozen=True, slots=True)
class Source:
    id: str
    name: str
    url: str
    license: str
    attribution: str
    terms_status: TermsStatus


@dataclass(frozen=True, slots=True)
class MetricDef:
    key: str
    category: MetricCategory
    unit: str
    higher_is_better: bool
    label_i18n: dict[str, str]
    description_i18n: dict[str, str]
    decimals: int = 1


@dataclass(frozen=True, slots=True)
class MetricValue:
    region_id: str
    metric_key: str
    value: float
    period: str
    source_id: str
    fetched_at: datetime
    confidence: ConfidenceLevel
    data_kind: str = "statistics"


@dataclass(frozen=True, slots=True)
class Region:
    id: str
    country_code: str
    level: RegionLevel
    parent_id: str | None
    name_i18n: dict[str, str]
    center_lat: float
    center_lon: float
    geometry: dict[str, Any] | None = None
    external_ids: dict[str, str] = field(default_factory=dict[str, str])


@dataclass(frozen=True, slots=True)
class ScoreProfile:
    id: str
    name_i18n: dict[str, str]
    weights: dict[str, float]


@dataclass(frozen=True, slots=True)
class MetricScoreBreakdown:
    metric_key: str
    raw_value: float
    normalized_score: float
    weight: float
    weighted_contribution: float


@dataclass(frozen=True, slots=True)
class RegionScore:
    region_id: str
    total_score: float
    breakdown: tuple[MetricScoreBreakdown, ...]
    pros: tuple[str, ...]
    cons: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class CityPack:
    city_id: str
    country_code: str
    name_i18n: dict[str, str]
    currency: str
    default_locale: str
    center_lat: float
    center_lon: float
    default_zoom: float
    sources: tuple[Source, ...]
    metrics: tuple[MetricDef, ...]
    default_profiles: tuple[ScoreProfile, ...]
