"""Read-only domain tools exposed to the AI advisor (AI-03, AI-07)."""

import json
from typing import Any, cast

from orunly.core.constants import MUNICH_CITY_ID
from orunly.domain.ports import RegionRepository
from orunly.geo.geocoder import Geocoder
from orunly.geo.spatial import find_region_for_point
from orunly.packs.registry import get_city_pack
from orunly.scoring.engine import score_regions

TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "search_regions",
            "description": "Search Munich districts by partial name or return all 25 districts.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Optional partial district name"},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_region_metrics",
            "description": "Get verified metrics, sources, periods, and score for one district.",
            "parameters": {
                "type": "object",
                "properties": {
                    "region_id": {
                        "type": "string",
                        "description": "District ID, e.g. de-by-munich-sb03",
                    },
                    "profile_id": {
                        "type": "string",
                        "description": "Scoring profile: balanced, value, family, or urban",
                    },
                },
                "required": ["region_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "rank_regions_by_profile",
            "description": "Rank districts in Munich by a priority profile or max rent filter.",
            "parameters": {
                "type": "object",
                "properties": {
                    "profile_id": {
                        "type": "string",
                        "description": "balanced, value, family, or urban",
                    },
                    "max_rent_eur_sqm": {
                        "type": "number",
                        "description": "Optional max average net cold rent in EUR/m²",
                    },
                    "limit": {"type": "integer", "description": "Number of top districts (1-10)"},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "compare_regions",
            "description": "Compare 2 to 4 Munich districts side-by-side on all verified metrics.",
            "parameters": {
                "type": "object",
                "properties": {
                    "region_ids": {
                        "type": "array",
                        "items": {"type": "string"},
                        "minItems": 2,
                        "maxItems": 4,
                    },
                    "profile_id": {"type": "string"},
                },
                "required": ["region_ids"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "geocode_address",
            "description": "Find which Munich district an address or landmark belongs to.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Address or landmark in Munich"},
                },
                "required": ["query"],
            },
        },
    },
]


