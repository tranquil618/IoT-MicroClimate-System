"""Shared MQTT protocol helpers and configuration loader.

Used by both `publisher/` and `processor/` so Topic formats, Payload encoding,
and dirty-value validation stay 100% consistent across modules.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

TOPIC_PREFIX = "microclimate"
VALID_METRICS = ("temperature", "humidity", "pressure")
RESERVED_SUFFIXES = ("meta", "alert")

SHARED_DIR = Path(__file__).resolve().parent
ZONES_CONFIG_PATH = SHARED_DIR / "zones.json"


def load_shared_config(path: Optional[Path] = None) -> Dict[str, Any]:
    """Load shared/zones.json configuration."""
    target = path or ZONES_CONFIG_PATH
    with target.open("r", encoding="utf-8") as f:
        return json.load(f)


def get_zones_map(path: Optional[Path] = None) -> Dict[str, Dict[str, Any]]:
    """Return zone metadata keyed by zone_id."""
    cfg = load_shared_config(path)
    return {z["zone_id"]: z for z in cfg.get("zones", [])}


def build_topic(zone_id: str, suffix: str) -> str:
    """Build standard topic: microclimate/{zone_id}/{suffix}."""
    return f"{TOPIC_PREFIX}/{zone_id}/{suffix}"


def parse_topic(topic: str) -> Optional[Tuple[str, str]]:
    """Parse topic into (zone_id, suffix). Returns None if non-matching."""
    parts = topic.strip("/").split("/")
    if len(parts) != 3 or parts[0] != TOPIC_PREFIX:
        return None
    return parts[1], parts[2]


def encode_sensor_payload(timestamp: str, value: Any) -> str:
    """Encode sensor reading matching course format: {"ISO8601": value}."""
    return json.dumps({timestamp: value}, ensure_ascii=False)


def decode_sensor_payload(raw_payload: bytes | str) -> Tuple[List[Tuple[str, float]], int]:
    """Decode sensor payload into list of (timestamp, float_value) and dropped count.

    Handles both numeric and string values, and counts empty/invalid values as dropped.
    """
    text = raw_payload.decode("utf-8", errors="replace") if isinstance(raw_payload, bytes) else raw_payload
    obj = json.loads(text)
    if not isinstance(obj, dict):
        return [], 1

    valid: List[Tuple[str, float]] = []
    dropped = 0
    for ts, raw_val in obj.items():
        if raw_val is None or (isinstance(raw_val, str) and raw_val.strip() == ""):
            dropped += 1
            continue
        try:
            # Validate timestamp format and numeric value
            datetime.fromisoformat(str(ts))
            num = float(raw_val)
            valid.append((str(ts), num))
        except (ValueError, TypeError):
            dropped += 1
    return valid, dropped


def build_meta_payload(zone_cfg: Dict[str, Any], status: str = "online") -> str:
    """Build standard meta/LWT payload for microclimate/{zone_id}/meta."""
    payload = {
        "zone_id": zone_cfg["zone_id"],
        "name": zone_cfg["name"],
        "area": zone_cfg.get("area", ""),
        "x": zone_cfg.get("x", 0),
        "y": zone_cfg.get("y", 0),
        "lat": zone_cfg.get("lat", 0.0),
        "lng": zone_cfg.get("lng", 0.0),
        "status": status,
        "timestamp": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
    }
    return json.dumps(payload, ensure_ascii=False)
