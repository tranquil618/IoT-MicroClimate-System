#!/usr/bin/env python3
"""Standalone CLI mock publisher for Processor & Subscriber parallel development.

Members C and D can run this script against a local Mosquitto broker to stream
real Zone_A/Zone_B/Zone_C sensor readings before Member B finishes the PyQt6 GUI.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Dict, List, Tuple

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_DIR))

from shared.protocol import (  # noqa: E402
    VALID_METRICS,
    build_meta_payload,
    build_topic,
    encode_sensor_payload,
    get_zones_map,
)

ZONES_DATA_DIR = ROOT_DIR / "shared" / "sample_data" / "zones"


def load_ndjson_sorted(path: Path, keep_empty: bool = False) -> List[Tuple[str, str]]:
    records: Dict[str, str] = {}
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            obj = json.loads(line)
            for ts, val in obj.items():
                if not keep_empty and (val is None or str(val).strip() == ""):
                    continue
                records[str(ts)] = "" if val is None else str(val)
    return sorted(records.items(), key=lambda x: x[0])


def main() -> None:
    parser = argparse.ArgumentParser(description="Mock MQTT publisher for parallel dev")
    parser.add_argument("--host", default="127.0.0.1", help="MQTT broker host")
    parser.add_argument("--port", type=int, default=1883, help="MQTT broker TCP port")
    parser.add_argument("--zones", nargs="+", default=["Zone_A", "Zone_B", "Zone_C"])
    parser.add_argument("--interval", type=float, default=0.5, help="Seconds between ticks")
    parser.add_argument("--limit", type=int, default=300, help="Max ticks to publish (0=all)")
    parser.add_argument("--include-dirty", action="store_true", help="Send empty string dirty records too")
    args = parser.parse_args()

    try:
        import paho.mqtt.client as mqtt
    except ImportError:
        print("[ERROR] 请先安装 paho-mqtt: pip install paho-mqtt")
        sys.exit(1)

    zones_map = get_zones_map()
    series: Dict[str, Dict[str, List[Tuple[str, str]]]] = {}
    for z in args.zones:
        if z not in zones_map:
            raise ValueError(f"Unknown zone_id: {z}. Available: {list(zones_map.keys())}")
        z_dir = ZONES_DATA_DIR / z
        if not z_dir.exists():
            raise FileNotFoundError(
                f"Zone dataset not found: {z_dir}. Run `python3 shared/scripts/prepare_zones_data.py` first."
            )
        series[z] = {
            m: load_ndjson_sorted(z_dir / f"{m}.txt", keep_empty=args.include_dirty)
            for m in VALID_METRICS
        }

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="mock-publisher-cli")
    # Set LWT for primary zone
    primary_zone = args.zones[0]
    client.will_set(
        build_topic(primary_zone, "meta"),
        build_meta_payload(zones_map[primary_zone], status="offline"),
        qos=1,
        retain=True,
    )
    client.connect(args.host, args.port, keepalive=60)
    client.loop_start()

    # Publish online meta (retained) for all selected zones
    for z in args.zones:
        client.publish(
            build_topic(z, "meta"),
            build_meta_payload(zones_map[z], status="online"),
            qos=1,
            retain=True,
        )
        print(f"[META] {z} online -> {build_topic(z, 'meta')}")

    max_len = min(len(series[z][m]) for z in args.zones for m in VALID_METRICS)
    total = min(max_len, args.limit) if args.limit > 0 else max_len
    print(f"[START] Streaming {total} ticks for {args.zones} every {args.interval}s ...")

    try:
        for i in range(total):
            for z in args.zones:
                for m in VALID_METRICS:
                    ts, val = series[z][m][i]
                    payload_val = float(val) if val.strip() != "" else ""
                    topic = build_topic(z, m)
                    payload = encode_sensor_payload(ts, payload_val)
                    client.publish(topic, payload, qos=1, retain=False)
            if (i + 1) % 10 == 0 or i == 0:
                sample_ts = series[args.zones[0]]["temperature"][i][0]
                print(f"[TICK {i + 1}/{total}] timestamp={sample_ts}")
            time.sleep(args.interval)
    except KeyboardInterrupt:
        print("\n[STOP] Interrupted by user.")
    finally:
        for z in args.zones:
            client.publish(
                build_topic(z, "meta"),
                build_meta_payload(zones_map[z], status="offline"),
                qos=1,
                retain=True,
            )
        time.sleep(0.2)
        client.loop_stop()
        client.disconnect()
        print("[DONE] Disconnected cleanly.")


if __name__ == "__main__":
    main()
