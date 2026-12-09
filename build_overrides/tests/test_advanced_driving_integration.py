import unittest

from engineer.live_coach import LiveCoach
from engineer.local_command_handler import LocalCommandHandler


class AdvancedDrivingIntegrationTests(unittest.TestCase):
    def test_live_coach_uses_matched_distance_throttle_and_speed(self):
        messages = []
        coach = LiveCoach(messages.append, cooldown_seconds=5)
        message = coach.evaluate({
            "reference_comparison": {
                "throttle_delta": -0.30,
                "speed_delta_kmh": -7.0,
                "current_brake": 0.0,
            }
        })
        self.assertIsNotNone(message)
        self.assertIn("throttle is 30 percentage points lower", message)
        self.assertEqual(messages, [message])

    def test_live_coach_reports_brake_difference(self):
        coach = LiveCoach(lambda _message: None, cooldown_seconds=5)
        message = coach.evaluate({
            "reference_comparison": {
                "brake_delta": 0.35,
                "throttle_delta": 0.0,
                "speed_delta_kmh": 0.0,
            }
        })
        self.assertIn("Brake input is 35 percentage points higher", message)

    def test_live_coach_returns_indonesian_when_requested(self):
        coach = LiveCoach(lambda _message: None, cooldown_seconds=5)
        message = coach.evaluate(
            {"lap_delta_s": 0.8},
            language_mode="Indonesian",
        )
        self.assertIn("Kita tertinggal", message)

    def test_live_coach_ignores_unavailable_comparison(self):
        coach = LiveCoach(lambda _message: None, cooldown_seconds=5)
        self.assertIsNone(coach.evaluate({"reference_comparison": None, "lap_delta_s": None}))

    def test_driver_feedback_uses_selected_response_language(self):
        handler = LocalCommandHandler()
        context = {
            "driving_summary": {
                "English": "Throttle is lower than reference.",
                "Indonesian": "Throttle lebih rendah dari referensi.",
            },
            "telemetry_connected": True,
        }
        lang, answer = handler.respond("How am I driving?", context, "English")
        self.assertEqual(lang, "English")
        self.assertEqual(answer, "Throttle is lower than reference.")
        lang, answer = handler.respond("Bagaimana cara saya mengemudi?", context, "Indonesian")
        self.assertEqual(lang, "Indonesian")
        self.assertEqual(answer, "Throttle lebih rendah dari referensi.")

    def test_braking_analysis_intent_uses_analysis_observation(self):
        handler = LocalCommandHandler()
        context = {
            "driving_analysis": {
                "recommendations": [{
                    "kind": "braking",
                    "en": "Brake input began 20 m later than reference.",
                    "id": "Input rem dimulai 20 m lebih lambat dari referensi.",
                }]
            }
        }
        lang, answer = handler.respond("Tell me about my braking point.", context, "English")
        self.assertEqual(lang, "English")
        self.assertEqual(answer, "Brake input began 20 m later than reference.")


if __name__ == "__main__":
    unittest.main()
