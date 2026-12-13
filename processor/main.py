#!/usr/bin/env python3
"""Entry point for Module C (Data Processor + REST API + Built-in Visual Monitor GUI)."""

from __future__ import annotations

import argparse
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional

import uvicorn

from api.routes import create_app
from database import DEFAULT_DB_PATH, MicroclimateDB, seed_demo_data
from mqtt_ingestor import MQTTIngestor


def build_server(
    broker_host: str = "127.0.0.1",
    broker_port: int = 1883,
    db_path: Optional[Path] = None,
    seed_demo: bool = False,
    seed_limit: int = 240,
    enable_mqtt: bool = True,
):
    db = MicroclimateDB(db_path=db_path or DEFAULT_DB_PATH)
    ingestor = MQTTIngestor(db=db, host=broker_host, port=broker_port)

    if seed_demo:
        report = seed_demo_data(db, ingestor.alert_engine, limit_per_metric=seed_limit)
        ingestor.dropped_records += report["dropped_dirty"]
        print(f"[PROCESSOR][SEED] Loaded demo dataset: {report}")

    app = create_app(db=db, ingestor=ingestor)

    @asynccontextmanager
    async def lifespan(_app):
        if enable_mqtt:
            ingestor.start()
        try:
            yield
        finally:
            if enable_mqtt:
                ingestor.stop()

    app.router.lifespan_context = lifespan
    return app


def main() -> None:
    parser = argparse.ArgumentParser(description="Microclimate Data Processor Service (Module C)")
    parser.add_argument("--broker", default="127.0.0.1", help="MQTT Broker IP")
    parser.add_argument("--broker-port", type=int, default=1883, help="MQTT Broker TCP port")
    parser.add_argument("--host", default="0.0.0.0", help="HTTP API bind host")
    parser.add_argument("--port", type=int, default=8000, help="HTTP API port")
    parser.add_argument("--db", default=None, help="Custom SQLite DB file path")
    parser.add_argument(
        "--seed-demo",
        action="store_true",
        help="Preload sample multi-zone dataset into SQLite on startup for standalone demo",
    )
    parser.add_argument("--seed-limit", type=int, default=240, help="Records per metric when using --seed-demo")
    args = parser.parse_args()

    app = build_server(
        broker_host=args.broker,
        broker_port=args.broker_port,
        db_path=Path(args.db) if args.db else None,
        seed_demo=args.seed_demo,
        seed_limit=args.seed_limit,
    )
    print("============================================================")
    print(f" 微气候数据处理与分析引擎 (Data Processor) 已启动")
    print(f" 监控图形界面 : http://127.0.0.1:{args.port}/monitor")
    print(f" API 文档     : http://127.0.0.1:{args.port}/docs")
    print(f" MQTT Broker  : {args.broker}:{args.broker_port}")
    print("============================================================")
    uvicorn.run(app, host=args.host, port=args.port)


if __name__ == "__main__":
    main()
