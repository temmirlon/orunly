"""Pydantic response and request schemas for API v1."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class ErrorResponse(BaseModel):
    code: str
    message_key: str
    details: dict[str, Any] = Field(default_factory=dict)


class HealthResponse(BaseModel):
    status: str
    version: str
    districts_with_geometry: int


class SourceOut(BaseModel):
    id: str
    name: str
    url: str
    license: str
    attribution: str
    terms_status: str


class MetricDefOut(BaseModel):
    key: str
    category: str
    unit: str
    higher_is_better: bool
    decimals: int
    label_i18n: dict[str, str]
    description_i18n: dict[str, str]


class ScoreProfileOut(BaseModel):
    id: str
    name_i18n: dict[str, str]
    weights: dict[str, float]


class CityPackOut(BaseModel):
    city_id: str
    country_code: str
    name_i18n: dict[str, str]
    currency: str
    default_locale: str
    center_lat: float
    center_lon: float
    default_zoom: float
    metrics: list[MetricDefOut]
    profiles: list[ScoreProfileOut]
    sources: list[SourceOut]


class MetricValueOut(BaseModel):
    metric_key: str
    value: float
    period: str
    source_id: str
    fetched_at: datetime
    confidence: str
    data_kind: str


class MetricScoreBreakdownOut(BaseModel):
    metric_key: str
    raw_value: float
    normalized_score: float
    weight: float
    weighted_contribution: float


class RegionScoreOut(BaseModel):
    total_score: float
    breakdown: list[MetricScoreBreakdownOut]
    pros: list[str]
    cons: list[str]


class RegionFeatureOut(BaseModel):
    id: str
    level: str
    name_i18n: dict[str, str]
    center_lat: float
    center_lon: float
    external_ids: dict[str, str]
    geometry: dict[str, Any] | None
    metrics: dict[str, MetricValueOut]
    score: RegionScoreOut


class RegionsCollectionOut(BaseModel):
    city_id: str
    profile_id: str
    regions: list[RegionFeatureOut]


class CompareRequest(BaseModel):
    city_id: str
    region_ids: list[str]
    weights: dict[str, float] = Field(default_factory=dict)


class CustomScoreRequest(BaseModel):
    city_id: str
    weights: dict[str, float] = Field(default_factory=dict)


class ReverseFilterRequest(BaseModel):
    city_id: str = "de-by-munich"
    profile_id: str = "balanced"
    max_rent_eur_sqm: float | None = None
    min_transit_score: float | None = None
    min_green_space_pct: float | None = None
    min_amenities_15min: float | None = None
    anchor_id: str | None = None
    max_travel_minutes: int | None = None


class RadiusAnalysisOut(BaseModel):
    lat: float
    lon: float
    radius_m: int
    matched_region_id: str | None
    matched_region_name: str | None
    zensus_cells: int
    total_units: int
    avg_rent_2022_eur_sqm: float | None
    indexed_rent_2026_est_eur_sqm: float | None
    min_rent_2022_eur_sqm: float | None
    max_rent_2022_eur_sqm: float | None
    travel_minutes: dict[str, int]


class GeocodeHitOut(BaseModel):
    display_name: str
    lat: float
    lon: float
    region_id: str | None = None
    region_name: str | None = None
    source: str = "osm_nominatim"


class PointLookupOut(BaseModel):
    lat: float
    lon: float
    match_mode: str
    region: RegionFeatureOut | None = None


class AdvisorChatRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=1000)
    locale: str = "en"
    profile_id: str = "balanced"
    city_id: str = "de-by-munich"


class AdvisorChatResponse(BaseModel):
    answer: str
    mode: str
    model: str
    cited_sources: list[str]
    tools_used: list[str]
    disclaimer: str
    degraded_reason: str | None = None


class ListingAnalyzeRequest(BaseModel):
    text: str = Field(..., min_length=5, max_length=8000)
    url: str | None = None
    rent_eur: float | None = None
    area_sqm: float | None = None
    region_id: str | None = None
    city_id: str = "de-by-munich"
    profile_id: str = "balanced"


class ListingAnalyzeResponse(BaseModel):
    rent_eur: float | None
    area_sqm: float | None
    rooms: float | None
    postal_code: str | None
    portal: str | None
    price_per_sqm: float | None
    matched_region_id: str | None
    matched_region_name: str | None
    district_avg_rent_eur_sqm: float | None
    delta_pct: float | None
    verdict: str
    district_score: float | None
    pros: list[str]
    cons: list[str]


class SaveListingRequest(BaseModel):
    text: str = Field(..., min_length=5, max_length=8000)
    title: str | None = None
    url: str | None = None
    rent_eur: float | None = None
    area_sqm: float | None = None
    region_id: str | None = None
    city_id: str = "de-by-munich"


class SavedListingOut(BaseModel):
    id: str
    title: str
    url: str | None = None
    portal: str | None = None
    rent_eur: float | None = None
    area_sqm: float | None = None
    rooms: float | None = None
    postal_code: str | None = None
    price_per_sqm: float | None = None
    matched_region_id: str | None = None
    matched_region_name: str | None = None
    district_avg_rent_eur_sqm: float | None = None
    delta_pct: float | None = None
    verdict: str
    lat: float | None = None
    lon: float | None = None
    source_channel: str
    created_at: str


class DistrictAskingSummaryOut(BaseModel):
    avg_asking_eur_sqm: float
    count: int


class SavedListingsCollectionOut(BaseModel):
    listings: list[SavedListingOut]
    district_summary: dict[str, DistrictAskingSummaryOut]


class ImapSyncResponse(BaseModel):
    configured: bool
    imported: int
    skipped_duplicates: int
    message: str
