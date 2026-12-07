"""API v1 endpoints for cities, regions, scoring, comparison, and sources."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from orunly.api.v1.schemas import (
    CityPackOut,
    CompareRequest,
    HealthResponse,
    MetricDefOut,
    MetricScoreBreakdownOut,
    MetricValueOut,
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
from orunly.packs.registry import get_city_pack, list_city_packs
from orunly.scoring.engine import score_regions

router = APIRouter()


def get_repository() -> RegionRepository:
    """Overridden by the application factory."""
    raise RuntimeError("Repository dependency not configured")


RepoDep = Annotated[RegionRepository, Depends(get_repository)]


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
