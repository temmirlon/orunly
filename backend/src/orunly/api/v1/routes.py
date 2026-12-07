"""API v1 endpoints for cities, regions, scoring, comparison, and sources."""

import json
from pathlib import Path
from typing import Annotated, Any, cast

from fastapi import APIRouter, Depends, Query

from orunly.ai.advisor import LocationAdvisor
from orunly.api.v1.schemas import (
    AdvisorChatRequest,
    AdvisorChatResponse,
    CityPackOut,
    CompareRequest,
    CustomScoreRequest,
    GeocodeHitOut,
    HealthResponse,
    ListingAnalyzeRequest,
    ListingAnalyzeResponse,
    MetricDefOut,
    MetricScoreBreakdownOut,
    MetricValueOut,
    PointLookupOut,
    RegionFeatureOut,
    RegionsCollectionOut,
    RegionScoreOut,
    ScoreProfileOut,
    SourceOut,
)
from orunly.core.constants import (
    APP_VERSION,
    MAX_COMPARE_REGIONS,
    MIN_COMPARE_REGIONS,
    MUNICH_CITY_ID,
)
from orunly.core.errors import InvalidComparisonError, RegionNotFoundError
from orunly.domain.models import MetricValue, Region, RegionScore
from orunly.domain.ports import RegionRepository
from orunly.geo.geocoder import Geocoder
from orunly.geo.spatial import find_region_for_point
from orunly.ingestion.listing_parser import analyze_listing
from orunly.ingestion.zensus2022 import RENT_GRID_FILENAME
from orunly.packs.registry import get_city_pack, list_city_packs
from orunly.scoring.engine import score_regions

router = APIRouter()


def get_repository() -> RegionRepository:
    """Overridden by the application factory."""
    raise RuntimeError("Repository dependency not configured")


def get_geocoder() -> Geocoder:
    """Overridden by the application factory."""
    raise RuntimeError("Geocoder dependency not configured")


def get_advisor() -> LocationAdvisor:
    """Overridden by the application factory."""
    raise RuntimeError("Advisor dependency not configured")


def get_data_dir() -> Path:
    """Overridden by the application factory."""
    raise RuntimeError("Data dir dependency not configured")


RepoDep = Annotated[RegionRepository, Depends(get_repository)]
GeocoderDep = Annotated[Geocoder, Depends(get_geocoder)]
AdvisorDep = Annotated[LocationAdvisor, Depends(get_advisor)]
DataDirDep = Annotated[Path, Depends(get_data_dir)]


def _to_region_out(
    region: Region,
    region_metrics: list[MetricValue],
    score: RegionScore,
) -> RegionFeatureOut:
    return RegionFeatureOut(
        id=region.id,
        level=region.level.value,
        name_i18n=region.name_i18n,
        center_lat=region.center_lat,
        center_lon=region.center_lon,
        external_ids=region.external_ids,
        geometry=region.geometry,
        metrics={
            mv.metric_key: MetricValueOut(
                metric_key=mv.metric_key,
                value=mv.value,
                period=mv.period,
                source_id=mv.source_id,
                fetched_at=mv.fetched_at,
                confidence=mv.confidence.value,
                data_kind=mv.data_kind,
            )
            for mv in region_metrics
        },
        score=RegionScoreOut(
            total_score=score.total_score,
            breakdown=[
                MetricScoreBreakdownOut(
                    metric_key=b.metric_key,
                    raw_value=b.raw_value,
                    normalized_score=b.normalized_score,
                    weight=b.weight,
                    weighted_contribution=b.weighted_contribution,
                )
                for b in score.breakdown
            ],
            pros=list(score.pros),
            cons=list(score.cons),
        ),
    )


@router.get("/health", response_model=HealthResponse)
def health(repo: RepoDep) -> HealthResponse:
    regions = repo.list_regions(MUNICH_CITY_ID)
    with_geom = sum(1 for r in regions if r.geometry is not None)
    return HealthResponse(status="ok", version=APP_VERSION, districts_with_geometry=with_geom)


@router.get("/cities", response_model=list[CityPackOut])
def get_cities() -> list[CityPackOut]:
    packs = list_city_packs()
    return [
        CityPackOut(
            city_id=p.city_id,
            country_code=p.country_code,
            name_i18n=p.name_i18n,
            currency=p.currency,
            default_locale=p.default_locale,
            center_lat=p.center_lat,
            center_lon=p.center_lon,
            default_zoom=p.default_zoom,
            metrics=[
                MetricDefOut(
                    key=m.key,
                    category=m.category.value,
                    unit=m.unit,
                    higher_is_better=m.higher_is_better,
                    decimals=m.decimals,
                    label_i18n=m.label_i18n,
                    description_i18n=m.description_i18n,
                )
                for m in p.metrics
            ],
            profiles=[
                ScoreProfileOut(id=pr.id, name_i18n=pr.name_i18n, weights=pr.weights)
                for pr in p.default_profiles
            ],
            sources=[
                SourceOut(
                    id=s.id,
                    name=s.name,
                    url=s.url,
                    license=s.license,
                    attribution=s.attribution,
                    terms_status=s.terms_status.value,
                )
                for s in p.sources
            ],
        )
        for p in packs
    ]


