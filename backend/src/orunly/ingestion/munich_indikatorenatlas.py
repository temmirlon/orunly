"""Ingestion adapter for official Munich Indikatorenatlas CSV datasets (dl-de/by-2-0)."""

import asyncio
import csv
import io
import logging
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

import httpx

from orunly.core.constants import (
    HTTP_TIMEOUT_SECONDS,
    MUNICH_CITY_ID,
    MUNICH_CKAN_API_URL,
    MUNICH_INDIKATOR_AGE_PKG,
    MUNICH_INDIKATOR_DENSITY_PKG,
    MUNICH_INDIKATOR_FLAECHEN_PKG,
    MUNICH_INDIKATOR_KITA_PKG,
    MUNICH_INDIKATOR_SINGLES_PKG,
    USER_AGENT,
)
from orunly.core.errors import DataSourceError
from orunly.ingestion.store import append_ingestion_run, upsert_ingested_metrics

logger = logging.getLogger(__name__)

_DISTRICT_PREFIX_RE = re.compile(r"^(\d{2})\s+")


def parse_indikator_csv(
    csv_text: str,
    *,
    auspraegung: str,
) -> tuple[str, dict[str, float]]:
    """Extract the latest year's values per 2-digit Munich Stadtbezirk code."""
    reader = csv.DictReader(io.StringIO(csv_text))
    by_year: dict[int, dict[str, float]] = {}

    for row in reader:
        if (row.get("Ausprägung") or "").strip() != auspraegung:
            continue
        raum = (row.get("Raumbezug") or "").strip()
        match = _DISTRICT_PREFIX_RE.match(raum)
        if not match:
            continue
        year_raw = (row.get("Jahr") or "").strip()
        val_raw = (row.get("Indikatorwert") or "").strip().replace(",", ".")
        if not year_raw.isdigit() or not val_raw:
            continue
        try:
            year = int(year_raw)
            value = float(val_raw)
        except ValueError:
            continue
        by_year.setdefault(year, {})[match.group(1)] = value

    if not by_year:
        return ("", {})
    latest_year = max(by_year)
    return (str(latest_year), by_year[latest_year])


class MunichIndikatorenatlasSource:
    """Fetches official Munich Indikatorenatlas CSVs via CKAN API and loads district metrics."""

    def __init__(self, data_dir: Path) -> None:
        self._data_dir = data_dir

    @property
    def source_id(self) -> str:
        return "munich_open_data"

    async def _get_with_retry(
        self,
        url: str,
        params: dict[str, str] | None = None,
    ) -> httpx.Response:
        last_exc: Exception | None = None
        for attempt in range(3):
            try:
                async with httpx.AsyncClient(
                    timeout=HTTP_TIMEOUT_SECONDS,
                    headers={"User-Agent": USER_AGENT, "Connection": "close"},
                    follow_redirects=True,
                ) as client:
                    resp = await client.get(url, params=params)
                    resp.raise_for_status()
                    return resp
            except httpx.HTTPError as exc:
                last_exc = exc
                if attempt < 2:
                    await asyncio.sleep(0.35 * (attempt + 1))
        raise DataSourceError(self.source_id, str(last_exc or "request failed"))

    async def _resolve_csv_url(self, package_id: str) -> str:
        resp = await self._get_with_retry(MUNICH_CKAN_API_URL, params={"id": package_id})
        body = cast(dict[str, Any], resp.json())
        result = cast(dict[str, Any], body.get("result") or {})
        resources = cast(list[dict[str, Any]], result.get("resources") or [])
        for res in resources:
            if str(res.get("format", "")).upper() == "CSV" and res.get("url"):
                return str(res["url"])
        raise DataSourceError(self.source_id, f"No CSV resource found for {package_id}")

    async def run(self) -> int:
        started_at = datetime.now(UTC)
        now_iso = started_at.isoformat()
        records: list[dict[str, Any]] = []

        datasets: tuple[tuple[str, str, str], ...] = (
            (
                MUNICH_INDIKATOR_FLAECHEN_PKG,
                "Wald-, Wasser- und Erholungsfläche",
                "green_space_pct",
            ),
            (
                MUNICH_INDIKATOR_KITA_PKG,
                "insgesamt",
                "schools_per_10k",
            ),
            (
                MUNICH_INDIKATOR_DENSITY_PKG,
                "insgesamt",
                "population_density",
            ),
            (
                MUNICH_INDIKATOR_AGE_PKG,
                "insgesamt",
                "avg_age",
            ),
            (
                MUNICH_INDIKATOR_SINGLES_PKG,
                "insgesamt",
                "single_households_pct",
            ),
        )

        try:
            for pkg_id, auspraegung, metric_key in datasets:
                csv_url = await self._resolve_csv_url(pkg_id)
                logger.info("Downloading Indikatorenatlas %s from %s", pkg_id, csv_url)
                csv_resp = await self._get_with_retry(csv_url)
                period, district_vals = parse_indikator_csv(csv_resp.text, auspraegung=auspraegung)
                for sb_num, value in district_vals.items():
                    records.append(
                        {
                            "region_id": f"{MUNICH_CITY_ID}-sb{sb_num}",
                            "metric_key": metric_key,
                            "value": round(value, 2),
                            "period": period,
                            "source_id": self.source_id,
                            "fetched_at": now_iso,
                            "confidence": "official",
                            "data_kind": "statistics",
                        }
                    )
        except (DataSourceError, ValueError) as exc:
            append_ingestion_run(
                self._data_dir, self.source_id, started_at, "failed", {"error": str(exc)}
            )
            if isinstance(exc, DataSourceError):
                raise
            raise DataSourceError(self.source_id, str(exc)) from exc

        count = upsert_ingested_metrics(self._data_dir, records)
        append_ingestion_run(
            self._data_dir, self.source_id, started_at, "success", {"records": count}
        )
        logger.info("Ingested %d Indikatorenatlas metric values", count)
        return count
