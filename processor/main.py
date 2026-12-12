#!/usr/bin/env python3
"""Entry point for Module C (Data Processor + REST API + Monitor UI)."""

from __future__ import annotations

import argparse
from contextlib import asynccontextmanager

import uvicorn

from api.routes import create_app
from database import MicroclimateDB
from mqtt_ingestor import MQTTIngestor


def build_server(broker_host: str, broker_port: int):
    db = MicroclimateDB()
    ingestor = MQTTIngestor(db=db, host=broker_host, port=broker_port)
    app = create_app(db=db, ingestor=ingestor)

    @asynccontextmanager
    async def lifespan(_app):
        ingestor.start()
        try:
            yield
        finally:
            ingestor.stop()

    app.router.lifespan_context = lifespan
    return app


def main() -> None:
    parser = argparse.ArgumentParser(description="Microclimate Data Processor Service")
    parser.add_argument("--broker", default="127.0.0.1", help="MQTT Broker IP")
    parser.add_argument("--broker-port", type=int, default=1883, help="MQTT Broker TCP port")
    parser.add_argument("--host", default="0.0.0.0", help="HTTP API bind host")
    parser.add_argument("--port", type=int, default=8000, help="HTTP API port")
    args = parser.parse_args()

    app = build_server(args.broker, args.broker_port)
    print(f"[PROCESSOR] Starting API + Monitor UI on http://{args.host}:{args.port}/monitor")
    uvicorn.run(app, host=args.host, port=args.port)


if __name__ == "__main__":
    main()
