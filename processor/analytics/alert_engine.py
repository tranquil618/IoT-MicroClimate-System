"""Threshold and composite meteorological alert engine (Module C).

Loads rules directly from shared/zones.json so thresholds stay aligned across modules.
Includes bounded LRU-like state cache and deduplication for composite rules.
"""

from __future__ import annotations

import operator
import sys
from collections import OrderedDict
from pathlib import Path
from typing import Any, Dict, List, Set, Tuple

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
    def __init__(self, max_cache_size: int = 600) -> None:
        cfg = load_shared_config()
        self.rules = cfg.get("alert_rules", {})
        self.units = {k: v["unit"] for k, v in cfg.get("metrics", {}).items()}
        self._max_cache_size = max_cache_size
        # OrderedDict keyed by (zone_id, timestamp) -> {metric: value}
        self._recent_by_zone_ts: OrderedDict[Tuple[str, str], Dict[str, float]] = OrderedDict()
        self._fired_composite: OrderedDict[Tuple[str, str, str], bool] = OrderedDict()

    def get_rules(self) -> Dict[str, Any]:
        return self.rules

    def evaluate(
        self, zone_id: str, metric: str, value: float, timestamp: str
    ) -> List[Dict[str, Any]]:
        triggered: List[Dict[str, Any]] = []
        unit = self.units.get(metric, "")

        # 1. Single-metric threshold rules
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
                        "message": (
                            f"{rule['title']}：{metric} = {value}{unit}"
                            f"（阈值 {rule['operator']} {threshold}{unit}）"
                        ),
                        "timestamp": timestamp,
                    }
                )

        # 2. Composite meteorological rules (same zone & timestamp)
        key = (zone_id, timestamp)
        if key in self._recent_by_zone_ts:
            self._recent_by_zone_ts.move_to_end(key)
            bucket = self._recent_by_zone_ts[key]
        else:
            bucket = {}
            self._recent_by_zone_ts[key] = bucket
            if len(self._recent_by_zone_ts) > self._max_cache_size:
                self._recent_by_zone_ts.popitem(last=False)
        bucket[metric] = value

        for crule in self.rules.get("composite", []):
            conds = crule["conditions"]
            comp_key = (zone_id, timestamp, crule["rule_code"])
            if comp_key in self._fired_composite:
                continue
            if all(
                c["metric"] in bucket
                and OPS[c["operator"]](bucket[c["metric"]], float(c["threshold"]))
                for c in conds
            ):
                self._fired_composite[comp_key] = True
                if len(self._fired_composite) > self._max_cache_size:
                    self._fired_composite.popitem(last=False)
                triggered.append(
                    {
                        "zone_id": zone_id,
                        "metric_type": "composite",
                        "value": bucket.get("pressure", value),
                        "threshold": float(conds[0]["threshold"]),
                        "level": crule["level"],
                        "rule_code": crule["rule_code"],
                        "message": (
                            f"{crule['title']}：气压 {bucket.get('pressure')} hPa"
                            f" 且湿度 {bucket.get('humidity')}%"
                        ),
                        "timestamp": timestamp,
                    }
                )

        return triggered
