"""MQTT subscriber & data ingestion pipeline for Module C (Processor)."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Optional

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import paho.mqtt.client as mqtt  # noqa: E402
from shared.protocol import (  # noqa: E402
    VALID_METRICS,
    build_topic,
    decode_sensor_payload,
    parse_topic,
)

from analytics.alert_engine import AlertEngine  # noqa: E402
from database import MicroclimateDB  # noqa: E402


class MQTTIngestor:
    def __init__(self, db: MicroclimateDB, host: str = "127.0.0.1", port: int = 1883) -> None:
        self.db = db
        self.host = host
        self.port = port
        self.connected = False
        self.dropped_records = 0
        self.alert_engine = AlertEngine()
        self._client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="microclimate-processor")
        self._client.on_connect = self._on_connect
        self._client.on_disconnect = self._on_disconnect
        self._client.on_message = self._on_message

    def _on_connect(self, client, _userdata, _flags, reason_code, _properties=None) -> None:
        self.connected = not reason_code.is_failure
        if self.connected:
            client.subscribe("microclimate/+/+", qos=1)
            print(f"[PROCESSOR][MQTT] Connected to {self.host}:{self.port}, subscribed microclimate/+/+")

    def _on_disconnect(self, _client, _userdata, _disconnect_flags, _reason_code, _properties=None) -> None:
        self.connected = False

    def _on_message(self, _client, _userdata, msg) -> None:
        parsed = parse_topic(msg.topic)
        if not parsed:
            return
        zone_id, suffix = parsed

        # Prevent loopback on self-published alerts
        if suffix == "alert":
            return

        if suffix == "meta":
            try:
                meta = json.loads(msg.payload.decode("utf-8", errors="replace"))
                meta.setdefault("zone_id", zone_id)
                self.db.upsert_zone(meta)
            except Exception as exc:
                print(f"[PROCESSOR][WARN] Invalid meta payload on {msg.topic}: {exc}")
            return

        if suffix in VALID_METRICS:
            try:
                valid_pairs, dropped = decode_sensor_payload(msg.payload)
                self.dropped_records += dropped
                for ts, val in valid_pairs:
                    self.db.upsert_reading(zone_id, suffix, ts, val)
                    alerts = self.alert_engine.evaluate(zone_id, suffix, val, ts)
                    for alert in alerts:
                        alert_id = self.db.insert_alert(alert)
                        alert["id"] = alert_id
                        self._client.publish(
                            build_topic(zone_id, "alert"),
                            json.dumps(alert, ensure_ascii=False),
                            qos=1,
                            retain=False,
                        )
            except Exception as exc:
                self.dropped_records += 1
                print(f"[PROCESSOR][WARN] Failed to ingest {msg.topic}: {exc}")

    def start(self) -> None:
        self._client.connect_async(self.host, self.port, keepalive=60)
        self._client.loop_start()

    def stop(self) -> None:
        self._client.loop_stop()
        self._client.disconnect()
