"""Idempotent local storage and run journal for ingested metrics."""

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

INGESTED_METRICS_FILENAME = "ingested_metrics.json"
INGESTION_RUNS_FILENAME = "ingestion_runs.jsonl"


def load_ingested_metrics(data_dir: Path) -> dict[str, dict[str, dict[str, Any]]]:
    """Return nested mapping: region_id -> metric_key -> metric metadata dict."""
    path = data_dir / INGESTED_METRICS_FILENAME
    if not path.is_file():
        return {}
    try:
        raw: Any = json.loads(path.read_text(encoding="utf-8"))
        return cast(dict[str, dict[str, dict[str, Any]]], raw) if isinstance(raw, dict) else {}
    except (OSError, ValueError):
        return {}


def upsert_ingested_metrics(
    data_dir: Path,
    records: list[dict[str, Any]],
) -> int:
    """Idempotently merge metric records into ``ingested_metrics.json``."""
    data_dir.mkdir(parents=True, exist_ok=True)
    current = load_ingested_metrics(data_dir)
    for rec in records:
        rid = str(rec["region_id"])
        mkey = str(rec["metric_key"])
        current.setdefault(rid, {})[mkey] = {
            "value": float(rec["value"]),
            "period": str(rec["period"]),
            "source_id": str(rec["source_id"]),
            "fetched_at": str(rec["fetched_at"]),
            "confidence": str(rec.get("confidence", "official")),
            "data_kind": str(rec.get("data_kind", "statistics")),
        }
    path = data_dir / INGESTED_METRICS_FILENAME
    path.write_text(json.dumps(current, ensure_ascii=False, indent=2), encoding="utf-8")
    return len(records)


def append_ingestion_run(
    data_dir: Path,
    source_id: str,
    started_at: datetime,
    status: str,
    stats: dict[str, Any],
) -> None:
    """Append a structured run record to ``ingestion_runs.jsonl``."""
    data_dir.mkdir(parents=True, exist_ok=True)
    entry = {
        "source_id": source_id,
        "started_at": started_at.isoformat(),
        "finished_at": datetime.now(UTC).isoformat(),
        "status": status,
        "stats": stats,
    }
    path = data_dir / INGESTION_RUNS_FILENAME
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
