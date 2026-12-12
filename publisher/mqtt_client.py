"""MQTT client wrapper for the Publisher module (Module B).

Implements connection management, LWT offline status, retained meta publishing,
and standard sensor payload publishing strictly following docs/interface_spec.md.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Callable, Dict, Optional

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import paho.mqtt.client as mqtt  # noqa: E402
from shared.protocol import (  # noqa: E402
    build_meta_payload,
    build_topic,
    encode_sensor_payload,
)


class PublisherMQTTClient:
    def __init__(
        self,
        client_id: str = "microclimate-publisher-gui",
        on_status_change: Optional[Callable[[bool, str], None]] = None,
    ) -> None:
        self.client_id = client_id
        self.on_status_change = on_status_change
        self.connected = False
        self._active_zones: Dict[str, Dict[str, Any]] = {}
        self._client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=client_id)
        self._client.on_connect = self._handle_connect
        self._client.on_disconnect = self._handle_disconnect
        self._client.reconnect_delay_set(min_delay=1, max_delay=10)

    def _handle_connect(self, _client, _userdata, _flags, reason_code, _properties=None) -> None:
        self.connected = not reason_code.is_failure
        if self.on_status_change:
            self.on_status_change(self.connected, f"MQTT connect: {reason_code}")

    def _handle_disconnect(self, _client, _userdata, _disconnect_flags, reason_code, _properties=None) -> None:
        self.connected = False
        if self.on_status_change:
            self.on_status_change(False, f"MQTT disconnect: {reason_code}")

    def connect(self, host: str, port: int = 1883, primary_zone_cfg: Optional[Dict[str, Any]] = None) -> None:
        if primary_zone_cfg:
            self._client.will_set(
                build_topic(primary_zone_cfg["zone_id"], "meta"),
                build_meta_payload(primary_zone_cfg, status="offline"),
                qos=1,
                retain=True,
            )
        self._client.connect(host, port, keepalive=60)
        self._client.loop_start()

    def publish_zone_meta(self, zone_cfg: Dict[str, Any], status: str = "online") -> None:
        zone_id = zone_cfg["zone_id"]
        if status == "online":
            self._active_zones[zone_id] = zone_cfg
        self._client.publish(
            build_topic(zone_id, "meta"),
            build_meta_payload(zone_cfg, status=status),
            qos=1,
            retain=True,
        )

    def publish_reading(self, zone_id: str, metric: str, timestamp: str, value: Optional[float]) -> str:
        """Publish a single reading and return the serialized payload."""
        topic = build_topic(zone_id, metric)
        payload = encode_sensor_payload(timestamp, "" if value is None else value)
        self._client.publish(topic, payload, qos=1, retain=False)
        return payload

    def disconnect(self) -> None:
        for zone_cfg in list(self._active_zones.values()):
            self.publish_zone_meta(zone_cfg, status="offline")
        self._active_zones.clear()
        self._client.loop_stop()
        self._client.disconnect()
