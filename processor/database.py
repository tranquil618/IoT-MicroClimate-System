"""SQLite persistence layer for the Processor module (Module C).

Strictly matches the schema defined in docs/interface_spec.md Section 5.
Uses SQLite WAL mode so concurrent MQTT writes and FastAPI reads never block.
"""

from __future__ import annotations

import json
import sqlite3
import sys
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from shared.protocol import VALID_METRICS, load_shared_config  # noqa: E402

DEFAULT_DB_PATH = Path(__file__).resolve().parent / "data" / "microclimate.db"


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


class MicroclimateDB:
    def __init__(self, db_path: Path = DEFAULT_DB_PATH) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, check_same_thread=False, timeout=15.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=NORMAL;")
        return conn

    def _init_schema(self) -> None:
        with self._lock, self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS sensor_readings (
                    id          INTEGER PRIMARY KEY AUTOINCREMENT,
                    zone_id     TEXT NOT NULL,
                    metric_type TEXT NOT NULL,
                    timestamp   TEXT NOT NULL,
                    value       REAL NOT NULL,
                    received_at TEXT NOT NULL
                );
                CREATE UNIQUE INDEX IF NOT EXISTS uq_readings_zone_metric_ts
                    ON sensor_readings(zone_id, metric_type, timestamp);

                CREATE TABLE IF NOT EXISTS sensor_zones (
                    zone_id    TEXT PRIMARY KEY,
                    name       TEXT NOT NULL,
                    area       TEXT DEFAULT '',
                    x          REAL DEFAULT 0,
                    y          REAL DEFAULT 0,
                    lat        REAL DEFAULT 0,
                    lng        REAL DEFAULT 0,
                    status     TEXT DEFAULT 'offline',
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS alert_logs (
                    id          INTEGER PRIMARY KEY AUTOINCREMENT,
                    zone_id     TEXT NOT NULL,
                    metric_type TEXT NOT NULL,
                    value       REAL NOT NULL,
                    threshold   REAL NOT NULL,
                    level       TEXT NOT NULL,
                    rule_code   TEXT NOT NULL,
                    message     TEXT NOT NULL,
                    timestamp   TEXT NOT NULL,
                    created_at  TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_alerts_created
                    ON alert_logs(created_at DESC);
                CREATE INDEX IF NOT EXISTS idx_alerts_zone_ts
                    ON alert_logs(zone_id, timestamp DESC);
                """
            )

    def upsert_reading(self, zone_id: str, metric_type: str, timestamp: str, value: float) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO sensor_readings (zone_id, metric_type, timestamp, value, received_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (zone_id, metric_type, timestamp, float(value), utc_now_iso()),
            )

    def bulk_upsert_readings(self, rows: List[Tuple[str, str, str, float]]) -> int:
        """Batch-insert (zone_id, metric_type, timestamp, value) rows efficiently."""
        if not rows:
            return 0
        now = utc_now_iso()
        payload = [(z, m, ts, float(v), now) for z, m, ts, v in rows]
        with self._lock, self._connect() as conn:
            conn.executemany(
                """
                INSERT OR REPLACE INTO sensor_readings (zone_id, metric_type, timestamp, value, received_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                payload,
            )
        return len(payload)

    def upsert_zone(self, meta: Dict[str, Any]) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO sensor_zones (zone_id, name, area, x, y, lat, lng, status, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(zone_id) DO UPDATE SET
                    name=excluded.name,
                    area=excluded.area,
                    x=excluded.x,
                    y=excluded.y,
                    lat=excluded.lat,
                    lng=excluded.lng,
                    status=excluded.status,
                    updated_at=excluded.updated_at
                """,
                (
                    meta["zone_id"],
                    meta.get("name", meta["zone_id"]),
                    meta.get("area", ""),
                    float(meta.get("x", 0)),
                    float(meta.get("y", 0)),
                    float(meta.get("lat", 0.0)),
                    float(meta.get("lng", 0.0)),
                    meta.get("status", "online"),
                    utc_now_iso(),
                ),
            )

    def insert_alert(self, alert: Dict[str, Any]) -> int:
        with self._lock, self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO alert_logs
                    (zone_id, metric_type, value, threshold, level, rule_code, message, timestamp, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    alert["zone_id"],
                    alert["metric_type"],
                    float(alert["value"]),
                    float(alert["threshold"]),
                    alert["level"],
                    alert["rule_code"],
                    alert["message"],
                    alert["timestamp"],
                    utc_now_iso(),
                ),
            )
            return int(cur.lastrowid)

    def get_history(
        self,
        zone_id: str,
        metric: str,
        limit: int = 200,
        start: Optional[str] = None,
        end: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        clauses = ["zone_id = ?", "metric_type = ?"]
        params: List[Any] = [zone_id, metric]
        if start:
            clauses.append("timestamp >= ?")
            params.append(start)
        if end:
            clauses.append("timestamp <= ?")
            params.append(end)
        where_sql = " AND ".join(clauses)
        query = f"""
            SELECT timestamp, value FROM (
                SELECT timestamp, value FROM sensor_readings
                WHERE {where_sql}
                ORDER BY timestamp DESC
                LIMIT ?
            ) ORDER BY timestamp ASC
        """
        params.append(limit)
        with self._lock, self._connect() as conn:
            rows = conn.execute(query, params).fetchall()
            return [{"timestamp": r["timestamp"], "value": float(r["value"])} for r in rows]

    def get_latest_by_zone(self, zone_id: str) -> Dict[str, Any]:
        """Return latest temperature/humidity/pressure values and latest timestamp for a zone."""
        latest: Dict[str, Any] = {}
        latest_ts: Optional[str] = None
        with self._lock, self._connect() as conn:
            for metric in VALID_METRICS:
                row = conn.execute(
                    """
                    SELECT timestamp, value FROM sensor_readings
                    WHERE zone_id = ? AND metric_type = ?
                    ORDER BY timestamp DESC LIMIT 1
                    """,
                    (zone_id, metric),
                ).fetchone()
                if row:
                    latest[metric] = round(float(row["value"]), 2)
                    if latest_ts is None or row["timestamp"] > latest_ts:
                        latest_ts = row["timestamp"]
        latest["timestamp"] = latest_ts
        return latest

    def get_aligned_series(self, zone_id: str, window: int = 300) -> List[Dict[str, Any]]:
        """Fetch latest `window` records where temperature, humidity, and pressure share exact timestamps."""
        query = """
            SELECT timestamp, temperature, humidity, pressure FROM (
                SELECT
                    timestamp,
                    MAX(CASE WHEN metric_type = 'temperature' THEN value END) AS temperature,
                    MAX(CASE WHEN metric_type = 'humidity'    THEN value END) AS humidity,
                    MAX(CASE WHEN metric_type = 'pressure'    THEN value END) AS pressure
                FROM sensor_readings
                WHERE zone_id = ?
                GROUP BY timestamp
                HAVING temperature IS NOT NULL AND humidity IS NOT NULL AND pressure IS NOT NULL
                ORDER BY timestamp DESC
                LIMIT ?
            ) ORDER BY timestamp ASC
        """
        with self._lock, self._connect() as conn:
            rows = conn.execute(query, (zone_id, window)).fetchall()
            return [
                {
                    "timestamp": r["timestamp"],
                    "temperature": float(r["temperature"]),
                    "humidity": float(r["humidity"]),
                    "pressure": float(r["pressure"]),
                }
                for r in rows
            ]

    def get_stats(self) -> Dict[str, int]:
        with self._lock, self._connect() as conn:
            total_readings = conn.execute("SELECT COUNT(*) FROM sensor_readings").fetchone()[0]
            total_alerts = conn.execute("SELECT COUNT(*) FROM alert_logs").fetchone()[0]
            return {"total_records": int(total_readings), "alert_count": int(total_alerts)}

    def get_zone_summary(self) -> List[Dict[str, Any]]:
        """Per-zone record counts and time range for the Processor monitor UI."""
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                """
                SELECT
                    zone_id,
                    COUNT(*) AS reading_count,
                    MIN(timestamp) AS first_ts,
                    MAX(timestamp) AS last_ts
                FROM sensor_readings
                GROUP BY zone_id
                ORDER BY zone_id ASC
                """
            ).fetchall()
            return [dict(r) for r in rows]

    def get_alerts(
        self, zone_id: Optional[str] = None, level: Optional[str] = None, limit: int = 50
    ) -> List[Dict[str, Any]]:
        clauses = []
        params: List[Any] = []
        if zone_id:
            clauses.append("zone_id = ?")
            params.append(zone_id)
        if level:
            clauses.append("level = ?")
            params.append(level)
        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        params.append(limit)
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                f"SELECT * FROM alert_logs {where_sql} ORDER BY id DESC LIMIT ?",
                params,
            ).fetchall()
            return [dict(r) for r in rows]

    def list_zones(self) -> List[Dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute("SELECT * FROM sensor_zones ORDER BY zone_id ASC").fetchall()
            return [dict(r) for r in rows]

    def clear_all(self) -> None:
        with self._lock, self._connect() as conn:
            conn.executescript(
                """
                DELETE FROM sensor_readings;
                DELETE FROM alert_logs;
                DELETE FROM sensor_zones;
                """
            )


def seed_demo_data(
    db: MicroclimateDB,
    alert_engine: Any,
    limit_per_metric: int = 240,
    zones_data_dir: Optional[Path] = None,
) -> Dict[str, int]:
    """Load real multi-zone sample data into SQLite for offline testing or demo fallback.

    Preserves dirty-value counting and runs the real alert engine so all charts,
    correlations, and alerts work out-of-the-box without requiring live MQTT input.
    """
    cfg = load_shared_config()
    data_root = zones_data_dir or (ROOT_DIR / "shared" / "sample_data" / "zones")
    inserted = 0
    dropped = 0
    alerts_created = 0

    for z_cfg in cfg.get("zones", []):
        zid = z_cfg["zone_id"]
        z_dir = data_root / zid
        if not z_dir.exists():
            continue
        meta = dict(z_cfg)
        meta["status"] = "online"
        db.upsert_zone(meta)

        metric_maps: Dict[str, List[Tuple[str, float]]] = {}
        for metric in VALID_METRICS:
            fpath = z_dir / f"{metric}.txt"
            if not fpath.exists():
                continue
            merged: Dict[str, float] = {}
            with fpath.open("r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    obj = json.loads(line)
                    for ts, raw_val in obj.items():
                        if raw_val is None or str(raw_val).strip() == "":
                            dropped += 1
                            continue
                        try:
                            merged[str(ts)] = float(raw_val)
                        except (ValueError, TypeError):
                            dropped += 1
            metric_maps[metric] = sorted(merged.items(), key=lambda x: x[0])[:limit_per_metric]

        # Interleave by timestamp so composite rules evaluate accurately
        all_ts = sorted({ts for pairs in metric_maps.values() for ts, _ in pairs})
        lookup = {m: dict(pairs) for m, pairs in metric_maps.items()}
        batch_rows: List[Tuple[str, str, str, float]] = []

        for ts in all_ts:
            for metric in VALID_METRICS:
                if ts not in lookup.get(metric, {}):
                    continue
                val = lookup[metric][ts]
                batch_rows.append((zid, metric, ts, val))
                triggered = alert_engine.evaluate(zid, metric, val, ts)
                for alert in triggered:
                    db.insert_alert(alert)
                    alerts_created += 1

        inserted += db.bulk_upsert_readings(batch_rows)

    return {
        "inserted_readings": inserted,
        "dropped_dirty": dropped,
        "alerts_created": alerts_created,
    }
