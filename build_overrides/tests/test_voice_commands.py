import unittest
from engineer.local_command_handler import LocalCommandHandler


class VoiceCommandTests(unittest.TestCase):
    def setUp(self):
        self.handler = LocalCommandHandler("Alex")

    def test_radio_check_english(self):
        language, response = self.handler.respond("Alex, radio check", language_mode="English")
        self.assertEqual(language, "English")
        self.assertIn("loud and clear", response.lower())

    def test_radio_check_indonesian(self):
        language, response = self.handler.respond(
            "Alex, apakah kamu bisa mendengarku?", language_mode="Auto"
        )
        self.assertEqual(language, "Indonesian")
        self.assertIn("terdengar jelas", response.lower())

    def test_speed_from_telemetry_context(self):
        _, response = self.handler.respond(
            "What's our speed?", {"speed_kmh": 265.0}, language_mode="English"
        )
        self.assertIn("265", response)

    def test_unavailable_tyre_data_is_not_invented(self):
        _, response = self.handler.respond("How are my tyres?", language_mode="English")
        self.assertIn("don't have verified tyre", response)

    def test_fuel_signal_not_claimed_as_litres(self):
        _, response = self.handler.respond("How much fuel do we have?", language_mode="English")
        self.assertIn("unverified raw signal", response)

    def test_auto_indonesian_language_with_short_common_question(self):
        language, response = self.handler.respond(
            "Bagaimana pace saya?", {"lap_delta_s": 0.6}, language_mode="Auto"
        )
        self.assertEqual(language, "Indonesian")
        self.assertIn("tertinggal", response.lower())

    def test_lap_delta_comes_from_telemetry_context(self):
        _, response = self.handler.respond(
            "How is my pace?", {"lap_delta_s": 0.42}, language_mode="English"
        )
        self.assertIn("0.42 seconds down", response)

    def test_brake_input_is_reported_dynamically(self):
        _, response = self.handler.respond(
            "How much brake am I using?", {"brake": 0.75}, language_mode="English"
        )
        self.assertIn("75 percent", response)

    def test_reference_lap_unavailable_is_not_invented(self):
        _, response = self.handler.respond(
            "Compare my racing line", {"has_reference_lap": False}, language_mode="English"
        )
        self.assertIn("completed lap", response.lower())


if __name__ == "__main__":
    unittest.main()
