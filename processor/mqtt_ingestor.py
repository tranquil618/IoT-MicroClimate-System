"""MQTT subscriber & data ingestion pipeline for Module C (Processor).

Subscribes to `microclimate/+/+`, ignores self-published `alert` topics to avoid loops,
cleans empty/malformed values, persists to SQLite, evaluates single + composite alert rules,
and publishes triggered alerts to `microclimate/{zone_id}/alert`.
"""

from __future__ import annotations

import json
import sys
import threading
from collections import deque
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Deque, Dict, List, Optional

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
        self.received_messages = 0
        self.ingested_readings = 0
        self.dropped_records = 0
        self.alerts_published = 0
        self.last_message_at: Optional[str] = None
        self._recent_logs: Deque[Dict[str, Any]] = deque(maxlen=40)
        self._lock = threading.Lock()
        self.alert_engine = AlertEngine()

        self._client = mqtt.Client(
            mqtt.CallbackAPIVersion.VERSION2,
            client_id="microclimate-processor",
        )
        self._client.on_connect = self._on_connect
        self._client.on_disconnect = self._on_disconnect
        self._client.on_message = self._on_message
        self._client.reconnect_delay_set(min_delay=1, max_delay=10)

    def _log_event(self, kind: str, topic: str, detail: str) -> None:
        now = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
        with self._lock:
            self.last_message_at = now
            self._recent_logs.appendleft({"time": now, "kind": kind, "topic": topic, "detail": detail})

    def get_recent_logs(self, limit: int = 25) -> List[Dict[str, Any]]:
        with self._lock:
            return list(self._recent_logs)[:limit]

    def _on_connect(self, client, _userdata, _flags, reason_code, _properties=None) -> None:
        self.connected = not reason_code.is_failure
        if self.connected:
            client.subscribe("microclimate/+/+", qos=1)
            self._log_event("system", "microclimate/+/+", f"已连接 Broker {self.host}:{self.port}")
            print(f"[PROCESSOR][MQTT] Connected to {self.host}:{self.port}, subscribed microclimate/+/+")

    def _on_disconnect(self, _client, _userdata, _disconnect_flags, reason_code, _properties=None) -> None:
        self.connected = False
        self._log_event("system", "-", f"与 Broker 断开连接 ({reason_code})，等待自动重连")

    def process_message(self, topic: str, payload_bytes: bytes | str) -> Dict[str, int]:
        """Core deterministic message handler (also directly callable in unit tests)."""
        parsed = parse_topic(topic)
        if not parsed:
            return {"ingested": 0, "dropped": 0, "alerts": 0}
        zone_id, suffix = parsed

        # Prevent loopback on self-published alerts
        if suffix == "alert":
            return {"ingested": 0, "dropped": 0, "alerts": 0}

        self.received_messages += 1

        if suffix == "meta":
            try:
                text = (
                    payload_bytes.decode("utf-8", errors="replace")
                    if isinstance(payload_bytes, bytes)
                    else payload_bytes
                )
                meta = json.loads(text)
                meta.setdefault("zone_id", zone_id)
                self.db.upsert_zone(meta)
                self._log_event("meta", topic, f"节点 {zone_id} 状态更新: {meta.get('status', 'online')}")
            except Exception as exc:
                self.dropped_records += 1
                self._log_event("error", topic, f"元数据解析失败: {exc}")
            return {"ingested": 0, "dropped": 0, "alerts": 0}

        if suffix in VALID_METRICS:
            ingested = 0
            alerts_cnt = 0
            try:
                valid_pairs, dropped = decode_sensor_payload(payload_bytes)
                self.dropped_records += dropped
                if dropped > 0:
                    self._log_event("clean", topic, f"清洗过滤 {dropped} 条空值/非法记录")
                for ts, val in valid_pairs:
                    self.db.upsert_reading(zone_id, suffix, ts, val)
                    ingested += 1
                    self.ingested_readings += 1
                    triggered = self.alert_engine.evaluate(zone_id, suffix, val, ts)
                    for alert in triggered:
                        alert_id = self.db.insert_alert(alert)
                        alert["id"] = alert_id
                        alerts_cnt += 1
                        self.alerts_published += 1
                        if self.connected:
                            self._client.publish(
                                build_topic(zone_id, "alert"),
                                json.dumps(alert, ensure_ascii=False),
                                qos=1,
                                retain=False,
                            )
                        self._log_event("alert", build_topic(zone_id, "alert"), alert["message"])
                if valid_pairs:
                    last_ts, last_val = valid_pairs[-1]
                    self._log_event("data", topic, f"{last_ts} -> {last_val}")
                return {"ingested": ingested, "dropped": dropped, "alerts": alerts_cnt}
            except Exception as exc:
                self.dropped_records += 1
                self._log_event("error", topic, f"数据解析失败: {exc}")
                return {"ingested": 0, "dropped": 1, "alerts": 0}

        return {"ingested": 0, "dropped": 0, "alerts": 0}

    def _on_message(self, _client, _userdata, msg) -> None:
        self.process_message(msg.topic, msg.payload)

    def start(self) -> None:
        try:
            self._client.connect_async(self.host, self.port, keepalive=60)
            self._client.loop_start()
        except Exception as exc:
            print(f"[PROCESSOR][WARN] MQTT start error: {exc}")

    def stop(self) -> None:
        try:
            self._client.loop_stop()
            self._client.disconnect()
        except Exception:
            pass
