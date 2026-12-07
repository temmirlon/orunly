"""CLI entrypoint for running orunly data ingestion adapters idempotently.

Usage:
    uv run python -m orunly.ingestion.cli --sources all
    uv run python -m orunly.ingestion.cli --sources districts indikatorenatlas mvv
"""

import argparse
import asyncio
import logging
import sys
from collections.abc import Sequence

from orunly.core.config import get_settings
from orunly.core.logging import configure_logging
from orunly.domain.ports import DataSource
from orunly.ingestion.munich_districts import MunichDistrictsSource
from orunly.ingestion.munich_indikatorenatlas import MunichIndikatorenatlasSource
from orunly.ingestion.mvv_gtfs import MvvGtfsSource
from orunly.ingestion.osm_amenities import OsmAmenitiesSource
from orunly.ingestion.zensus2022 import Zensus2022Source

logger = logging.getLogger(__name__)


async def run_sources(selected: Sequence[str]) -> int:
    settings = get_settings()
    configure_logging(settings.log_level, settings.log_dir)

    registry: dict[str, DataSource] = {
        "districts": MunichDistrictsSource(settings.data_dir),
        "indikatorenatlas": MunichIndikatorenatlasSource(settings.data_dir),
        "mvv": MvvGtfsSource(settings.data_dir),
        "zensus": Zensus2022Source(settings.data_dir),
        "osm": OsmAmenitiesSource(settings.data_dir),
    }

    names = list(registry.keys()) if "all" in selected else list(selected)
    total = 0
    for name in names:
        source = registry.get(name)
        if source is None:
            logger.error("Unknown ingestion source: %s", name)
            return 2
        count = await source.run()
        logger.info("Source %s completed (%d items)", name, count)
        total += count
    logger.info("Ingestion pipeline finished (total items: %d)", total)
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="orunly-ingest")
    parser.add_argument(
        "--sources",
        nargs="+",
        default=["all"],
        help="Sources to ingest: all, districts, indikatorenatlas, mvv",
    )
    args = parser.parse_args(argv)
    return asyncio.run(run_sources(args.sources))


if __name__ == "__main__":
    sys.exit(main())
