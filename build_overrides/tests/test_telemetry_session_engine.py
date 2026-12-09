import tempfile
import unittest
from pathlib import Path

from telemetry.session_engine import TelemetrySessionEngine


def packet(lap, distance, elapsed, speed=100, throttle=0, brake=0, x=None, z=None, last=None):
    return {
        "current_lap": lap,
        "lap_distance_m": distance,
        "current_lap_time_s": elapsed,
        "last_lap_time_s": last,
        "speed_kmh": speed,
        "throttle": throttle,
        "brake": brake,
        "steering": 0.0,
        "gear": 4,
        "rpm": 9000,
        "world_position": (x, 0, z),
    }


class TelemetrySessionEngineTests(unittest.TestCase):
    def test_completed_lap_becomes_reference_and_delta_uses_distance(self):
        with tempfile.TemporaryDirectory() as folder:
            engine = TelemetrySessionEngine(Path(folder) / "sessions.db")
            engine.add_packet(packet(1, 0, 0, x=0, z=0), 100)
            engine.add_packet(packet(1, 50, 30, x=50, z=0), 130)
            engine.add_packet(packet(1, 100, 60, x=100, z=0), 160)
            engine.add_packet(packet(2, 0, 0, last=60, x=0, z=0), 161)
            self.assertEqual(engine.snapshot()["best_lap"]["lap_time_s"], 60)
            engine.add_packet(packet(2, 50, 31, x=50, z=0), 192)
            snapshot = engine.snapshot()
            self.assertAlmostEqual(snapshot["lap_delta_s"], 1.0, places=2)
            self.assertIsNotNone(snapshot["reference_comparison"])
            report = engine.report()
            self.assertTrue(report["driving_analysis"]["available"])
            self.assertGreaterEqual(report["driving_analysis"]["points_compared"], 2)
            engine.close()

    def test_braking_zones_are_inferred_from_brake_input(self):
        samples = [
            {"lap_distance_m": 0, "brake": 0, "speed_kmh": 200, "throttle": 0.8},
            {"lap_distance_m": 10, "brake": 0.3, "speed_kmh": 180, "throttle": 0.0},
            {"lap_distance_m": 20, "brake": 0.9, "speed_kmh": 120, "throttle": 0.0},
            {"lap_distance_m": 30, "brake": 0.0, "speed_kmh": 90, "throttle": 0.3},
            {"lap_distance_m": 40, "brake": 0.0, "speed_kmh": 110, "throttle": 0.8},
        ]
        zones = TelemetrySessionEngine.braking_zones(samples)
        self.assertEqual(len(zones), 1)
        self.assertAlmostEqual(zones[0]["peak_brake"], 0.9)
        self.assertEqual(zones[0]["throttle_pickup_m"], 30)

    def test_racing_line_comparison_aligns_by_lap_distance(self):
        reference = [
            {"lap_distance_m": 0, "world_x": 0, "world_z": 0},
            {"lap_distance_m": 100, "world_x": 100, "world_z": 0},
        ]
        current = [{"lap_distance_m": 50, "world_x": 50, "world_z": 3}]
        rows = TelemetrySessionEngine.compare_racing_line(current, reference)
        self.assertEqual(len(rows), 1)
        self.assertAlmostEqual(rows[0]["offset_m"], 3.0)

    def test_database_handle_is_closed(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "telemetry.db"
            engine = TelemetrySessionEngine(path)
            engine.add_packet(packet(1, 0, 0, x=0, z=0), 10)
            engine.close()
            path.rename(Path(folder) / "telemetry.closed.db")


if __name__ == "__main__":
    unittest.main()
