"""Manage publisher MQTT connections and acknowledge replay frames."""

from __future__ import annotations

import socket
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from ipaddress import IPv6Address
from queue import Empty, SimpleQueue
from threading import Lock, Thread
from time import monotonic
from uuid import uuid4

import paho.mqtt.client as mqtt

from publisher.data_loader import Frame
from shared.protocol import build_meta_payload, build_topic, encode_sensor_payload, get_zones_map


class _ZoneConnection:
    def __init__(self, zone: dict, client_id: str, log: Callable[[str], None]) -> None:
        self.zone_id = zone["zone_id"]
        self._zone = zone
        self._meta_topic = build_topic(self.zone_id, "meta")
        self._log = log
        self._lock = Lock()
        self._closing = False
        self._online: mqtt.MQTTMessageInfo | None = None
        self.acks: SimpleQueue[int] = SimpleQueue()

        # MQTT 3.1.1 permits one Will per client, so each zone has its own connection.
        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=client_id)
        self.client.connect_timeout = 3
        self.client.reconnect_delay_set(min_delay=1, max_delay=10)
        self.client.on_pre_connect = self._set_will
        self.client.on_connect = self._on_connect
        self.client.on_connect_fail = self._on_connect_fail
        self.client.on_disconnect = self._on_disconnect
        self.client.on_publish = self._on_publish

    @property
    def is_ready(self) -> bool:
        online = self._online
        return (
            self.client.is_connected()
            and online is not None
            and online.rc == mqtt.MQTT_ERR_SUCCESS
            and online.is_published()
        )

    def start(self, host: str, port: int) -> None:
        self.client.connect_async(host, port, keepalive=60)
        result = self.client.loop_start()
        if result != mqtt.MQTT_ERR_SUCCESS:
            raise RuntimeError(f"{self.zone_id} MQTT 网络线程启动失败：{mqtt.error_string(result)}")

    def _set_will(self, client, _userdata) -> None:
        client.will_set(
            self._meta_topic, build_meta_payload(self._zone, "offline"), qos=1, retain=True
        )

    def _publish_status(self, status: str) -> mqtt.MQTTMessageInfo:
        return self.client.publish(
            self._meta_topic, build_meta_payload(self._zone, status), qos=1, retain=True
        )

    def _on_connect(self, client, _userdata, _flags, reason, _properties) -> None:
        with self._lock:
            if self._closing:
                client.disconnect()
                return
            if reason.is_failure:
                self._log(f"[{self.zone_id}] Broker 拒绝连接：{reason}，将重试")
                return
            self._online = self._publish_status("online")

        self._log(f"[{self.zone_id}] MQTT 已连接，已发送在线状态")

    def _on_connect_fail(self, _client, _userdata) -> None:
        if not self._closing:
            self._log(f"[{self.zone_id}] MQTT 连接失败，正在等待重试")

    def _on_disconnect(self, _client, _userdata, _flags, reason, _properties) -> None:
        self._online = None
        if not self._closing:
            self._log(f"[{self.zone_id}] MQTT 连接断开：{reason}，将自动重连")

    def _on_publish(self, _client, _userdata, mid, _reason, _properties) -> None:
        self.acks.put(mid)

    def begin_close(self) -> mqtt.MQTTMessageInfo | None:
        with self._lock:
            self._closing = True
            if self.client.is_connected() and self._online is not None:
                return self._publish_status("offline")
            return None

    def stop(self, use_will: bool) -> None:
        if use_will:
            # End TCP before sending DISCONNECT so the broker retains the Will.
            connection = self.client.socket()
            if isinstance(connection, socket.socket):
                try:
                    connection.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass
        self.client.disconnect()
        # loop_stop() can wait on an in-flight DNS lookup or socket connection.
        Thread(target=self.client.loop_stop, daemon=True).start()


@dataclass
class _PendingFrame:
    frame: Frame
    next_reading: int = 0
    awaiting: dict[str, set[int]] = field(default_factory=dict)


