"""FastAPI routes strictly following docs/interface_spec.md Section 4.

Includes a lightweight built-in `/monitor` HTML view so the Processor node also has
its own graphical interface during the 4-node classroom defense.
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
from analytics.predictor import predict_series  # noqa: E402
from database import MicroclimateDB  # noqa: E402
from mqtt_ingestor import MQTTIngestor  # noqa: E402


def ok(data: Any) -> Dict[str, Any]:
    return {"code": 0, "message": "ok", "data": data}


def err(code: int, message: str) -> Dict[str, Any]:
    return {"code": code, "message": message, "data": None}


def create_app(db: MicroclimateDB, ingestor: MQTTIngestor) -> FastAPI:
    app = FastAPI(title="Microclimate Data Processor API", version="1.0.0")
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
        stats = db.get_stats()
        return f"""
        <!doctype html>
        <html lang="zh-CN">
        <head><meta charset="utf-8"><title>数据处理与分析端控制台 (Processor)</title></head>
        <body style="font-family: -apple-system, sans-serif; max-width: 820px; margin: 40px auto; padding: 0 16px;">
            <h2>微气候数据处理与分析引擎 (Data Processor)</h2>
            <p>MQTT Broker: <b>{ingestor.host}:{ingestor.port}</b> | 状态: <b>{"已连接" if ingestor.connected else "未连接"}</b></p>
            <ul>
                <li>已入库有效读数：{stats["total_records"]} 条</li>
                <li>已清洗空值/脏数据：{ingestor.dropped_records} 条</li>
                <li>已记录告警：{stats["alert_count"]} 条</li>
            </ul>
            <p>
                <a href="/api/v1/health">JSON 状态</a> |
                <a href="/api/v1/zones">区域列表</a> |
                <a href="/api/v1/export/csv">导出 CSV 报表</a> |
                <a href="/docs">Swagger API 文档</a>
            </p>
            <p style="color:#666;">TODO (模块 C)：可在此页面补充拟合误差（RMSE/R²）卡片与入库趋势小图，方便答辩单独展示数据处理端 GUI。</p>
        </body>
        </html>
        """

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

            latest: Dict[str, Any] = {}
            latest_ts = None
            for m in VALID_METRICS:
                hist = db.get_history(zid, m, limit=1)
                if hist:
                    latest[m] = hist[-1]["value"]
                    latest_ts = hist[-1]["timestamp"]
            latest["timestamp"] = latest_ts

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
        series = db.get_history(zone_id, metric, limit=window)
        if len(series) < 12:
            return err(404, f"数据不足（当前 {len(series)} 条，至少需要 12 条才能预测）")
        pred = predict_series(series, horizon=horizon, model=model)
        pred["zone_id"] = zone_id
        pred["metric"] = metric
        return ok(pred)

    @app.get("/api/v1/correlation")
    def get_correlation(
        zone_id: str = Query(...),
        window: int = Query(300, ge=10, le=2000),
    ) -> Dict[str, Any]:
        # Align the 3 metrics by timestamp
        maps = {
            m: {r["timestamp"]: r["value"] for r in db.get_history(zone_id, m, limit=window)}
            for m in VALID_METRICS
        }
        common_ts = sorted(set(maps["temperature"]) & set(maps["humidity"]) & set(maps["pressure"]))
        aligned = [
            {
                "timestamp": ts,
                "temperature": maps["temperature"][ts],
                "humidity": maps["humidity"][ts],
                "pressure": maps["pressure"][ts],
            }
            for ts in common_ts
        ]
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
                for row in db.get_history(zid, m, limit=5000):
                    writer.writerow([zid, m, row["timestamp"], row["value"]])
        buf.seek(0)
        return StreamingResponse(
            iter([buf.getvalue()]),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": "attachment; filename=microclimate_export.csv"},
        )

    return app
