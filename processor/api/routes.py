"""FastAPI routes strictly following docs/interface_spec.md Section 4.

Also exposes `/monitor` (rich offline-ready Data Processor GUI) and auxiliary
endpoints (`/api/v1/predict/compare`, `/api/v1/monitor/summary`, `/api/v1/monitor/seed-demo`).
"""

from __future__ import annotations

import csv
import io
import sys
from pathlib import Path
from typing import Any, Dict, Optional

from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, StreamingResponse

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from shared.protocol import VALID_METRICS, load_shared_config  # noqa: E402

from analytics.correlation import compute_correlation  # noqa: E402
from analytics.predictor import SUPPORTED_MODELS, compare_models, predict_series  # noqa: E402
from api.monitor_ui import render_monitor_html  # noqa: E402
from database import MicroclimateDB, seed_demo_data  # noqa: E402
from mqtt_ingestor import MQTTIngestor  # noqa: E402


def ok(data: Any) -> Dict[str, Any]:
    return {"code": 0, "message": "ok", "data": data}


def err(code: int, message: str) -> Dict[str, Any]:
    return {"code": code, "message": message, "data": None}


def create_app(db: MicroclimateDB, ingestor: MQTTIngestor) -> FastAPI:
    app = FastAPI(
        title="Microclimate Data Processor API",
        version="1.0.0",
        description="基于 MQTT 的区域微气候数据处理、持久化、拟合预测与关联分析引擎（模块 C）",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    shared_cfg = load_shared_config()
    metric_units = {k: v["unit"] for k, v in shared_cfg.get("metrics", {}).items()}

    @app.get("/", response_class=HTMLResponse)
    @app.get("/monitor", response_class=HTMLResponse)
    def monitor_page() -> str:
        return render_monitor_html()

    @app.get("/api/v1/health")
    def health() -> Dict[str, Any]:
        stats = db.get_stats()
        zones = [z["zone_id"] for z in db.list_zones()]
        return ok(
            {
                "mqtt_connected": ingestor.connected,
                "broker": f"{ingestor.host}:{ingestor.port}",
                "total_records": stats["total_records"],
                "dropped_records": ingestor.dropped_records,
                "alert_count": stats["alert_count"],
                "active_zones": zones,
            }
        )

    @app.get("/api/v1/zones")
    def get_zones() -> Dict[str, Any]:
        db_zones = {z["zone_id"]: z for z in db.list_zones()}
        result = []
        for cfg_z in shared_cfg.get("zones", []):
            zid = cfg_z["zone_id"]
            merged = dict(cfg_z)
            if zid in db_zones:
                merged.update(db_zones[zid])
            else:
                merged["status"] = "offline"

            latest = db.get_latest_by_zone(zid)
            recent_alerts = db.get_alerts(zone_id=zid, limit=1)
            alert_level = recent_alerts[0]["level"] if recent_alerts else "normal"
            result.append(
                {
                    "zone_id": zid,
                    "name": merged["name"],
                    "area": merged.get("area", ""),
                    "x": merged.get("x", 0),
                    "y": merged.get("y", 0),
                    "lat": merged.get("lat", 0.0),
                    "lng": merged.get("lng", 0.0),
                    "status": merged.get("status", "offline"),
                    "alert_level": alert_level,
                    "latest": latest,
                }
            )
        return ok(result)

    @app.get("/api/v1/history")
    def get_history(
        zone_id: str = Query(...),
        metric: str = Query(...),
        limit: int = Query(200, ge=1, le=2000),
        start: Optional[str] = None,
        end: Optional[str] = None,
    ) -> Dict[str, Any]:
        if metric not in VALID_METRICS:
            return err(400, f"Invalid metric: {metric}")
        series = db.get_history(zone_id, metric, limit=limit, start=start, end=end)
        return ok(
            {
                "zone_id": zone_id,
                "metric": metric,
                "unit": metric_units.get(metric, ""),
                "count": len(series),
                "series": series,
            }
        )

    @app.get("/api/v1/predict")
    def get_predict(
        zone_id: str = Query(...),
        metric: str = Query(...),
        window: int = Query(72, ge=12, le=500),
        horizon: int = Query(12, ge=1, le=72),
        model: str = Query("poly"),
    ) -> Dict[str, Any]:
        if metric not in VALID_METRICS:
            return err(400, f"Invalid metric: {metric}")
        if model.lower().strip() not in SUPPORTED_MODELS:
            return err(400, f"Invalid model '{model}'. Supported: {', '.join(SUPPORTED_MODELS)}")
        series = db.get_history(zone_id, metric, limit=window)
        if len(series) < 12:
            return err(404, f"数据不足（当前 {len(series)} 条，至少需要 12 条才能进行拟合预测）")
        pred = predict_series(series, horizon=horizon, model=model, metric=metric)
        pred["zone_id"] = zone_id
        pred["metric"] = metric
        return ok(pred)

    @app.get("/api/v1/predict/compare")
    def get_predict_compare(
        zone_id: str = Query(...),
        metric: str = Query(...),
        window: int = Query(72, ge=12, le=500),
        horizon: int = Query(12, ge=1, le=72),
    ) -> Dict[str, Any]:
        if metric not in VALID_METRICS:
            return err(400, f"Invalid metric: {metric}")
        series = db.get_history(zone_id, metric, limit=window)
        if len(series) < 12:
            return err(404, f"数据不足（当前 {len(series)} 条，至少需要 12 条）")
        return ok(
            {
                "zone_id": zone_id,
                "metric": metric,
                "window": len(series),
                "models": compare_models(series, horizon=horizon, metric=metric),
            }
        )

    @app.get("/api/v1/correlation")
    def get_correlation(
        zone_id: str = Query(...),
        window: int = Query(300, ge=10, le=2000),
    ) -> Dict[str, Any]:
        aligned = db.get_aligned_series(zone_id, window=window)
        res = compute_correlation(aligned)
        res["zone_id"] = zone_id
        return ok(res)

    @app.get("/api/v1/alerts")
    def get_alerts(
        zone_id: Optional[str] = None,
        level: Optional[str] = None,
        limit: int = Query(50, ge=1, le=500),
    ) -> Dict[str, Any]:
        return ok(db.get_alerts(zone_id=zone_id, level=level, limit=limit))

    @app.get("/api/v1/export/csv")
    def export_csv(zone_id: Optional[str] = None, metric: Optional[str] = None):
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(["zone_id", "metric_type", "timestamp", "value"])
        target_zones = [zone_id] if zone_id else [z["zone_id"] for z in shared_cfg.get("zones", [])]
        target_metrics = [metric] if metric in VALID_METRICS else list(VALID_METRICS)
        for zid in target_zones:
            for m in target_metrics:
                for row in db.get_history(zid, m, limit=10000):
                    writer.writerow([zid, m, row["timestamp"], row["value"]])
        buf.seek(0)
        return StreamingResponse(
            iter([buf.getvalue()]),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": "attachment; filename=microclimate_export.csv"},
        )

    @app.get("/api/v1/monitor/summary")
    def monitor_summary() -> Dict[str, Any]:
        stats = db.get_stats()
        return ok(
            {
                "mqtt_connected": ingestor.connected,
                "broker": f"{ingestor.host}:{ingestor.port}",
                "total_records": stats["total_records"],
                "dropped_records": ingestor.dropped_records,
                "alert_count": stats["alert_count"],
                "received_messages": ingestor.received_messages,
                "last_message_at": ingestor.last_message_at,
                "zone_summary": db.get_zone_summary(),
                "alert_rules": ingestor.alert_engine.get_rules(),
                "recent_logs": ingestor.get_recent_logs(20),
            }
        )

    @app.post("/api/v1/monitor/seed-demo")
    def trigger_seed_demo(limit: int = Query(240, ge=24, le=1000)) -> Dict[str, Any]:
        report = seed_demo_data(db, ingestor.alert_engine, limit_per_metric=limit)
        ingestor.dropped_records += report["dropped_dirty"]
        return ok(report)

    @app.post("/api/v1/monitor/clear-db")
    def trigger_clear_db() -> Dict[str, Any]:
        db.clear_all()
        ingestor.dropped_records = 0
        ingestor.ingested_readings = 0
        ingestor.received_messages = 0
        return ok({"cleared": True})

    return app