@router.get("/regions", response_model=RegionsCollectionOut)
def list_regions(
    repo: RepoDep,
    city_id: str = Query(default=MUNICH_CITY_ID),
    profile_id: str = Query(default="balanced"),
) -> RegionsCollectionOut:
    pack = get_city_pack(city_id)
    if pack is None:
        raise RegionNotFoundError(city_id)

    regions = list(repo.list_regions(city_id))
    all_values = list(repo.list_metric_values(city_id))
    metric_defs = {m.key: m for m in repo.list_metric_defs(city_id)}

    profile = next(
        (p for p in pack.default_profiles if p.id == profile_id),
        pack.default_profiles[0],
    )
    scores = score_regions([r.id for r in regions], metric_defs, all_values, profile.weights)

    by_region: dict[str, list[MetricValue]] = {}
    for mv in all_values:
        by_region.setdefault(mv.region_id, []).append(mv)

    return RegionsCollectionOut(
        city_id=city_id,
        profile_id=profile.id,
        regions=[_to_region_out(r, by_region.get(r.id, []), scores[r.id]) for r in regions],
    )


@router.get("/regions/{region_id}", response_model=RegionFeatureOut)
def get_region_detail(
    region_id: str,
    repo: RepoDep,
    profile_id: str = Query(default="balanced"),
) -> RegionFeatureOut:
    region = repo.get_region(region_id)
    if region is None or region.parent_id is None:
        raise RegionNotFoundError(region_id)
    pack = get_city_pack(region.parent_id)
    if pack is None:
        raise RegionNotFoundError(region_id)

    all_regions = list(repo.list_regions(region.parent_id))
    all_values = list(repo.list_metric_values(region.parent_id))
    metric_defs = {m.key: m for m in repo.list_metric_defs(region.parent_id)}
    profile = next(
        (p for p in pack.default_profiles if p.id == profile_id),
        pack.default_profiles[0],
    )
    scores = score_regions([r.id for r in all_regions], metric_defs, all_values, profile.weights)

    return _to_region_out(region, list(repo.list_region_metrics(region_id)), scores[region_id])


@router.post("/regions/compare", response_model=list[RegionFeatureOut])
def compare_regions(
    body: CompareRequest,
    repo: RepoDep,
) -> list[RegionFeatureOut]:
    unique_ids = list(dict.fromkeys(body.region_ids))
    if not (MIN_COMPARE_REGIONS <= len(unique_ids) <= MAX_COMPARE_REGIONS):
        raise InvalidComparisonError(MIN_COMPARE_REGIONS, MAX_COMPARE_REGIONS, len(unique_ids))

    pack = get_city_pack(body.city_id)
    if pack is None:
        raise RegionNotFoundError(body.city_id)

    all_regions = list(repo.list_regions(body.city_id))
    all_values = list(repo.list_metric_values(body.city_id))
    metric_defs = {m.key: m for m in repo.list_metric_defs(body.city_id)}
    weights = body.weights or pack.default_profiles[0].weights
    scores = score_regions([r.id for r in all_regions], metric_defs, all_values, weights)

    out: list[RegionFeatureOut] = []
    for rid in unique_ids:
        region = repo.get_region(rid)
        if region is None:
            raise RegionNotFoundError(rid)
        out.append(_to_region_out(region, list(repo.list_region_metrics(rid)), scores[rid]))
    return out


@router.post("/regions/score", response_model=RegionsCollectionOut)
def score_with_custom_weights(
    body: CustomScoreRequest,
    repo: RepoDep,
) -> RegionsCollectionOut:
    pack = get_city_pack(body.city_id)
    if pack is None:
        raise RegionNotFoundError(body.city_id)

    regions = list(repo.list_regions(body.city_id))
    all_values = list(repo.list_metric_values(body.city_id))
    metric_defs = {m.key: m for m in repo.list_metric_defs(body.city_id)}
    weights = body.weights or pack.default_profiles[0].weights
    scores = score_regions([r.id for r in regions], metric_defs, all_values, weights)

    by_region: dict[str, list[MetricValue]] = {}
    for mv in all_values:
        by_region.setdefault(mv.region_id, []).append(mv)

    return RegionsCollectionOut(
        city_id=body.city_id,
        profile_id="custom",
        regions=[_to_region_out(r, by_region.get(r.id, []), scores[r.id]) for r in regions],
    )


