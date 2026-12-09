"""Session recorder and telemetry-derived lap analysis for F1 2014.

Only fields emitted by the conservative F1 2014 decoder are used. The module
keeps raw telemetry samples locally and derives lap delta/braking zones without
inventing tyre, fuel or weather values.
"""
from __future__ import annotations

import bisect
import csv
import sqlite3
import threading
import time
import uuid
from pathlib import Path
from typing import Any

from engineer.driving_analysis import DrivingAnalysis


class TelemetrySessionEngine:
    def __init__(self, database_path):
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self.session_id = uuid.uuid4().hex
        self.started_at = time.time()
        self._lock = threading.RLock()
        self._db = sqlite3.connect(str(self.database_path), timeout=10, check_same_thread=False)
        self._db.execute("PRAGMA journal_mode=WAL")
        self._db.execute("PRAGMA synchronous=NORMAL")
        self._create_schema()
        self._current_lap = None
        self._current_samples = []
        self._current_lap_started_at = None
        self._completed_laps = []
        self._best_lap = None
        self._previous_lap = None
        self._best_reference = {"rows": [], "distances": []}
        self._latest = None
        self._closed = False
        self._db.execute(
            "INSERT INTO sessions(session_id, started_at, status) VALUES (?, ?, ?)",
            (self.session_id, self.started_at, "ACTIVE"),
        )
        self._db.commit()

    def _create_schema(self):
        self._db.executescript("""
            CREATE TABLE IF NOT EXISTS sessions (
                session_id TEXT PRIMARY KEY, started_at REAL NOT NULL,
                ended_at REAL, status TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS laps (
                session_id TEXT NOT NULL, lap_no INTEGER NOT NULL,
                lap_time_s REAL, completed_at REAL NOT NULL,
                is_best INTEGER NOT NULL DEFAULT 0, sample_count INTEGER NOT NULL,
                PRIMARY KEY(session_id, lap_no)
            );
            CREATE TABLE IF NOT EXISTS telemetry_samples (
                session_id TEXT NOT NULL, lap_no INTEGER NOT NULL,
                sample_index INTEGER NOT NULL, received_at REAL NOT NULL,
                lap_distance_m REAL NOT NULL, elapsed_s REAL, speed_kmh REAL,
                throttle REAL, brake REAL, steering REAL, gear INTEGER, rpm REAL,
                world_x REAL, world_z REAL,
                PRIMARY KEY(session_id, lap_no, sample_index)
            );
            CREATE INDEX IF NOT EXISTS idx_samples_lap_distance
            ON telemetry_samples(session_id, lap_no, lap_distance_m);
        """)
        self._db.commit()

    @staticmethod
    def _sample(decoded: dict[str, Any], received_at: float, fallback_elapsed: float):
        position = decoded.get("world_position") or (None, None, None)
        elapsed = decoded.get("current_lap_time_s")
        if elapsed is None:
            elapsed = fallback_elapsed
        return {
            "received_at": float(received_at),
            "lap_distance_m": max(0.0, float(decoded.get("lap_distance_m") or 0.0)),
            "elapsed_s": max(0.0, float(elapsed)),
            "speed_kmh": float(decoded.get("speed_kmh") or 0.0),
            "throttle": float(decoded.get("throttle") or 0.0),
            "brake": float(decoded.get("brake") or 0.0),
            "steering": float(decoded.get("steering") or 0.0),
            "gear": int(decoded.get("gear") or 0),
            "rpm": float(decoded.get("rpm") or 0.0),
            "world_x": float(position[0]) if len(position) > 0 and position[0] is not None else None,
            "world_z": float(position[2]) if len(position) > 2 and position[2] is not None else None,
        }

    def add_packet(self, decoded: dict[str, Any], received_at: float | None = None):
        """Accept one validated decoder result. Called once for each UDP packet."""
        if not decoded or self._closed:
            return None
        now = float(received_at if received_at is not None else time.time())
        lap = int(decoded.get("current_lap") or 0)
        with self._lock:
            if self._closed:
                return None
            if self._current_lap is None:
                self._current_lap = lap
                self._current_lap_started_at = now
            elif lap != self._current_lap:
                self._complete_current_lap(decoded.get("last_lap_time_s"), now)
                self._current_lap = lap
                self._current_samples = []
                self._current_lap_started_at = now
            fallback_elapsed = max(0.0, now - (self._current_lap_started_at or now))
            sample = self._sample(decoded, now, fallback_elapsed)
            self._current_samples.append(sample)
            if len(self._current_samples) > 20000:
                self._current_samples = self._current_samples[-20000:]
            self._latest = dict(decoded)
            return self._snapshot_locked()

    def _complete_current_lap(self, lap_time_s, completed_at):
        samples = self._current_samples
        if not samples:
            return
        try:
            lap_time = float(lap_time_s) if lap_time_s is not None else None
        except (TypeError, ValueError):
            lap_time = None
        if lap_time is None or lap_time <= 0 or lap_time > 1000:
            return
        summary = {
            "lap_no": int(self._current_lap), "lap_time_s": lap_time,
            "completed_at": float(completed_at), "sample_count": len(samples),
        }
        previous_best = self._best_lap["lap_time_s"] if self._best_lap else None
        is_best = previous_best is None or lap_time < previous_best
        self._db.execute(
            "INSERT OR REPLACE INTO laps(session_id, lap_no, lap_time_s, completed_at, is_best, sample_count) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (self.session_id, summary["lap_no"], lap_time, completed_at, int(is_best), len(samples)),
        )
        self._db.execute(
            "DELETE FROM telemetry_samples WHERE session_id=? AND lap_no=?",
            (self.session_id, summary["lap_no"]),
        )
        self._db.executemany(
            """INSERT INTO telemetry_samples(
                session_id, lap_no, sample_index, received_at, lap_distance_m, elapsed_s,
                speed_kmh, throttle, brake, steering, gear, rpm, world_x, world_z
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            [
                (
                    self.session_id, summary["lap_no"], index, row["received_at"],
                    row["lap_distance_m"], row["elapsed_s"], row["speed_kmh"],
                    row["throttle"], row["brake"], row["steering"], row["gear"],
                    row["rpm"], row["world_x"], row["world_z"],
                )
                for index, row in enumerate(samples)
            ],
        )
        self._db.commit()
        self._previous_lap = summary
        self._completed_laps.append(summary)
        if is_best:
            self._best_lap = dict(summary)
            self._best_samples = [dict(row) for row in samples]
            self._best_reference = DrivingAnalysis.prepare_reference(self._best_samples)
        if len(self._completed_laps) > 200:
            self._completed_laps = self._completed_laps[-200:]

    @staticmethod
    def _interpolate_elapsed(samples, distance):
        if not samples:
            return None
        ordered = sorted(samples, key=lambda row: row["lap_distance_m"])
        distances = [row["lap_distance_m"] for row in ordered]
        idx = bisect.bisect_left(distances, float(distance))
        if idx <= 0:
            return ordered[0]["elapsed_s"]
        if idx >= len(ordered):
            return ordered[-1]["elapsed_s"]
        left, right = ordered[idx - 1], ordered[idx]
        span = right["lap_distance_m"] - left["lap_distance_m"]
        if span <= 0:
            return right["elapsed_s"]
        ratio = (float(distance) - left["lap_distance_m"]) / span
        return left["elapsed_s"] + ratio * (right["elapsed_s"] - left["elapsed_s"])

    def _snapshot_locked(self):
        latest = dict(self._latest or {})
        delta = None
        best_lap = dict(self._best_lap) if self._best_lap else None
        if best_lap and self._current_samples:
            current = self._current_samples[-1]
            reference_elapsed = self._interpolate_elapsed(
                getattr(self, "_best_samples", []), current["lap_distance_m"]
            )
            if reference_elapsed is not None:
                delta = current["elapsed_s"] - reference_elapsed
        reference_comparison = None
        if self._current_samples and self._best_reference["rows"]:
            reference_comparison = DrivingAnalysis.compare_at_distance(
                self._current_samples[-1], self._best_reference
            )
        return {
            "session_id": self.session_id, "current_lap": self._current_lap,
            "current_lap_samples": len(self._current_samples),
            "completed_laps": len(self._completed_laps),
            "best_lap": best_lap,
            "previous_lap": dict(self._previous_lap) if self._previous_lap else None,
            "lap_delta_s": delta, "latest": latest,
            "reference_comparison": reference_comparison,
        }

    def snapshot(self):
        with self._lock:
            return self._snapshot_locked()

    @staticmethod
    def braking_zones(samples):
        """Infer input-based braking zones; these are not official corner labels."""
        if not samples:
            return []
        rows = sorted(samples, key=lambda row: row["lap_distance_m"])
        zones, active = [], None
        for row in rows:
            brake = float(row.get("brake") or 0.0)
            if active is None and brake >= 0.20:
                active = {
                    "start_m": row["lap_distance_m"], "end_m": row["lap_distance_m"],
                    "peak_brake": brake, "entry_speed_kmh": row["speed_kmh"],
                    "min_speed_kmh": row["speed_kmh"], "throttle_pickup_m": None,
                    "exit_speed_kmh": row["speed_kmh"],
                }
            elif active is not None:
                active["end_m"] = row["lap_distance_m"]
                active["peak_brake"] = max(active["peak_brake"], brake)
                active["min_speed_kmh"] = min(active["min_speed_kmh"], row["speed_kmh"])
                active["exit_speed_kmh"] = row["speed_kmh"]
                if active["throttle_pickup_m"] is None and brake <= 0.10 and row["throttle"] >= 0.20:
                    active["throttle_pickup_m"] = row["lap_distance_m"]
                if brake < 0.05:
                    zones.append(active)
                    active = None
        if active is not None:
            zones.append(active)
        return [zone for zone in zones if zone["end_m"] - zone["start_m"] >= 2.0]

    @classmethod
    def compare_racing_line(cls, current_samples, reference_samples, max_points=300):
        """Compare world X/Z positions at matching lap-distance values, not timestamps."""
        reference = [row for row in reference_samples
                     if row.get("world_x") is not None and row.get("world_z") is not None]
        current = [row for row in current_samples
                   if row.get("world_x") is not None and row.get("world_z") is not None]
        if len(reference) < 2 or not current:
            return []
        reference = sorted(reference, key=lambda row: row["lap_distance_m"])
        current = sorted(current, key=lambda row: row["lap_distance_m"])
        distances = [row["lap_distance_m"] for row in reference]
        stride = max(1, len(current) // max(1, int(max_points)))
        result = []
        for row in current[::stride]:
            idx = bisect.bisect_left(distances, row["lap_distance_m"])
            if idx <= 0:
                left = right = reference[0]
            elif idx >= len(reference):
                left = right = reference[-1]
            else:
                left, right = reference[idx - 1], reference[idx]
            span = right["lap_distance_m"] - left["lap_distance_m"]
            ratio = 0.0 if span <= 0 else (row["lap_distance_m"] - left["lap_distance_m"]) / span
            ref_x = left["world_x"] + ratio * (right["world_x"] - left["world_x"])
            ref_z = left["world_z"] + ratio * (right["world_z"] - left["world_z"])
            dx, dz = row["world_x"] - ref_x, row["world_z"] - ref_z
            result.append({
                "lap_distance_m": row["lap_distance_m"], "current_x": row["world_x"],
                "current_z": row["world_z"], "reference_x": ref_x, "reference_z": ref_z,
                "offset_m": (dx * dx + dz * dz) ** 0.5,
            })
        return result

    def report(self):
        with self._lock:
            laps = [dict(row) for row in self._completed_laps]
            best = dict(self._best_lap) if self._best_lap else None
            previous = dict(self._previous_lap) if self._previous_lap else None
            best_samples = [dict(row) for row in getattr(self, "_best_samples", [])]
            current_samples = [dict(row) for row in self._current_samples]
            current = self._snapshot_locked()
        driving_analysis = DrivingAnalysis.analyze(current_samples, best_samples, current_snapshot=current)
        return {
            "session_id": self.session_id, "completed_laps": laps,
            "best_lap": best, "previous_lap": previous,
            "braking_zones": self.braking_zones(best_samples),
            "racing_line_comparison": self.compare_racing_line(current_samples, best_samples),
            "best_racing_line": [
                {"lap_distance_m": row["lap_distance_m"], "x": row["world_x"], "z": row["world_z"]}
                for row in best_samples if row.get("world_x") is not None and row.get("world_z") is not None
            ],
            "current_racing_line": [
                {"lap_distance_m": row["lap_distance_m"], "x": row["world_x"], "z": row["world_z"]}
                for row in current_samples if row.get("world_x") is not None and row.get("world_z") is not None
            ],
            "current": current,
            "driving_analysis": driving_analysis,
            "limitations": [
                "Braking zones are inferred from brake input and are not official track-corner labels.",
                "Racing-line comparison requires valid world-position samples from both laps.",
                "Tyre wear, fuel quantity, weather and damage are not inferred from unverified fields.",
            ],
        }

    def export_csv(self, destination):
        destination = Path(destination)
        destination.parent.mkdir(parents=True, exist_ok=True)
        with self._lock:
            rows = [dict(row) for row in self._completed_laps]
        with destination.open("w", newline="", encoding="utf-8-sig") as stream:
            writer = csv.DictWriter(stream, fieldnames=("lap_no", "lap_time_s", "completed_at", "sample_count"))
            writer.writeheader()
            writer.writerows(rows)
        return destination

    def close(self):
        with self._lock:
            if self._closed:
                return
            self._closed = True
            try:
                self._db.execute(
                    "UPDATE sessions SET ended_at=?, status=? WHERE session_id=?",
                    (time.time(), "CLOSED", self.session_id),
                )
                self._db.commit()
            finally:
                self._db.close()
