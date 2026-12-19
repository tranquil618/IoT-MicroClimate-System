"""Read course NDJSON samples and group selected readings by sensor timestamp."""

from __future__ import annotations

import json
import math
from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Union

from shared.protocol import VALID_METRICS, get_zones_map
from shared.scripts.prepare_zones_data import generate_offset_file

Value = Union[str, int, float]
Values = dict[str, Value]
Series = dict[tuple[str, str], Values]


@dataclass(frozen=True)
class Reading:
    zone_id: str
    metric: str
    value: Value


@dataclass(frozen=True)
class Frame:
    timestamp: str
    readings: tuple[Reading, ...]


@dataclass
class Dataset:
    series: Series
    from_raw: bool = False

    @property
    def total_records(self) -> int:
        return sum(len(records) for records in self.series.values())

    @property
    def empty_records(self) -> int:
        return sum(value == "" for records in self.series.values() for value in records.values())

    def source_counts(self) -> tuple[int, int]:
        """Count imported readings before synthesizing the two offset stations."""
        if not self.from_raw:
            return self.total_records, self.empty_records
        original = [samples for (zone, _), samples in self.series.items() if zone == "Zone_A"]
        return (
            sum(len(samples) for samples in original),
            sum(value == "" for samples in original for value in samples.values()),
        )

    def frames(self, zones: Iterable[str], metrics: Iterable[str]) -> list[Frame]:
        selected_zones = set(zones)
        selected_metrics = set(metrics)
        readings: dict[str, list[Reading]] = defaultdict(list)
        for (zone_id, metric), records in self.series.items():
            if zone_id in selected_zones and metric in selected_metrics:
                for timestamp, value in records.items():
                    readings[timestamp].append(Reading(zone_id, metric, value))
        return [Frame(timestamp, tuple(readings[timestamp])) for timestamp in sorted(readings)]


def _unique_object(pairs: list[tuple[str, Value]]) -> Values:
    values: Values = {}
    for timestamp, value in pairs:
        if timestamp in values:
            raise ValueError(f"重复时间戳 {timestamp!r}")
        values[timestamp] = value
    return values


def _number(value: Value) -> float | None:
    try:
        return float(value)
    except ValueError:
        # Preserve invalid strings for the Processor's cleaning counter.
        return None


def _sensor_value(timestamp: str, value: object) -> Value:
    try:
        if "T" not in timestamp:
            raise ValueError
        datetime.fromisoformat(timestamp)
    except ValueError as exc:
        raise ValueError(f"无效的 ISO-8601 采样时间 {timestamp!r}") from exc

    if value is None or (isinstance(value, str) and not value.strip()):
        return ""
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        raise ValueError(f"{timestamp} 的值必须是数字、字符串或空值")
    if isinstance(value, str):
        # JSON escapes can decode to lone surrogates that MQTT cannot encode.
        try:
            value.encode("utf-8")
        except UnicodeEncodeError as exc:
            raise ValueError(f"{timestamp} 的值包含无效的 Unicode 字符") from exc
    try:
        number = _number(value)
    except OverflowError:
        number = math.inf
    if number is not None and not math.isfinite(number):
        raise ValueError(f"{timestamp} 的值超出有限数值范围 {value!r}")
    return value


def _read_metric_file(path: Path) -> Values:
    records: Values = {}
    try:
        with path.open(encoding="utf-8-sig") as source:
            for line_number, line in enumerate(source, start=1):
                if not line.strip():
                    continue
                try:
                    row = json.loads(line, object_pairs_hook=_unique_object)
                    if not isinstance(row, dict):
                        raise ValueError("每行必须是由采样时间及其数值组成的 JSON 对象")
                    for timestamp, value in row.items():
                        if timestamp in records:
                            raise ValueError(f"重复时间戳 {timestamp!r}")
                        records[timestamp] = _sensor_value(timestamp, value)
                except ValueError as exc:
                    raise ValueError(f"{path} 第 {line_number} 行：{exc}") from exc
    except UnicodeError as exc:
        raise ValueError(f"{path} 必须使用 UTF-8 编码") from exc
    if not records:
        raise ValueError(f"{path} 没有采样记录")
    return records


