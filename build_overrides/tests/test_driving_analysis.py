import unittest

from engineer.driving_analysis import DrivingAnalysis


def sample(distance, elapsed, speed=100, throttle=0.6, brake=0.0,
           steering=0.1, x=None, z=None):
    return {
        "lap_distance_m": distance, "elapsed_s": elapsed, "speed_kmh": speed,
        "throttle": throttle, "brake": brake, "steering": steering,
        "world_x": x, "world_z": z,
    }


class DrivingAnalysisTests(unittest.TestCase):
    def test_compare_uses_lap_distance_interpolation(self):
        reference = [
            sample(0, 0, speed=100, throttle=0.5, x=0, z=0),
            sample(100, 10, speed=200, throttle=1.0, x=100, z=0),
        ]
        current = sample(50, 5.5, speed=140, throttle=0.7, x=50, z=3)
        prepared = DrivingAnalysis.prepare_reference(reference)
        result = DrivingAnalysis.compare_at_distance(current, prepared)
        self.assertAlmostEqual(result["reference_speed_kmh"], 150.0)
        self.assertAlmostEqual(result["speed_delta_kmh"], -10.0)
        self.assertAlmostEqual(result["reference_throttle"], 0.75)
        self.assertAlmostEqual(result["throttle_delta"], -0.05)
        self.assertAlmostEqual(result["position_offset_m"], 3.0)

    def test_compare_outside_reference_distance_returns_none(self):
        reference = [sample(10, 1), sample(20, 2)]
        prepared = DrivingAnalysis.prepare_reference(reference)
        self.assertIsNone(DrivingAnalysis.compare_at_distance(sample(5, 0), prepared))

    def test_analysis_reports_braking_point_difference(self):
        reference = [
            sample(0, 0, speed=200, throttle=0.9),
            sample(20, 2, speed=190, throttle=0.0, brake=0.3),
            sample(30, 3, speed=140, throttle=0.0, brake=0.9),
            sample(40, 4, speed=100, throttle=0.25, brake=0.0),
            sample(50, 5, speed=120, throttle=0.8),
        ]
        current = [
            sample(0, 0, speed=195, throttle=0.8),
            sample(35, 3.5, speed=160, throttle=0.0, brake=0.4),
            sample(45, 4.5, speed=105, throttle=0.0, brake=0.8),
            sample(55, 5.5, speed=115, throttle=0.2, brake=0.0),
            sample(65, 6.5, speed=130, throttle=0.75),
        ]
        report = DrivingAnalysis.analyze(current, reference)
        self.assertTrue(report["available"])
        self.assertGreaterEqual(len(report["braking_zone_comparison"]), 1)
        zone = report["braking_zone_comparison"][0]
        self.assertAlmostEqual(zone["brake_start_delta_m"], 15.0)
        self.assertTrue(any(item["kind"] == "braking" for item in report["recommendations"]))

    def test_no_reference_does_not_invent_recommendations(self):
        report = DrivingAnalysis.analyze([sample(0, 0), sample(10, 1)], [])
        self.assertFalse(report["available"])
        self.assertEqual(report["recommendations"], [])


if __name__ == "__main__":
    unittest.main()
