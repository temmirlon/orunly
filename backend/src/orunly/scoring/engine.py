"""Transparent min-max metric normalization, weighted scoring, and pros/cons extraction."""

from collections.abc import Mapping, Sequence

from orunly.core.constants import (
    CON_THRESHOLD_SCORE,
    PRO_THRESHOLD_SCORE,
    SCORE_NEUTRAL,
    SCORE_SCALE_MAX,
    SCORE_SCALE_MIN,
)
from orunly.domain.models import (
    MetricDef,
    MetricScoreBreakdown,
    MetricValue,
    RegionScore,
)


def normalize_metric(
    value: float,
    min_value: float,
    max_value: float,
    *,
    higher_is_better: bool,
) -> float:
    """Map raw value onto [0, 100] respecting metric direction."""
    if max_value <= min_value:
        return SCORE_NEUTRAL
    ratio = (value - min_value) / (max_value - min_value)
    clamped = max(0.0, min(1.0, ratio))
    directed = clamped if higher_is_better else (1.0 - clamped)
    return round(SCORE_SCALE_MIN + directed * (SCORE_SCALE_MAX - SCORE_SCALE_MIN), 1)


def score_regions(
    region_ids: Sequence[str],
    metric_defs: Mapping[str, MetricDef],
    all_values: Sequence[MetricValue],
    weights: Mapping[str, float],
) -> dict[str, RegionScore]:
    """Compute weighted scores and transparent pros/cons for each region."""
    values_by_metric: dict[str, list[float]] = {}
    values_by_region: dict[str, dict[str, MetricValue]] = {rid: {} for rid in region_ids}

    for mv in all_values:
        values_by_metric.setdefault(mv.metric_key, []).append(mv.value)
        if mv.region_id in values_by_region:
            values_by_region[mv.region_id][mv.metric_key] = mv

    bounds: dict[str, tuple[float, float]] = {
        key: (min(vals), max(vals)) for key, vals in values_by_metric.items() if vals
    }

    results: dict[str, RegionScore] = {}
    for rid in region_ids:
        region_vals = values_by_region[rid]
        breakdowns: list[MetricScoreBreakdown] = []
        total_weight = 0.0
        weighted_sum = 0.0
        pros: list[str] = []
        cons: list[str] = []

        for key, mdef in metric_defs.items():
            mv = region_vals.get(key)
            if mv is None or key not in bounds:
                continue
            weight = max(0.0, weights.get(key, weights.get(mdef.category.value, 1.0)))
            if weight == 0.0:
                continue
            min_v, max_v = bounds[key]
            norm = normalize_metric(mv.value, min_v, max_v, higher_is_better=mdef.higher_is_better)
            total_weight += weight
            weighted_sum += norm * weight
            breakdowns.append(
                MetricScoreBreakdown(
                    metric_key=key,
                    raw_value=mv.value,
                    normalized_score=norm,
                    weight=weight,
                    weighted_contribution=0.0,
                )
            )
            if norm >= PRO_THRESHOLD_SCORE:
                pros.append(key)
            elif norm <= CON_THRESHOLD_SCORE:
                cons.append(key)

        final_breakdowns: list[MetricScoreBreakdown] = []
        for item in breakdowns:
            contrib = (
                round((item.normalized_score * item.weight) / total_weight, 1)
                if total_weight > 0
                else 0.0
            )
            final_breakdowns.append(
                MetricScoreBreakdown(
                    metric_key=item.metric_key,
                    raw_value=item.raw_value,
                    normalized_score=item.normalized_score,
                    weight=item.weight,
                    weighted_contribution=contrib,
                )
            )

        total_score = round(weighted_sum / total_weight, 1) if total_weight > 0 else SCORE_NEUTRAL
        results[rid] = RegionScore(
            region_id=rid,
            total_score=total_score,
            breakdown=tuple(final_breakdowns),
            pros=tuple(pros),
            cons=tuple(cons),
        )

    return results