@router.get("/geo/lookup", response_model=PointLookupOut)
def geo_point_lookup(
    repo: RepoDep,
    lat: float = Query(..., ge=-90.0, le=90.0),
    lon: float = Query(..., ge=-180.0, le=180.0),
    city_id: str = Query(default=MUNICH_CITY_ID),
    profile_id: str = Query(default="balanced"),
) -> PointLookupOut:
    pack = get_city_pack(city_id)
    if pack is None:
        raise RegionNotFoundError(city_id)

    regions = list(repo.list_regions(city_id))
    region, match_mode = find_region_for_point(lat, lon, regions)
    if region is None:
        return PointLookupOut(lat=lat, lon=lon, match_mode=match_mode, region=None)

    all_values = list(repo.list_metric_values(city_id))
    metric_defs = {m.key: m for m in repo.list_metric_defs(city_id)}
    profile = next(
        (p for p in pack.default_profiles if p.id == profile_id),
        pack.default_profiles[0],
    )
    scores = score_regions([r.id for r in regions], metric_defs, all_values, profile.weights)
    return PointLookupOut(
        lat=lat,
        lon=lon,
        match_mode=match_mode,
        region=_to_region_out(region, list(repo.list_region_metrics(region.id)), scores[region.id]),
    )


@router.get("/geo/search", response_model=list[GeocodeHitOut])
async def geo_search_address(
    repo: RepoDep,
    geocoder: GeocoderDep,
    q: str = Query(..., min_length=2, max_length=160),
    city_id: str = Query(default=MUNICH_CITY_ID),
) -> list[GeocodeHitOut]:
    regions = list(repo.list_regions(city_id))
    hits = await geocoder.search(q, limit=5)
    results: list[GeocodeHitOut] = []
    for hit in hits:
        region, _mode = find_region_for_point(hit.lat, hit.lon, regions)
        results.append(
            GeocodeHitOut(
                display_name=hit.display_name,
                lat=hit.lat,
                lon=hit.lon,
                region_id=region.id if region else None,
                region_name=region.name_i18n.get("de") if region else None,
                source=hit.source,
            )
        )
    return results


@router.post("/ai/chat", response_model=AdvisorChatResponse)
async def ai_chat(
    body: AdvisorChatRequest,
    advisor: AdvisorDep,
) -> AdvisorChatResponse:
    reply = await advisor.ask(
        body.question,
        locale=body.locale,
        profile_id=body.profile_id,
        city_id=body.city_id,
    )
    return AdvisorChatResponse(
        answer=reply.answer,
        mode=reply.mode,
        model=reply.model,
        cited_sources=list(reply.cited_sources),
        tools_used=list(reply.tools_used),
        disclaimer=reply.disclaimer,
        degraded_reason=reply.degraded_reason,
    )


@router.post("/listings/analyze", response_model=ListingAnalyzeResponse)
def analyze_pasted_listing(
    body: ListingAnalyzeRequest,
    repo: RepoDep,
) -> ListingAnalyzeResponse:
    result = analyze_listing(
        text=body.text,
        repo=repo,
        url=body.url,
        rent_eur_override=body.rent_eur,
        area_sqm_override=body.area_sqm,
        region_id_override=body.region_id,
        city_id=body.city_id,
        profile_id=body.profile_id,
    )
    return ListingAnalyzeResponse(
        rent_eur=result.parsed.rent_eur,
        area_sqm=result.parsed.area_sqm,
        rooms=result.parsed.rooms,
        postal_code=result.parsed.postal_code,
        portal=result.parsed.portal,
        price_per_sqm=result.price_per_sqm,
        matched_region_id=result.matched_region_id,
        matched_region_name=result.matched_region_name,
        district_avg_rent_eur_sqm=result.district_avg_rent_eur_sqm,
        delta_pct=result.delta_pct,
        verdict=result.verdict,
        district_score=result.district_score,
        pros=list(result.pros),
        cons=list(result.cons),
    )


@router.get("/layers/rent-grid")
def get_rent_grid_layer(
    data_dir: DataDirDep,
    city_id: str = Query(default=MUNICH_CITY_ID),
) -> dict[str, Any]:
    """Return official Destatis Zensus 2022 100m rent grid GeoJSON when ingested."""
    if city_id != MUNICH_CITY_ID:
        return {"type": "FeatureCollection", "features": []}
    path = data_dir / RENT_GRID_FILENAME
    if not path.is_file():
        return {"type": "FeatureCollection", "features": []}
    return cast(dict[str, Any], json.loads(path.read_text(encoding="utf-8")))
