import unittest
from engineer.live_coach import LiveCoach


class LiveCoachTests(unittest.TestCase):
    def test_delta_trigger_is_cooldown_limited(self):
        messages = []
        coach = LiveCoach(messages.append, cooldown_seconds=20, delta_threshold_s=0.5)
        first = coach.evaluate({"lap_delta_s": 0.7})
        second = coach.evaluate({"lap_delta_s": 0.9})
        self.assertIsNotNone(first)
        self.assertIsNone(second)
        self.assertEqual(len(messages), 1)
        self.assertIn("down on your best lap", messages[0])

    def test_small_or_missing_delta_does_not_coach(self):
        messages = []
        coach = LiveCoach(messages.append, cooldown_seconds=20, delta_threshold_s=0.5)
        self.assertIsNone(coach.evaluate({"lap_delta_s": 0.2}))
        self.assertIsNone(coach.evaluate({"lap_delta_s": None}))
        self.assertEqual(messages, [])

    def test_gaining_time_message_is_positive(self):
        messages = []
        coach = LiveCoach(messages.append)
        message = coach.evaluate({"lap_delta_s": -0.8})
        self.assertIn("up on your best lap", message)


if __name__ == "__main__":
    unittest.main()
