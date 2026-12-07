"""Ingestion adapter for official Munich Stadtbezirke GeoJSON (dl-de/by-2-0)."""

import json
import logging
from pathlib import Path
from typing import Any, cast

import httpx

from orunly.core.constants import HTTP_TIMEOUT_SECONDS, MUNICH_WFS_DISTRICTS_URL, USER_AGENT
from orunly.core.errors import DataSourceError

logger = logging.getLogger(__name__)

DISTRICTS_FILENAME = "munich_stadtbezirke.geojson"


class MunichDistrictsSource:
    """Fetches official Munich 25 Stadtbezirke polygons from Geoportal München WFS."""

    def __init__(self, data_dir: Path, url: str = MUNICH_WFS_DISTRICTS_URL) -> None:
        self._data_dir = data_dir
        self._url = url

    @property
    def source_id(self) -> str:
        return "munich_open_data"

    @property
    def output_path(self) -> Path:
        return self._data_dir / DISTRICTS_FILENAME

    async def run(self) -> int:
        self._data_dir.mkdir(parents=True, exist_ok=True)
        logger.info("Fetching Munich Stadtbezirke GeoJSON from %s", self._url)
        try:
            async with httpx.AsyncClient(
                timeout=HTTP_TIMEOUT_SECONDS,
                headers={"User-Agent": USER_AGENT},
                follow_redirects=True,
            ) as client:
                response = await client.get(self._url)
                response.raise_for_status()
                payload: dict[str, Any] = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise DataSourceError(self.source_id, str(exc)) from exc

        features = payload.get("features")
        if not isinstance(features, list) or not features:
            raise DataSourceError(self.source_id, "WFS response contained no features")

        feature_list = cast(list[dict[str, Any]], features)
        self.output_path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        logger.info("Saved %d Munich districts to %s", len(feature_list), self.output_path)
        return len(feature_list)
