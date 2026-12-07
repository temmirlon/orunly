"""Unit tests for open-data ingestion parsers and idempotent storage."""

from pathlib import Path

from orunly.ingestion.munich_indikatorenatlas import parse_indikator_csv
from orunly.ingestion.mvv_gtfs import compute_transit_scores_from_stops
from orunly.ingestion.store import load_ingested_metrics, upsert_ingested_metrics

SAMPLE_INDIKATOR_CSV = """"Indikator","Ausprägung","Jahr","Raumbezug","Indikatorwert"
"Flächennutzung","Wald-, Wasser- und Erholungsfläche","2024","01 Altstadt - Lehel","16.0"
"Flächennutzung","Wald-, Wasser- und Erholungsfläche","2025","Stadt München","24.1"
"Flächennutzung","Wald-, Wasser- und Erholungsfläche","2025","01 Altstadt - Lehel","17.5"
"Flächennutzung","Wald-, Wasser- und Erholungsfläche","2025","03 Maxvorstadt","8.2"
"""


def test_parse_indikator_csv_picks_latest_year_and_districts() -> None:
    period, values = parse_indikator_csv(
        SAMPLE_INDIKATOR_CSV,
        auspraegung="Wald-, Wasser- und Erholungsfläche",
    )
    assert period == "2025"
    assert values == {"01": 17.5, "03": 8.2}


def test_compute_transit_scores_spatial_join() -> None:
    geometries = {
        "01": {
            "type": "Polygon",
            "coordinates": [
                [[11.56, 48.13], [11.59, 48.13], [11.59, 48.15], [11.56, 48.15], [11.56, 48.13]]
            ],
        },
        "22": {
            "type": "Polygon",
            "coordinates": [
                [[11.40, 48.14], [11.43, 48.14], [11.43, 48.16], [11.40, 48.16], [11.40, 48.14]]
            ],
        },
    }
    stops_csv = (
        "stop_id,stop_name,stop_lat,stop_lon\n"
        "s1,Marienplatz,48.137,11.575\n"
        "s2,Odeonsplatz,48.142,11.577\n"
        "s3,Stachus,48.139,11.566\n"
        "s4,Aubing,48.150,11.415\n"
    )
    scores = compute_transit_scores_from_stops(stops_csv, geometries)
    assert scores["01"] > scores["22"]
    assert 45.0 <= scores["22"] <= 100.0
    assert 45.0 <= scores["01"] <= 100.0


def test_upsert_ingested_metrics_is_idempotent(tmp_path: Path) -> None:
    record = {
        "region_id": "de-by-munich-sb01",
        "metric_key": "green_space_pct",
        "value": 17.5,
        "period": "2025",
        "source_id": "munich_open_data",
        "fetched_at": "2026-12-07T12:00:00+00:00",
    }
    upsert_ingested_metrics(tmp_path, [record])
    upsert_ingested_metrics(tmp_path, [{**record, "value": 18.0}])
    loaded = load_ingested_metrics(tmp_path)
    assert loaded["de-by-munich-sb01"]["green_space_pct"]["value"] == 18.0
