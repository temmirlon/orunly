"""Persistent local store for user-saved and IMAP-imported real apartment listings."""

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

from orunly.domain.ports import RegionRepository
from orunly.ingestion.listing_parser import analyze_listing

SAVED_LISTINGS_FILENAME = "saved_listings.json"


def _fingerprint(url: str | None, text: str, rent: float | None, area: float | None) -> str:
    raw = (url or "").strip().lower() or f"{rent}:{area}:{text.strip().lower()[:120]}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def _jitter(seed: str) -> tuple[float, float]:
    """Deterministic ~250m offset around district center so multiple pins stay readable."""
    h = int(hashlib.md5(seed.encode("utf-8")).hexdigest()[:8], 16)
    dlat = (((h & 0xFFFF) / 65535.0) - 0.5) * 0.005
    dlon = ((((h >> 16) & 0xFFFF) / 65535.0) - 0.5) * 0.007
    return (dlat, dlon)


class ListingsStore:
    """JSON-backed personal listing tracker with live asking-rent aggregation."""

    def __init__(self, data_dir: Path) -> None:
        self._data_dir = data_dir

    @property
    def _path(self) -> Path:
        return self._data_dir / SAVED_LISTINGS_FILENAME

    def list_all(self) -> list[dict[str, Any]]:
        if not self._path.is_file():
            return []
        try:
            raw: Any = json.loads(self._path.read_text(encoding="utf-8"))
            return cast(list[dict[str, Any]], raw) if isinstance(raw, list) else []
        except (OSError, ValueError):
            return []

    def _save_all(self, items: list[dict[str, Any]]) -> None:
        self._data_dir.mkdir(parents=True, exist_ok=True)
        self._path.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")

    def add_listing(
        self,
        *,
        text: str,
        repo: RegionRepository,
        title: str | None = None,
        url: str | None = None,
        rent_eur: float | None = None,
        area_sqm: float | None = None,
        region_id: str | None = None,
        source_channel: str = "manual",
        city_id: str = "de-by-munich",
    ) -> tuple[dict[str, Any], bool]:
        """Analyze and idempotently persist a listing. Returns ``(item, created)``."""
        analysis = analyze_listing(
            text=text,
            repo=repo,
            url=url,
            rent_eur_override=rent_eur,
            area_sqm_override=area_sqm,
            region_id_override=region_id,
            city_id=city_id,
        )
        fp = _fingerprint(url, text, analysis.parsed.rent_eur, analysis.parsed.area_sqm)
        items = self.list_all()
        for existing in items:
            if existing.get("id") == fp:
                return (existing, False)

        lat: float | None = None
        lon: float | None = None
        if analysis.matched_region_id:
            region = repo.get_region(analysis.matched_region_id)
            if region is not None:
                dlat, dlon = _jitter(fp)
                lat = round(region.center_lat + dlat, 6)
                lon = round(region.center_lon + dlon, 6)

        fallback_title = (
            title.strip() if title and title.strip() else text.strip().splitlines()[0][:90]
        )
        record: dict[str, Any] = {
            "id": fp,
            "title": fallback_title,
            "url": url,
            "portal": analysis.parsed.portal,
            "rent_eur": analysis.parsed.rent_eur,
            "area_sqm": analysis.parsed.area_sqm,
            "rooms": analysis.parsed.rooms,
            "postal_code": analysis.parsed.postal_code,
            "price_per_sqm": analysis.price_per_sqm,
            "matched_region_id": analysis.matched_region_id,
            "matched_region_name": analysis.matched_region_name,
            "district_avg_rent_eur_sqm": analysis.district_avg_rent_eur_sqm,
            "delta_pct": analysis.delta_pct,
            "verdict": analysis.verdict,
            "lat": lat,
            "lon": lon,
            "source_channel": source_channel,
            "created_at": datetime.now(UTC).isoformat(),
        }
        items.insert(0, record)
        self._save_all(items)
        return (record, True)

    def delete_listing(self, listing_id: str) -> bool:
        items = self.list_all()
        filtered = [item for item in items if item.get("id") != listing_id]
        if len(filtered) == len(items):
            return False
        self._save_all(filtered)
        return True

    def district_asking_summary(self) -> dict[str, dict[str, float | int]]:
        """Aggregate average asking rent €/m² per district from saved real listings."""
        buckets: dict[str, list[float]] = {}
        for item in self.list_all():
            rid = item.get("matched_region_id")
            pps = item.get("price_per_sqm")
            if isinstance(rid, str) and isinstance(pps, (int, float)) and pps > 0:
                buckets.setdefault(rid, []).append(float(pps))
        return {
            rid: {
                "avg_asking_eur_sqm": round(sum(vals) / len(vals), 2),
                "count": len(vals),
            }
            for rid, vals in buckets.items()
        }
