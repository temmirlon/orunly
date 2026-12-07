"""Parser & analyzer for user-pasted listings and Suchauftrag email alerts (F-15)."""

import re
from dataclasses import dataclass

from orunly.core.constants import MUNICH_CITY_ID
from orunly.domain.ports import RegionRepository
from orunly.packs.registry import get_city_pack
from orunly.scoring.engine import score_regions

# Common Munich PLZ -> primary Stadtbezirk number mapping
_MUNICH_PLZ_TO_SB: dict[str, str] = {
    "80331": "01",
    "80333": "03",
    "80335": "03",
    "80336": "02",
    "80337": "02",
    "80339": "08",
    "80469": "02",
    "80538": "01",
    "80539": "01",
    "80634": "09",
    "80636": "09",
    "80637": "09",
    "80638": "09",
    "80639": "09",
    "80686": "25",
    "80687": "25",
    "80689": "25",
    "80796": "04",
    "80797": "04",
    "80798": "03",
    "80799": "03",
    "80801": "03",
    "80802": "12",
    "80803": "04",
    "80804": "04",
    "80805": "12",
    "80807": "11",
    "80809": "11",
    "80933": "24",
    "80935": "24",
    "80937": "11",
    "80939": "12",
    "80992": "10",
    "80993": "10",
    "80995": "24",
    "80997": "23",
    "80999": "23",
    "81241": "21",
    "81243": "22",
    "81245": "21",
    "81247": "21",
    "81249": "22",
    "81369": "07",
    "81371": "06",
    "81373": "07",
    "81375": "20",
    "81377": "20",
    "81379": "19",
    "81475": "19",
    "81476": "19",
    "81477": "19",
    "81479": "19",
    "81539": "17",
    "81541": "05",
    "81543": "18",
    "81545": "18",
    "81547": "18",
    "81549": "17",
    "81667": "05",
    "81669": "05",
    "81671": "14",
    "81673": "14",
    "81675": "13",
    "81677": "13",
    "81679": "13",
    "81735": "16",
    "81737": "16",
    "81739": "16",
    "81825": "15",
    "81827": "15",
    "81829": "15",
    "81925": "13",
    "81927": "13",
    "81929": "13",
}

_RENT_RE = re.compile(
    r"(?:kaltmiete|nettokaltmiete|miete|rent|cold\s*rent)?\s*[:=]?\s*"
    r"(\d{3,4}(?:[.,]\d{1,2})?)\s*(?:€|eur)",
    re.IGNORECASE,
)
_AREA_RE = re.compile(r"(\d{2,3}(?:[.,]\d{1,2})?)\s*(?:m²|m2|qm|sqm)", re.IGNORECASE)
_ROOMS_RE = re.compile(r"(\d(?:[.,]5)?)\s*(?:zi\.?|zimmer|rooms?)", re.IGNORECASE)
_PLZ_RE = re.compile(r"\b(8[01]\d{3})\b")


def _parse_de_float(raw: str) -> float:
    cleaned = raw.strip()
    if "," in cleaned and "." in cleaned:
        cleaned = cleaned.replace(".", "").replace(",", ".")
    elif "," in cleaned:
        cleaned = cleaned.replace(",", ".")
    return float(cleaned)


@dataclass(frozen=True, slots=True)
class ParsedListing:
    rent_eur: float | None
    area_sqm: float | None
    rooms: float | None
    postal_code: str | None
    portal: str | None
    district_hint: str | None


@dataclass(frozen=True, slots=True)
class ListingAnalysis:
    parsed: ParsedListing
    price_per_sqm: float | None
    matched_region_id: str | None
    matched_region_name: str | None
    district_avg_rent_eur_sqm: float | None
    delta_pct: float | None
    verdict: str
    district_score: float | None
    pros: tuple[str, ...]
    cons: tuple[str, ...]


