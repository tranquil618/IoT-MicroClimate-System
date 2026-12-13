"""Comprehensive unit & integration tests for Module C (Data Processor).

Verifies:
1. All 4 forecasting models (poly, ridge, holt, rf) on real Zone_A data
2. Non-uniform timestamp parsing & physical bounds clamping
3. Real Pearson correlation accuracy & meteorological insights
4. Single-metric + composite alert engine & deduplication
5. MQTTIngestor dirty-value cleaning, loopback guard, and meta upsert
6. All 7 interface_spec.md REST API endpoints + /monitor + /predict/compare + CSV export
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

PROCESSOR_DIR = Path(__file__).resolve().parents[1]
ROOT_DIR = PROCESSOR_DIR.parent
for p in (str(PROCESSOR_DIR), str(ROOT_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from analytics.alert_engine import AlertEngine  # noqa: E402
from analytics.correlation import compute_correlation  # noqa: E402
from analytics.predictor import SUPPORTED_MODELS, compare_models, predict_series  # noqa: E402
from api.routes import create_app  # noqa: E402
from database import MicroclimateDB, seed_demo_data  # noqa: E402
from mqtt_ingestor import MQTTIngestor  # noqa: E402


@pytest.fixture()
def seeded_env(tmp_path: Path):
    db = MicroclimateDB(db_path=tmp_path / "test_microclimate.db")
    ingestor = MQTTIngestor(db=db, host="127.0.0.1", port=1883)
    report = seed_demo_data(db, ingestor.alert_engine, limit_per_metric=180)
    ingestor.dropped_records += report["dropped_dirty"]
    app = create_app(db=db, ingestor=ingestor)
    client = TestClient(app)
    return db, ingestor, client, report


def test_real_dataset_forecasting_models(seeded_env):
    db, _, _, _ = seeded_env
    for metric in ("temperature", "humidity", "pressure"):
        series = db.get_history("Zone_A", metric, limit=72)
        assert len(series) == 72

        for model in SUPPORTED_MODELS:
            res = predict_series(series, horizon=12, model=model, metric=metric)
            assert res["model"] == model
            assert len(res["history"]) == 72
            assert len(res["fitted"]) == 72
            assert len(res["forecast"]) == 12
            assert res["metrics"]["rmse"] >= 0
            assert res["metrics"]["mae"] >= 0
            # Temperature & pressure must have strong fit across all 4 models;
            # on noisy humidity windows, autoregressive models (rf/ridge) maintain high R²
            # while global/smoothing models keep MAE within <= 5.5% RH.
            if metric in ("temperature", "pressure"):
                assert res["metrics"]["r2"] >= 0.78, f"{metric}/{model} r2 too low: {res['metrics']}"
            elif model in ("rf", "ridge"):
                assert res["metrics"]["r2"] >= 0.50, f"{metric}/{model} r2 too low: {res['metrics']}"
                assert res["metrics"]["mae"] <= 4.0
            else:
                assert res["metrics"]["r2"] > 0.0, f"{metric}/{model} r2 should be positive: {res['metrics']}"
                assert res["metrics"]["mae"] <= 5.5
            if metric == "humidity":
                assert all(0.0 <= p["value"] <= 100.0 for p in res["forecast"])
            if metric == "pressure":
                assert all(940.0 <= p["value"] <= 1070.0 for p in res["forecast"])

    cmp_rows = compare_models(db.get_history("Zone_A", "temperature", limit=72), horizon=12, metric="temperature")
    assert len(cmp_rows) == 4
    # Sorted ascending by RMSE
    rmses = [r["rmse"] for r in cmp_rows]
    assert rmses == sorted(rmses)


def test_real_correlation_and_insights(seeded_env):
    db, _, _, _ = seeded_env
    aligned = db.get_aligned_series("Zone_A", window=180)
    assert len(aligned) >= 150
    corr = compute_correlation(aligned)
    assert corr["sample_count"] == len(aligned)
    mat = corr["matrix"]
    # Symmetry & diagonal = 1.0
    for m in ("temperature", "humidity", "pressure"):
        assert mat[m][m] == 1.0
    assert mat["temperature"]["humidity"] == mat["humidity"]["temperature"]
    # Real meteorological dataset has negative temperature-humidity correlation
    assert mat["temperature"]["humidity"] < 0
    assert len(corr["insights"]) >= 3
    assert len(corr["scatter_th"]) <= 180


def test_alert_engine_single_composite_and_dedup():
    engine = AlertEngine()
    # Low temp triggers LOW_TEMP
    res1 = engine.evaluate("Zone_A", "temperature", -2.0, "2014-02-14T04:00:00")
    assert any(a["rule_code"] == "LOW_TEMP" for a in res1)

    # Composite rule: pressure <= 998 AND humidity >= 85
    res_p = engine.evaluate("Zone_C", "pressure", 994.0, "2014-02-15T06:00:00")
    assert any(a["rule_code"] == "LOW_PRESSURE" for a in res_p)
    assert not any(a["rule_code"] == "STORM_PRECURSOR" for a in res_p)

    res_h = engine.evaluate("Zone_C", "humidity", 89.0, "2014-02-15T06:00:00")
    assert any(a["rule_code"] == "STORM_PRECURSOR" and a["level"] == "critical" for a in res_h)

    # Sending temperature at same timestamp must NOT fire duplicate STORM_PRECURSOR
    res_t = engine.evaluate("Zone_C", "temperature", 8.0, "2014-02-15T06:00:00")
    assert not any(a["rule_code"] == "STORM_PRECURSOR" for a in res_t)


def test_mqtt_ingestor_cleaning_and_loopback_guard(tmp_path: Path):
    db = MicroclimateDB(db_path=tmp_path / "ingest.db")
    ingestor = MQTTIngestor(db=db)

    # 1. Meta ingestion
    meta_payload = json.dumps({"zone_id": "Zone_A", "name": "测试站", "x": 100, "y": 200, "status": "online"})
    ingestor.process_message("microclimate/Zone_A/meta", meta_payload)
    zones = db.list_zones()
    assert len(zones) == 1 and zones[0]["status"] == "online"

    # 2. Sensor payload with 1 valid string number + 1 empty dirty string
    mixed_payload = json.dumps({"2014-02-25T15:50:00": "-1.5", "2014-02-25T16:00:00": ""})
    res = ingestor.process_message("microclimate/Zone_A/temperature", mixed_payload)
    assert res["ingested"] == 1
    assert res["dropped"] == 1
    assert res["alerts"] == 1  # -1.5 <= 0.0 triggers LOW_TEMP
    assert ingestor.dropped_records == 1

    # 3. Alert topic loopback must be ignored
    loop_res = ingestor.process_message("microclimate/Zone_A/alert", json.dumps({"id": 99}))
    assert loop_res == {"ingested": 0, "dropped": 0, "alerts": 0}


def test_all_rest_api_endpoints_match_interface_spec(seeded_env):
    _, _, client, report = seeded_env
    assert report["inserted_readings"] > 1000
    assert report["dropped_dirty"] > 0

    # 1. /api/v1/health
    r = client.get("/api/v1/health")
    assert r.status_code == 200
    body = r.json()
    assert body["code"] == 0
    assert body["data"]["total_records"] > 1000
    assert body["data"]["dropped_records"] > 0
    assert set(body["data"]["active_zones"]) == {"Zone_A", "Zone_B", "Zone_C"}

    # 2. /api/v1/zones
    r = client.get("/api/v1/zones")
    zones = r.json()["data"]
    assert len(zones) == 3
    for z in zones:
        assert "latest" in z and "temperature" in z["latest"]
        assert z["alert_level"] in {"normal", "info", "warning", "critical"}

    # 3. /api/v1/history
    r = client.get("/api/v1/history", params={"zone_id": "Zone_A", "metric": "temperature", "limit": 50})
    hist = r.json()["data"]
    assert hist["count"] == 50 and hist["unit"] == "℃"
    ts_list = [p["timestamp"] for p in hist["series"]]
    assert ts_list == sorted(ts_list)

    # 4. /api/v1/predict (all 4 models)
    for model in SUPPORTED_MODELS:
        r = client.get(
            "/api/v1/predict",
            params={"zone_id": "Zone_A", "metric": "temperature", "window": 72, "horizon": 12, "model": model},
        )
        p = r.json()
        assert p["code"] == 0
        assert set(p["data"]["metrics"].keys()) == {"rmse", "mae", "r2"}
        assert len(p["data"]["forecast"]) == 12

    # 5. /api/v1/predict/compare
    r = client.get("/api/v1/predict/compare", params={"zone_id": "Zone_A", "metric": "temperature"})
    assert r.json()["code"] == 0 and len(r.json()["data"]["models"]) == 4

    # 6. /api/v1/correlation
    r = client.get("/api/v1/correlation", params={"zone_id": "Zone_A", "window": 180})
    corr = r.json()["data"]
    assert corr["sample_count"] > 100
    assert "matrix" in corr and "insights" in corr

    # 7. /api/v1/alerts
    r = client.get("/api/v1/alerts", params={"limit": 20})
    assert r.json()["code"] == 0 and len(r.json()["data"]) > 0

    # 8. /api/v1/export/csv
    r = client.get("/api/v1/export/csv", params={"zone_id": "Zone_A", "metric": "temperature"})
    assert r.status_code == 200
    assert "text/csv" in r.headers["content-type"]
    lines = r.text.strip().splitlines()
    assert lines[0] == "zone_id,metric_type,timestamp,value"
    assert len(lines) > 100

    # 9. /monitor visual GUI page
    r = client.get("/monitor")
    assert r.status_code == 200
    assert "微气候数据处理与分析引擎" in r.text
