"""SQLite persistence layer for the Processor module (Module C).

Strictly matches the schema defined in docs/interface_spec.md Section 5.
"""

from __future__ import annotations

import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

DEFAULT_DB_PATH = Path(__file__).resolve().parent / "data" / "microclimate.db"


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


class MicroclimateDB:
    def __init__(self, db_path: Path = DEFAULT_DB_PATH) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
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
                """
            )

    def upsert_reading(self, zone_id: str, metric_type: str, timestamp: str, value: float) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO sensor_readings (zone_id, metric_type, timestamp, value, received_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (zone_id, metric_type, timestamp, value, utc_now_iso()),
            )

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
            return [{"timestamp": r["timestamp"], "value": r["value"]} for r in rows]

    def get_stats(self) -> Dict[str, int]:
        with self._lock, self._connect() as conn:
            total_readings = conn.execute("SELECT COUNT(*) FROM sensor_readings").fetchone()[0]
            total_alerts = conn.execute("SELECT COUNT(*) FROM alert_logs").fetchone()[0]
            return {"total_records": int(total_readings), "alert_count": int(total_alerts)}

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
