"""Unit tests for the transparent scoring engine."""

from datetime import UTC, datetime

from orunly.domain.models import ConfidenceLevel, MetricCategory, MetricDef, MetricValue
from orunly.scoring.engine import normalize_metric, score_regions


def test_normalize_metric_respects_direction() -> None:
    assert normalize_metric(10.0, 10.0, 20.0, higher_is_better=True) == 0.0
    assert normalize_metric(20.0, 10.0, 20.0, higher_is_better=True) == 100.0
    assert normalize_metric(10.0, 10.0, 20.0, higher_is_better=False) == 100.0
    assert normalize_metric(20.0, 10.0, 20.0, higher_is_better=False) == 0.0
    assert normalize_metric(15.0, 15.0, 15.0, higher_is_better=True) == 50.0


def test_score_regions_weights_and_pros_cons() -> None:
    now = datetime(2026, 12, 7, tzinfo=UTC)
    defs = {
        "rent": MetricDef(
            key="rent",
            category=MetricCategory.PRICES,
            unit="€/m²",
            higher_is_better=False,
            label_i18n={"en": "Rent"},
            description_i18n={"en": "Rent"},
        ),
        "transit": MetricDef(
            key="transit",
            category=MetricCategory.TRANSIT,
            unit="/100",
            higher_is_better=True,
            label_i18n={"en": "Transit"},
            description_i18n={"en": "Transit"},
        ),
    }
    values = [
        MetricValue("r1", "rent", 15.0, "2026", "s", now, ConfidenceLevel.OFFICIAL),
        MetricValue("r1", "transit", 60.0, "2026", "s", now, ConfidenceLevel.OFFICIAL),
        MetricValue("r2", "rent", 25.0, "2026", "s", now, ConfidenceLevel.OFFICIAL),
        MetricValue("r2", "transit", 95.0, "2026", "s", now, ConfidenceLevel.OFFICIAL),
    ]

    scores = score_regions(["r1", "r2"], defs, values, {"rent": 3.0, "transit": 1.0})
    assert scores["r1"].total_score == 75.0
    assert scores["r2"].total_score == 25.0
    assert "rent" in scores["r1"].pros
    assert "transit" in scores["r1"].cons
    assert "transit" in scores["r2"].pros
    assert "rent" in scores["r2"].cons
