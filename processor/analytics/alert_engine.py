"""Threshold and composite meteorological alert engine (Module C).

Loads rules directly from shared/zones.json so thresholds stay aligned across modules.
"""

from __future__ import annotations

import operator
import sys
from pathlib import Path
from typing import Any, Dict, List

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from shared.protocol import load_shared_config  # noqa: E402

OPS = {
    "<=": operator.le,
    ">=": operator.ge,
    "<": operator.lt,
    ">": operator.gt,
}


class AlertEngine:
    def __init__(self) -> None:
        cfg = load_shared_config()
        self.rules = cfg.get("alert_rules", {})
        self.units = {k: v["unit"] for k, v in cfg.get("metrics", {}).items()}
        # Cache latest readings per (zone_id, timestamp) to evaluate composite rules
        self._recent_by_zone_ts: Dict[tuple[str, str], Dict[str, float]] = {}

    def evaluate(
        self, zone_id: str, metric: str, value: float, timestamp: str
    ) -> List[Dict[str, Any]]:
        triggered: List[Dict[str, Any]] = []
        unit = self.units.get(metric, "")

        for rule in self.rules.get("single", []):
            if rule["metric"] != metric:
                continue
            op_fn = OPS[rule["operator"]]
            threshold = float(rule["threshold"])
            if op_fn(value, threshold):
                triggered.append(
                    {
                        "zone_id": zone_id,
                        "metric_type": metric,
                        "value": value,
                        "threshold": threshold,
                        "level": rule["level"],
                        "rule_code": rule["rule_code"],
                        "message": f"{rule['title']}：{metric} = {value}{unit}（阈值 {rule['operator']} {threshold}{unit}）",
                        "timestamp": timestamp,
                    }
                )

        # Track same-timestamp readings for composite rules (e.g., low pressure + high humidity)
        bucket = self._recent_by_zone_ts.setdefault((zone_id, timestamp), {})
        bucket[metric] = value
        if len(self._recent_by_zone_ts) > 500:
            self._recent_by_zone_ts.clear()

        for crule in self.rules.get("composite", []):
            conds = crule["conditions"]
            if all(
                c["metric"] in bucket and OPS[c["operator"]](bucket[c["metric"]], float(c["threshold"]))
                for c in conds
            ):
                triggered.append(
                    {
                        "zone_id": zone_id,
                        "metric_type": "composite",
                        "value": bucket.get("pressure", value),
                        "threshold": float(conds[0]["threshold"]),
                        "level": crule["level"],
                        "rule_code": crule["rule_code"],
                        "message": f"{crule['title']}：气压 {bucket.get('pressure')} hPa 且湿度 {bucket.get('humidity')}%",
                        "timestamp": timestamp,
                    }
                )

        return triggered