def _metric_files(folder: Path) -> list[Path]:
    return [
        file for file in sorted(folder.iterdir())
        if file.is_file() and file.suffix.lower() == ".txt" and file.stem.lower() in VALID_METRICS
    ]


def _input_files(paths: list[Path]) -> list[Path]:
    if len(paths) != 1 or not paths[0].is_dir():
        return paths

    folder = paths[0]
    files = _metric_files(folder)
    if folder.name.lower().startswith("zone_"):
        return files

    subfolders = [
        child for child in sorted(folder.iterdir())
        if child.is_dir() and child.name.lower().startswith("zone_")
    ]
    return files + [file for subfolder in subfolders for file in _metric_files(subfolder)]


def _expand_raw(raw: dict[str, Values], zones: dict) -> Series:
    series: Series = {("Zone_A", metric): values for metric, values in raw.items()}
    simulated = [(index, zone_id, config) for index, (zone_id, config) in enumerate(zones.items())
                 if zone_id != "Zone_A"]
    if not simulated:
        return series

    with TemporaryDirectory(prefix="iot-publisher-") as work_dir:
        source = Path(work_dir) / "source.txt"
        destination = Path(work_dir) / "offset.txt"
        for metric, values in raw.items():
            dirty = {timestamp: value for timestamp, value in values.items() if _number(value) is None}
            # The shared generator skips empty strings before drawing its next noise value.
            prepared = {timestamp: "" if timestamp in dirty else value for timestamp, value in values.items()}
            source.write_text(json.dumps(prepared), encoding="utf-8")
            for index, zone_id, config in simulated:
                offsets = config["offsets"]
                generate_offset_file(
                    source,
                    destination,
                    metric=metric,
                    offset=float(offsets.get(metric, 0.0)),
                    noise_scale=float(offsets.get("noise_scale", 0.0)),
                    seed=20261211 + index * 100 + VALID_METRICS.index(metric),
                )
                generated = _read_metric_file(destination)
                generated.update(dirty)
                series[zone_id, metric] = generated
    return series


def load_dataset(path: Path | Sequence[Path]) -> Dataset:
    """Import raw sensor files or one or more pre-partitioned zones."""
    paths = [path] if isinstance(path, Path) else list(path)
    files = _input_files(paths)
    if not files:
        raise ValueError("请选择包含 temperature.txt、humidity.txt 或 pressure.txt 的文件或文件夹")

    zones = get_zones_map()
    zone_names = {zone_id.lower(): zone_id for zone_id in zones}
    sources: dict[tuple[str | None, str], Path] = {}
    for file in files:
        metric = file.stem.lower()
        if not file.is_file():
            raise ValueError(f"采样文件不存在或不是文件：{file}")
        if file.suffix.lower() != ".txt" or metric not in VALID_METRICS:
            raise ValueError(f"{file}：指标文件应命名为 temperature.txt、humidity.txt 或 pressure.txt")
        parent = file.parent.name.lower()
        zone_id = zone_names.get(parent)
        if zone_id is None and parent.startswith("zone_"):
            raise ValueError(f"{file.parent}：未知区域，请使用 {', '.join(zones)}")
        key = zone_id, metric
        if key in sources:
            raise ValueError(f"同一站点和指标只能导入一个文件：{sources[key]} 和 {file}")
        sources[key] = file

    raw_metrics = {metric: file for (zone_id, metric), file in sources.items() if zone_id is None}
    if raw_metrics and len(raw_metrics) != len(sources):
        raise ValueError("原始数据文件和分区数据文件需要分别导入")

    if raw_metrics:
        series = _expand_raw({metric: _read_metric_file(file) for metric, file in raw_metrics.items()}, zones)
    else:
        series = {
            (zone_id, metric): _read_metric_file(file)
            for (zone_id, metric), file in sources.items()
            if zone_id is not None
        }

    ordered = {
        (zone_id, metric): dict(sorted(series[zone_id, metric].items()))
        for zone_id in zones
        for metric in VALID_METRICS
        if (zone_id, metric) in series
    }
    return Dataset(ordered, from_raw=bool(raw_metrics))
