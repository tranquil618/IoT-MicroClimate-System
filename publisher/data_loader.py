"""NDJSON dataset loader for the Publisher module (Module B).

Already handles the real dataset quirks:
- 116-line NDJSON (one JSON object per day)
- Unsorted timestamp keys within each line
- String numeric values & empty-string dirty values
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple


@dataclass
class LoadedSeries:
    metric: str
    records: List[Tuple[str, Optional[float]]]  # sorted by ISO-8601 timestamp
    total_raw: int
    valid_count: int
    empty_count: int

    @property
    def time_range(self) -> Tuple[str, str]:
        if not self.records:
            return ("", "")
        return (self.records[0][0], self.records[-1][0])


def load_metric_file(file_path: Path, keep_empty: bool = False) -> LoadedSeries:
    """Load one NDJSON metric file (temperature.txt / humidity.txt / pressure.txt)."""
    metric = file_path.stem.lower()
    merged: Dict[str, Optional[float]] = {}
    total_raw = 0
    empty_count = 0

    with file_path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            obj = json.loads(line)
            for ts, raw_val in obj.items():
                total_raw += 1
                if raw_val is None or str(raw_val).strip() == "":
                    empty_count += 1
                    if keep_empty:
                        merged[str(ts)] = None
                    continue
                try:
                    merged[str(ts)] = float(raw_val)
                except (ValueError, TypeError):
                    empty_count += 1
                    if keep_empty:
                        merged[str(ts)] = None

    sorted_records = sorted(merged.items(), key=lambda x: x[0])
    valid_count = sum(1 for _, v in sorted_records if v is not None)
    return LoadedSeries(
        metric=metric,
        records=sorted_records,
        total_raw=total_raw,
        valid_count=valid_count,
        empty_count=empty_count,
    )


def load_zone_folder(zone_dir: Path, keep_empty: bool = False) -> Dict[str, LoadedSeries]:
    """Load temperature.txt, humidity.txt, pressure.txt from a folder."""
    result: Dict[str, LoadedSeries] = {}
    for metric in ("temperature", "humidity", "pressure"):
        fpath = zone_dir / f"{metric}.txt"
        if fpath.exists():
            result[metric] = load_metric_file(fpath, keep_empty=keep_empty)
    return result