class AdvisorToolbox:
    """Executes read-only platform tools and tracks cited source IDs."""

    def __init__(self, repo: RegionRepository, geocoder: Geocoder) -> None:
        self._repo = repo
        self._geocoder = geocoder

    async def execute(
        self,
        name: str,
        arguments: dict[str, Any],
        city_id: str = MUNICH_CITY_ID,
    ) -> tuple[str, set[str]]:
        """Run a read-only tool and return ``(json_payload, referenced_source_ids)``."""
        pack = get_city_pack(city_id)
        if pack is None:
            return (json.dumps({"error": "unknown_city"}), set())

        regions = list(self._repo.list_regions(city_id))
        all_values = list(self._repo.list_metric_values(city_id))
        metric_defs = {m.key: m for m in self._repo.list_metric_defs(city_id)}
        cited_sources: set[str] = set()

        def _scores(profile_id: str | None) -> dict[str, Any]:
            pid = profile_id or "balanced"
            prof = next((p for p in pack.default_profiles if p.id == pid), pack.default_profiles[0])
            return score_regions([r.id for r in regions], metric_defs, all_values, prof.weights)

        if name == "search_regions":
            query = str(arguments.get("query") or "").strip().lower()
            matched = [
                {
                    "id": r.id,
                    "name": r.name_i18n.get("de", r.id),
                    "sb_nummer": r.external_ids.get("sb_nummer", ""),
                }
                for r in regions
                if not query or query in r.name_i18n.get("de", "").lower()
            ]
            return (json.dumps({"regions": matched[:25]}, ensure_ascii=False), cited_sources)

        if name == "get_region_metrics":
            rid = str(arguments.get("region_id") or "")
            region = self._repo.get_region(rid)
            if region is None:
                return (json.dumps({"error": "region_not_found", "region_id": rid}), cited_sources)
            scores = _scores(str(arguments.get("profile_id") or "balanced"))
            mvs = list(self._repo.list_region_metrics(rid))
            for mv in mvs:
                cited_sources.add(mv.source_id)
            payload = {
                "region_id": region.id,
                "name": region.name_i18n.get("de", region.id),
                "total_score": scores[rid].total_score,
                "pros": list(scores[rid].pros),
                "cons": list(scores[rid].cons),
                "metrics": {
                    mv.metric_key: {
                        "value": mv.value,
                        "unit": metric_defs[mv.metric_key].unit
                        if mv.metric_key in metric_defs
                        else "",
                        "period": mv.period,
                        "source_id": mv.source_id,
                        "confidence": mv.confidence.value,
                    }
                    for mv in mvs
                },
            }
            return (json.dumps(payload, ensure_ascii=False), cited_sources)

        if name == "rank_regions_by_profile":
            profile_id = str(arguments.get("profile_id") or "balanced")
            max_rent = arguments.get("max_rent_eur_sqm")
            limit = max(1, min(10, int(arguments.get("limit") or 5)))
            scores = _scores(profile_id)

            by_region: dict[str, dict[str, Any]] = {}
            for mv in all_values:
                by_region.setdefault(mv.region_id, {})[mv.metric_key] = mv

            ranked: list[dict[str, Any]] = []
            for r in regions:
                rm = by_region.get(r.id, {})
                rent_mv = rm.get("rent_net_cold_eur_sqm")
                if max_rent is not None and rent_mv is not None and rent_mv.value > float(max_rent):
                    continue
                for mv in rm.values():
                    cited_sources.add(mv.source_id)
                ranked.append(
                    {
                        "region_id": r.id,
                        "name": r.name_i18n.get("de", r.id),
                        "total_score": scores[r.id].total_score,
                        "rent_eur_sqm": rent_mv.value if rent_mv else None,
                        "transit_score": rm["transit_score"].value
                        if "transit_score" in rm
                        else None,
                        "green_space_pct": rm["green_space_pct"].value
                        if "green_space_pct" in rm
                        else None,
                        "pros": list(scores[r.id].pros),
                        "cons": list(scores[r.id].cons),
                    }
                )
            ranked.sort(key=lambda x: float(x["total_score"]), reverse=True)
            return (
                json.dumps({"profile_id": profile_id, "top": ranked[:limit]}, ensure_ascii=False),
                cited_sources,
            )

        if name == "compare_regions":
            raw_ids = cast(list[Any], arguments.get("region_ids") or [])
            region_ids = [str(x) for x in raw_ids][:4]
            scores = _scores(str(arguments.get("profile_id") or "balanced"))
            items: list[dict[str, Any]] = []
            for rid in region_ids:
                region = self._repo.get_region(rid)
                if region is None:
                    continue
                mvs = list(self._repo.list_region_metrics(rid))
                for mv in mvs:
                    cited_sources.add(mv.source_id)
                items.append(
                    {
                        "region_id": region.id,
                        "name": region.name_i18n.get("de", region.id),
                        "total_score": scores[rid].total_score,
                        "metrics": {mv.metric_key: mv.value for mv in mvs},
                    }
                )
            return (json.dumps({"comparison": items}, ensure_ascii=False), cited_sources)

        if name == "geocode_address":
            query = str(arguments.get("query") or "")
            hits = await self._geocoder.search(query, limit=3)
            out_hits: list[dict[str, Any]] = []
            for hit in hits:
                region, mode = find_region_for_point(hit.lat, hit.lon, regions)
                out_hits.append(
                    {
                        "display_name": hit.display_name,
                        "lat": hit.lat,
                        "lon": hit.lon,
                        "region_id": region.id if region else None,
                        "region_name": region.name_i18n.get("de") if region else None,
                        "match_mode": mode,
                    }
                )
            cited_sources.add("osm")
            return (json.dumps({"hits": out_hits}, ensure_ascii=False), cited_sources)

        return (json.dumps({"error": "unknown_tool", "tool": name}), cited_sources)
