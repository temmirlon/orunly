"""Spatial point-in-polygon and nearest-region lookup utilities."""

import math
from collections.abc import Sequence

from shapely.geometry import Point, shape

from orunly.domain.models import Region


def _sq_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    cos_lat = math.cos(math.radians((lat1 + lat2) / 2.0))
    dlat = lat1 - lat2
    dlon = (lon1 - lon2) * cos_lat
    return dlat * dlat + dlon * dlon


def find_region_for_point(
    lat: float,
    lon: float,
    regions: Sequence[Region],
) -> tuple[Region | None, str]:
    """Return ``(region, match_mode)`` where match_mode is 'polygon' or 'nearest'."""
    pt = Point(lon, lat)
    for region in regions:
        if region.geometry is None:
            continue
        try:
            if shape(region.geometry).contains(pt):
                return (region, "polygon")
        except Exception:
            continue

    if not regions:
        return (None, "none")

    nearest = min(
        regions,
        key=lambda r: _sq_distance(lat, lon, r.center_lat, r.center_lon),
    )
    # Only return nearest if within ~5 km (~0.045 deg)
    if _sq_distance(lat, lon, nearest.center_lat, nearest.center_lon) <= 0.045 * 0.045:
        return (nearest, "nearest")
    return (None, "none")
