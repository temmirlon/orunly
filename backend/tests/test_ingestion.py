"""Unit tests for open-data ingestion parsers and idempotent storage."""

from pathlib import Path

from orunly.ingestion.munich_indikatorenatlas import parse_indikator_csv
from orunly.ingestion.mvv_gtfs import compute_transit_scores_from_stops
from orunly.ingestion.osm_amenities import compute_amenity_scores
from orunly.ingestion.store import load_ingested_metrics, upsert_ingested_metrics
from orunly.ingestion.zensus2022 import aggregate_zensus_area_100m, aggregate_zensus_rent_100m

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


def test_zensus2022_100m_aggregation() -> None:
    from pyproj import Transformer

    tr = Transformer.from_crs("EPSG:4326", "EPSG:3035", always_xy=True)
    x1, y1 = tr.transform(11.575, 48.137)
    x2, y2 = tr.transform(11.576, 48.138)
    geometries = {
        "01": {
            "type": "Polygon",
            "coordinates": [
                [[11.56, 48.13], [11.59, 48.13], [11.59, 48.15], [11.56, 48.15], [11.56, 48.13]]
            ],
        }
    }
    rent_csv = (
        "GITTER_ID_100m;x_mp_100m;y_mp_100m;durchschnMieteQM;AnzahlWohnungen;werterlaeuternde_Zeichen\n"
        f"c1;{int(x1)};{int(y1)};14,00;10;\n"
        f"c2;{int(x2)};{int(y2)};18,00;30;\n"
    )
    avgs, features = aggregate_zensus_rent_100m(rent_csv, geometries)
    assert avgs["01"] == 17.0
    assert len(features) == 2

    area_csv = (
        "GITTER_ID_100m;x_mp_100m;y_mp_100m;durchschnFlaechejeWohn;werterlaeuternde_Zeichen\n"
        f"c1;{int(x1)};{int(y1)};60,0;\n"
        f"c2;{int(x2)};{int(y2)};80,0;\n"
    )
    area_avgs = aggregate_zensus_area_100m(area_csv, geometries)
    assert area_avgs["01"] == 70.0


def test_compute_amenity_scores() -> None:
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
    elements = [
        {"lat": 48.137, "lon": 11.575},
        {"lat": 48.140, "lon": 11.576},
        {"lat": 48.142, "lon": 11.578},
        {"lat": 48.150, "lon": 11.415},
    ]
    scores = compute_amenity_scores(elements, geometries)
    assert scores["01"] > scores["22"]
