"""Munich City Pack: verified sources, metrics catalog, and default scoring profiles."""

from orunly.core.constants import (
    MUNICH_CENTER_LAT,
    MUNICH_CENTER_LON,
    MUNICH_CITY_ID,
    MUNICH_COUNTRY_CODE,
    MUNICH_CURRENCY,
    MUNICH_DEFAULT_ZOOM,
)
from orunly.domain.models import (
    CityPack,
    MetricCategory,
    MetricDef,
    ScoreProfile,
    Source,
    TermsStatus,
)

MUNICH_SOURCES: tuple[Source, ...] = (
    Source(
        id="munich_open_data",
        name="Open Data Portal Landeshauptstadt München",
        url="https://opendata.muenchen.de",
        license="dl-de/by-2-0",
        attribution="Datenquelle: dl-de/by-2-0: Landeshauptstadt München - opendata.muenchen.de",
        terms_status=TermsStatus.VERIFIED_OPEN,
    ),
    Source(
        id="destatis_zensus_2022",
        name="Statistisches Bundesamt (Destatis) - Zensus 2022",
        url="https://www.zensus2022.de",
        license="dl-de/by-2-0",
        attribution="Statistisches Bundesamt (Destatis), Zensus 2022 (dl-de/by-2-0)",
        terms_status=TermsStatus.VERIFIED_OPEN,
    ),
    Source(
        id="mvv_gtfs",
        name="Münchner Verkehrs- und Tarifverbund (MVV) GTFS",
        url="https://www.mvv-muenchen.de",
        license="CC BY 4.0",
        attribution="Münchner Verkehrs- und Tarifverbund GmbH (MVV), CC BY 4.0",
        terms_status=TermsStatus.VERIFIED_OPEN,
    ),
    Source(
        id="osm",
        name="OpenStreetMap Contributors",
        url="https://www.openstreetmap.org/copyright",
        license="ODbL 1.0",
        attribution="© OpenStreetMap contributors (ODbL 1.0)",
        terms_status=TermsStatus.VERIFIED_OPEN,
    ),
)

MUNICH_METRICS: tuple[MetricDef, ...] = (
    MetricDef(
        key="rent_net_cold_eur_sqm",
        category=MetricCategory.PRICES,
        unit="€/m²",
        higher_is_better=False,
        decimals=2,
        label_i18n={"en": "Net Cold Rent", "de": "Nettokaltmiete"},
        description_i18n={
            "en": "Average net cold rent per square meter in the district.",
            "de": "Durchschnittliche Nettokaltmiete pro Quadratmeter im Stadtbezirk.",
        },
    ),
    MetricDef(
        key="transit_score",
        category=MetricCategory.TRANSIT,
        unit="/ 100",
        higher_is_better=True,
        decimals=0,
        label_i18n={"en": "Transit Connectivity", "de": "ÖPNV-Anbindung"},
        description_i18n={
            "en": "Density and frequency of U-Bahn, S-Bahn, Tram, and Bus stops.",
            "de": "Dichte und Taktung von U-Bahn, S-Bahn, Tram und Bus.",
        },
    ),
    MetricDef(
        key="green_space_pct",
        category=MetricCategory.ENVIRONMENT,
        unit="%",
        higher_is_better=True,
        decimals=1,
        label_i18n={"en": "Green & Park Share", "de": "Grünflächenanteil"},
        description_i18n={
            "en": "Share of parks, forests, and recreational green areas.",
            "de": "Anteil von Parks, Wäldern und Erholungsgrünflächen.",
        },
    ),
    MetricDef(
        key="amenities_15min",
        category=MetricCategory.INFRASTRUCTURE,
        unit="/ 100",
        higher_is_better=True,
        decimals=0,
        label_i18n={"en": "15-Min Daily Amenities", "de": "Nahversorgung (15 Min.)"},
        description_i18n={
            "en": "Walkable access to groceries, doctors, pharmacies, and cafés.",
            "de": "Fußläufige Erreichbarkeit von Supermärkten, Ärzten, Apotheken und Cafés.",
        },
    ),
    MetricDef(
        key="schools_per_10k",
        category=MetricCategory.EDUCATION,
        unit="%",
        higher_is_better=True,
        decimals=1,
        label_i18n={"en": "Childcare Supply Share", "de": "Kita-Versorgungsanteil"},
        description_i18n={
            "en": "District share of Munich's official childcare capacity (Indikatorenatlas).",
            "de": "Bezirksanteil am offiziellen Münchner Betreuungsangebot (Indikatorenatlas).",
        },
    ),
    MetricDef(
        key="avg_apartment_sqm",
        category=MetricCategory.DEMOGRAPHICS,
        unit="m²",
        higher_is_better=True,
        decimals=1,
        label_i18n={"en": "Avg. Living Area", "de": "Ø Wohnfläche"},
        description_i18n={
            "en": "Average dwelling floor area in square meters.",
            "de": "Durchschnittliche Wohnfläche pro Wohnung in Quadratmetern.",
        },
    ),
    MetricDef(
        key="population_density",
        category=MetricCategory.DEMOGRAPHICS,
        unit="ppl/ha",
        higher_is_better=False,
        decimals=1,
        label_i18n={"en": "Population Density", "de": "Bevölkerungsdichte"},
        description_i18n={
            "en": "Residents per hectare of district area (Indikatorenatlas 2025).",
            "de": "Einwohner pro Hektar Bezirksfläche (Indikatorenatlas 2025).",
        },
    ),
    MetricDef(
        key="avg_age",
        category=MetricCategory.DEMOGRAPHICS,
        unit="yrs",
        higher_is_better=False,
        decimals=1,
        label_i18n={"en": "Average Age", "de": "Durchschnittsalter"},
        description_i18n={
            "en": "Mean resident age in years (Indikatorenatlas 2025).",
            "de": "Durchschnittsalter der Bevölkerung in Jahren (Indikatorenatlas 2025).",
        },
    ),
    MetricDef(
        key="single_households_pct",
        category=MetricCategory.DEMOGRAPHICS,
        unit="%",
        higher_is_better=False,
        decimals=1,
        label_i18n={"en": "Single Households", "de": "Einpersonenhaushalte"},
        description_i18n={
            "en": "Share of single-person households (Indikatorenatlas 2025).",
            "de": "Anteil der Einpersonenhaushalte (Indikatorenatlas 2025).",
        },
    ),
)