class MqttSession:
    """Manage one replay run. Call methods from the GUI thread.

    The log callback may also be invoked by a Paho network thread. A frame
    must be polled with the same object until it completes or the session closes.
    """

    def __init__(self, log: Callable[[str], None]) -> None:
        self._log = log
        self._connections: dict[str, _ZoneConnection] = {}
        self._pending: _PendingFrame | None = None

    @property
    def is_ready(self) -> bool:
        return bool(self._connections) and all(
            connection.is_ready for connection in self._connections.values()
        )

    def connect(
        self, host: str, port: int, zones: Iterable[str], *, client_id_prefix: str = "",
    ) -> None:
        host = host.strip()
        if not host or not 1 <= port <= 65535:
            raise ValueError("请输入 Broker 地址和有效端口（1–65535）")
        if "://" in host or "/" in host or any(char.isspace() for char in host):
            raise ValueError("主机栏只填写 IP 地址或主机名，端口请单独填写")
        if ":" in host:
            try:
                IPv6Address(host)
            except ValueError as exc:
                raise ValueError("主机栏只填写 IP 地址或主机名，端口请单独填写") from exc
        try:
            host.encode("idna")
        except UnicodeError as exc:
            raise ValueError("Broker 主机名无效") from exc

        prefix = client_id_prefix.strip() or f"pub-{uuid4().hex[:12]}"

        zone_ids = tuple(dict.fromkeys(zones))
        if not zone_ids:
            raise ValueError("请至少选择一个有数据的区域")
        zone_configs = get_zones_map()
        for zone_id in zone_ids:
            if zone_id not in zone_configs:
                raise ValueError(f"未知区域：{zone_id}")
            if "\x00" in prefix or len(f"{prefix}-{zone_id}".encode("utf-8")) > 65535:
                raise ValueError("客户端 ID 前缀无效")

        self.close()
        self._log(f"正在连接 Broker {host}:{port}（{', '.join(zone_ids)}），客户端 ID 前缀为 {prefix}")
        try:
            for zone_id in zone_ids:
                connection = _ZoneConnection(zone_configs[zone_id], f"{prefix}-{zone_id}", self._log)
                self._connections[zone_id] = connection
                connection.start(host, port)
        except (OSError, RuntimeError, ValueError):
            self.close()
            raise

    def publish_frame(self, frame: Frame) -> bool:
        """Return True after the broker acknowledges every reading in the frame."""
        pending = self._pending
        if pending is None:
            if not self.is_ready:
                return False
            pending = self._pending = _PendingFrame(frame)
        elif pending.frame is not frame:
            raise ValueError("上一帧尚未发送完成")

        for zone_id, connection in self._connections.items():
            awaiting = pending.awaiting.setdefault(zone_id, set())
            while True:
                try:
                    awaiting.discard(connection.acks.get_nowait())
                except Empty:
                    break

        if self.is_ready:
            for reading in frame.readings[pending.next_reading:]:
                connection = self._connections[reading.zone_id]
                payload = encode_sensor_payload(frame.timestamp, reading.value)
                info = connection.client.publish(
                    build_topic(reading.zone_id, reading.metric), payload, qos=1, retain=False
                )
                # Paho keeps QoS 1 messages even when a socket drops during publish.
                # Track their ACKs by ID because their initial result can be NO_CONN.
                if info.rc not in (mqtt.MQTT_ERR_SUCCESS, mqtt.MQTT_ERR_NO_CONN):
                    self._log(f"[{reading.zone_id}] 等待重发：{mqtt.error_string(info.rc)}")
                    return False
                pending.awaiting[reading.zone_id].add(info.mid)
                pending.next_reading += 1

        if pending.next_reading < len(frame.readings) or any(pending.awaiting.values()):
            return False

        self._pending = None
        self._log(f"已发送 {frame.timestamp}（{len(frame.readings)} 条，Broker 已确认）")
        return True

    def close(self) -> None:
        self._pending = None
        connections = self._connections
        self._connections = {}
        offline = [(connection, connection.begin_close()) for connection in connections.values()]
        deadline = monotonic() + 1.5

        for connection, info in offline:
            acknowledged = False
            if info is not None and info.rc == mqtt.MQTT_ERR_SUCCESS:
                try:
                    remaining = deadline - monotonic()
                    if remaining > 0:
                        info.wait_for_publish(timeout=remaining)
                    acknowledged = info.is_published()
                except RuntimeError:
                    pass

            if acknowledged:
                self._log(f"[{connection.zone_id}] 已发送离线状态，Broker 已确认")
            elif info is not None:
                self._log(f"[{connection.zone_id}] 离线状态未确认，已切换到 MQTT 遗嘱")
            connection.stop(use_will=info is not None and not acknowledged)