def parse_listing_text(text: str, url: str | None = None) -> ParsedListing:
    """Extract rent, living area, rooms, PLZ, and source portal from free text."""
    combined = f"{url or ''}\n{text}"
    low = combined.lower()

    portal: str | None = None
    for domain, name in (
        ("immobilienscout24", "ImmoScout24"),
        ("immoscout", "ImmoScout24"),
        ("immowelt", "Immowelt"),
        ("kleinanzeigen", "Kleinanzeigen"),
        ("wg-gesucht", "WG-Gesucht"),
    ):
        if domain in low:
            portal = name
            break

    rent_match = _RENT_RE.search(text)
    area_match = _AREA_RE.search(text)
    rooms_match = _ROOMS_RE.search(text)
    plz_match = _PLZ_RE.search(text)

    return ParsedListing(
        rent_eur=_parse_de_float(rent_match.group(1)) if rent_match else None,
        area_sqm=_parse_de_float(area_match.group(1)) if area_match else None,
        rooms=_parse_de_float(rooms_match.group(1)) if rooms_match else None,
        postal_code=plz_match.group(1) if plz_match else None,
        portal=portal,
        district_hint=None,
    )


def analyze_listing(
    *,
    text: str,
    repo: RegionRepository,
    url: str | None = None,
    rent_eur_override: float | None = None,
    area_sqm_override: float | None = None,
    region_id_override: str | None = None,
    city_id: str = MUNICH_CITY_ID,
    profile_id: str = "balanced",
) -> ListingAnalysis:
    """Parse listing details and benchmark them against the matched Munich district."""
    parsed = parse_listing_text(text, url=url)
    rent_eur = rent_eur_override if rent_eur_override is not None else parsed.rent_eur
    area_sqm = area_sqm_override if area_sqm_override is not None else parsed.area_sqm

    regions = list(repo.list_regions(city_id))
    matched_region = None

    if region_id_override:
        matched_region = repo.get_region(region_id_override)

    if matched_region is None and parsed.postal_code:
        sb = _MUNICH_PLZ_TO_SB.get(parsed.postal_code)
        if sb:
            matched_region = repo.get_region(f"{city_id}-sb{sb}")

    if matched_region is None:
        text_low = text.lower()
        for region in regions:
            name_de = region.name_i18n.get("de", "").lower()
            parts = [p.strip() for p in re.split(r"[-/]", name_de) if len(p.strip()) >= 4]
            if any(part in text_low for part in parts):
                matched_region = region
                break

    price_per_sqm: float | None = None
    if rent_eur is not None and area_sqm is not None and area_sqm > 0:
        price_per_sqm = round(rent_eur / area_sqm, 2)

    district_avg: float | None = None
    delta_pct: float | None = None
    verdict = "insufficient_data"
    district_score: float | None = None
    pros: tuple[str, ...] = ()
    cons: tuple[str, ...] = ()

    if matched_region is not None:
        pack = get_city_pack(city_id)
        all_values = list(repo.list_metric_values(city_id))
        metric_defs = {m.key: m for m in repo.list_metric_defs(city_id)}
        if pack is not None:
            prof = next(
                (p for p in pack.default_profiles if p.id == profile_id),
                pack.default_profiles[0],
            )
            scores = score_regions([r.id for r in regions], metric_defs, all_values, prof.weights)
            rscore = scores.get(matched_region.id)
            if rscore is not None:
                district_score = rscore.total_score
                pros = rscore.pros
                cons = rscore.cons

        for mv in repo.list_region_metrics(matched_region.id):
            if mv.metric_key == "rent_net_cold_eur_sqm":
                district_avg = mv.value
                break

        if price_per_sqm is not None and district_avg is not None and district_avg > 0:
            delta_pct = round(((price_per_sqm - district_avg) / district_avg) * 100.0, 1)
            if delta_pct <= -8.0:
                verdict = "below_market"
            elif delta_pct <= 10.0:
                verdict = "fair_market"
            else:
                verdict = "above_market"

    return ListingAnalysis(
        parsed=ParsedListing(
            rent_eur=rent_eur,
            area_sqm=area_sqm,
            rooms=parsed.rooms,
            postal_code=parsed.postal_code,
            portal=parsed.portal,
            district_hint=matched_region.name_i18n.get("de") if matched_region else None,
        ),
        price_per_sqm=price_per_sqm,
        matched_region_id=matched_region.id if matched_region else None,
        matched_region_name=matched_region.name_i18n.get("de") if matched_region else None,
        district_avg_rent_eur_sqm=district_avg,
        delta_pct=delta_pct,
        verdict=verdict,
        district_score=district_score,
        pros=pros,
        cons=cons,
    )
