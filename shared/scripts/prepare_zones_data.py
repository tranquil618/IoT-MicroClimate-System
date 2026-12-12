#!/usr/bin/env python3
"""Prepare multi-zone datasets from the course raw NDJSON files.

- Zone_A: 100% untouched copy of raw files (temperature.txt / humidity.txt / pressure.txt)
- Zone_B / Zone_C: deterministic microclimate offset datasets preserving the exact
  116-line NDJSON format and empty-string dirty entries for realistic cleaning tests.
"""

from __future__ import annotations

import json
import random
import shutil
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_DIR))

from shared.protocol import VALID_METRICS, load_shared_config  # noqa: E402

RAW_DIR = ROOT_DIR / "shared" / "sample_data" / "raw"
ZONES_OUT_DIR = ROOT_DIR / "shared" / "sample_data" / "zones"


def clamp_metric(metric: str, val: float) -> float:
    if metric == "humidity":
        return max(5.0, min(100.0, val))
    if metric == "pressure":
        return max(950.0, min(1060.0, val))
    return val


def generate_offset_file(
    src_path: Path,
    dst_path: Path,
    metric: str,
    offset: float,
    noise_scale: float,
    seed: int,
) -> tuple[int, int]:
    rng = random.Random(seed)
    valid_count = 0
    empty_count = 0
    out_lines = []

    with src_path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            obj = json.loads(line)
            new_obj = {}
            for ts, raw_val in obj.items():
                if raw_val is None or str(raw_val).strip() == "":
                    new_obj[ts] = ""
                    empty_count += 1
                    continue
                base_val = float(raw_val)
                noise = rng.gauss(0.0, noise_scale) if noise_scale > 0 else 0.0
                val = round(clamp_metric(metric, base_val + offset + noise), 1)
                new_obj[ts] = str(val)
                valid_count += 1
            out_lines.append(json.dumps(new_obj, ensure_ascii=False))

    dst_path.parent.mkdir(parents=True, exist_ok=True)
    with dst_path.open("w", encoding="utf-8") as f:
        f.write("\n".join(out_lines) + "\n")
    return valid_count, empty_count


def main() -> None:
    cfg = load_shared_config()
    zones = cfg["zones"]

    for metric in VALID_METRICS:
        raw_file = RAW_DIR / f"{metric}.txt"
        if not raw_file.exists():
            raise FileNotFoundError(f"Missing raw file: {raw_file}")

    for idx, zone in enumerate(zones):
        zone_id = zone["zone_id"]
        offsets = zone.get("offsets", {})
        noise_scale = float(offsets.get("noise_scale", 0.0))
        zone_dir = ZONES_OUT_DIR / zone_id
        zone_dir.mkdir(parents=True, exist_ok=True)

        is_raw_copy = all(float(offsets.get(m, 0.0)) == 0.0 for m in VALID_METRICS) and noise_scale == 0.0
        print(f"[{zone_id}] {zone['name']} ({'RAW 100%' if is_raw_copy else 'SIMULATED OFFSET'})")

        for m_idx, metric in enumerate(VALID_METRICS):
            src = RAW_DIR / f"{metric}.txt"
            dst = zone_dir / f"{metric}.txt"
            if is_raw_copy:
                shutil.copy2(src, dst)
                print(f"  - {metric}.txt -> copied raw untouched")
            else:
                offset = float(offsets.get(metric, 0.0))
                valid_n, empty_n = generate_offset_file(
                    src,
                    dst,
                    metric=metric,
                    offset=offset,
                    noise_scale=noise_scale,
                    seed=20261211 + idx * 100 + m_idx,
                )
                print(
                    f"  - {metric}.txt -> offset={offset:+.1f}, noise={noise_scale}, "
                    f"valid={valid_n}, empty={empty_n}"
                )

    print(f"\nDone! Multi-zone datasets ready under: {ZONES_OUT_DIR}")


if __name__ == "__main__":
    main()