MUNICH_PROFILES: tuple[ScoreProfile, ...] = (
    ScoreProfile(
        id="balanced",
        name_i18n={"en": "Balanced", "de": "Ausgewogen"},
        weights={
            "rent_net_cold_eur_sqm": 1.5,
            "transit_score": 1.2,
            "green_space_pct": 1.0,
            "amenities_15min": 1.2,
            "schools_per_10k": 0.8,
            "avg_apartment_sqm": 0.7,
        },
    ),
    ScoreProfile(
        id="value",
        name_i18n={"en": "Best Value", "de": "Preis-Leistung"},
        weights={
            "rent_net_cold_eur_sqm": 2.5,
            "transit_score": 1.5,
            "green_space_pct": 0.8,
            "amenities_15min": 1.0,
            "schools_per_10k": 0.5,
            "avg_apartment_sqm": 1.2,
        },
    ),
    ScoreProfile(
        id="family",
        name_i18n={"en": "Family & Green", "de": "Familie & Grün"},
        weights={
            "rent_net_cold_eur_sqm": 1.2,
            "transit_score": 1.0,
            "green_space_pct": 2.2,
            "amenities_15min": 1.0,
            "schools_per_10k": 2.2,
            "avg_apartment_sqm": 1.8,
        },
    ),
    ScoreProfile(
        id="urban",
        name_i18n={"en": "Urban & Transit", "de": "Urban & ÖPNV"},
        weights={
            "rent_net_cold_eur_sqm": 0.8,
            "transit_score": 2.5,
            "green_space_pct": 0.8,
            "amenities_15min": 2.2,
            "schools_per_10k": 0.3,
            "avg_apartment_sqm": 0.5,
        },
    ),
)

MUNICH_PACK = CityPack(
    city_id=MUNICH_CITY_ID,
    country_code=MUNICH_COUNTRY_CODE,
    name_i18n={"en": "Munich", "de": "München"},
    currency=MUNICH_CURRENCY,
    default_locale="de",
    center_lat=MUNICH_CENTER_LAT,
    center_lon=MUNICH_CENTER_LON,
    default_zoom=MUNICH_DEFAULT_ZOOM,
    sources=MUNICH_SOURCES,
    metrics=MUNICH_METRICS,
    default_profiles=MUNICH_PROFILES,
)
