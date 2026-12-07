"""Named constants — no magic numbers or strings scattered across the codebase."""

from typing import Final

APP_NAME: Final = "orunly"
APP_VERSION: Final = "0.1.0"
API_V1_PREFIX: Final = "/api/v1"

DEFAULT_ENV: Final = "development"
DEFAULT_LOG_LEVEL: Final = "INFO"
DEFAULT_LOG_DIR: Final = "logs"
DEFAULT_DATA_DIR: Final = "data"
DEFAULT_LOG_FILE_NAME: Final = "orunly.jsonl"
LOG_MAX_BYTES: Final = 10 * 1024 * 1024
LOG_BACKUP_COUNT: Final = 5
REQUEST_ID_HEADER: Final = "X-Request-ID"

SCORE_SCALE_MIN: Final = 0.0
SCORE_SCALE_MAX: Final = 100.0
SCORE_NEUTRAL: Final = 50.0
PRO_THRESHOLD_SCORE: Final = 68.0
CON_THRESHOLD_SCORE: Final = 38.0
MAX_COMPARE_REGIONS: Final = 4
MIN_COMPARE_REGIONS: Final = 2

HTTP_TIMEOUT_SECONDS: Final = 30.0
USER_AGENT: Final = f"{APP_NAME}/{APP_VERSION} (+https://github.com/temmirlon/orunly)"

MUNICH_CITY_ID: Final = "de-by-munich"
MUNICH_COUNTRY_CODE: Final = "DE"
MUNICH_CURRENCY: Final = "EUR"
MUNICH_CENTER_LAT: Final = 48.137154
MUNICH_CENTER_LON: Final = 11.576124
MUNICH_DEFAULT_ZOOM: Final = 11.4
MUNICH_WFS_DISTRICTS_URL: Final = (
    "https://geoportal.muenchen.de/geoserver/gsm_wfs/ows"
    "?service=WFS&version=1.0.0&request=GetFeature"
    "&typeName=gsm_wfs:vablock_stadtbezirk"
    "&outputFormat=application/json&srsName=EPSG:4326"
)
MUNICH_CKAN_API_URL: Final = "https://opendata.muenchen.de/api/3/action/package_show"
MUNICH_INDIKATOR_FLAECHEN_PKG: Final = "indikatorenatlas-flaechen-flaechennutzung"
MUNICH_INDIKATOR_KITA_PKG: Final = "indikatorenatlas-kinderbetreuung-betreuungsangebot-83r65mct"
MUNICH_INDIKATOR_DENSITY_PKG: Final = "indikatorenatlas-bevoelkerung-bevoelkerungsdichte-83r65mct"
MUNICH_INDIKATOR_AGE_PKG: Final = "indikatorenatlas-bevoelkerung-durchschnittsalter-83r65mct"
MUNICH_INDIKATOR_SINGLES_PKG: Final = "indikatorenatlas-bevoelkerung-einpersonenhaushalte-83r65mct"
# Official Bavaria VPI Nettokaltmieten factor (LfStat Bayern: 2022 avg 103.5 -> late 2026 ~114.5)
BAVARIA_RENT_INDEX_2022_TO_2026: Final = 114.5 / 103.5
MVV_GTFS_URL: Final = (
    "https://www.mvv-muenchen.de/fileadmin/mediapool/developer/opendata/gesamt_gtfs.zip"
)
ZENSUS2022_RENT_100M_URL: Final = (
    "https://www.destatis.de/static/DE/zensus/gitterdaten/"
    "Durchschnittliche_Nettokaltmiete_und_Anzahl_der_Wohnungen.zip"
)
ZENSUS2022_AREA_100M_URL: Final = (
    "https://www.destatis.de/static/DE/zensus/gitterdaten/"
    "Durchschnittliche_Flaeche_je_Wohnung_in_Gitterzellen.zip"
)
OVERPASS_API_URL: Final = "https://overpass-api.de/api/interpreter"
NOMINATIM_SEARCH_URL: Final = "https://nominatim.openstreetmap.org/search"
NOMINATIM_MUNICH_VIEWBOX: Final = "11.36,48.25,11.73,48.06"
