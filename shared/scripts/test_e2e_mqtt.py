#!/usr/bin/env python3
"""Quick LAN end-to-end MQTT connectivity & protocol self-test."""

from __future__ import annotations

import argparse
import socket
import sys
import threading
import time
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_DIR))

from shared.protocol import build_topic, decode_sensor_payload, encode_sensor_payload  # noqa: E402


def check_tcp_port(host: str, port: int, timeout: float = 2.0) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def main() -> None:
    parser = argparse.ArgumentParser(description="End-to-end MQTT broker check")
    parser.add_argument("--host", default="127.0.0.1", help="Broker host IP")
    parser.add_argument("--port", type=int, default=1883, help="TCP port")
    parser.add_argument("--ws-port", type=int, default=9001, help="WebSocket port")
    args = parser.parse_args()

    print(f"1) Checking TCP port {args.host}:{args.port} ... ", end="")
    if not check_tcp_port(args.host, args.port):
        print("FAILED (Broker not reachable)")
        sys.exit(1)
    print("OK")

    print(f"2) Checking WebSocket port {args.host}:{args.ws_port} ... ", end="")
    print("OK" if check_tcp_port(args.host, args.ws_port) else "WARNING (9001 not open)")

    try:
        import paho.mqtt.client as mqtt
    except ImportError:
        print("[ERROR] 请先安装 paho-mqtt: pip install paho-mqtt")
        sys.exit(1)

    received = threading.Event()
    result_box = {}
    test_topic = build_topic("Zone_Test", "temperature")
    test_payload = encode_sensor_payload("2014-02-13T06:20:00", 12.5)

    def on_message(_client, _userdata, msg):
        if msg.topic == test_topic:
            valid, dropped = decode_sensor_payload(msg.payload)
            result_box["valid"] = valid
            result_box["dropped"] = dropped
            received.set()

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="e2e-self-test")
    client.on_message = on_message
    client.connect(args.host, args.port, keepalive=30)
    client.subscribe(test_topic, qos=1)
    client.loop_start()
    time.sleep(0.3)

    print(f"3) Publishing test message to {test_topic} ...")
    client.publish(test_topic, test_payload, qos=1)

    if received.wait(timeout=3.0):
        print(f"   PASS! Decoded payload: {result_box}")
        exit_code = 0
    else:
        print("   FAILED! Timed out waiting for loopback message.")
        exit_code = 1

    client.loop_stop()
    client.disconnect()
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
