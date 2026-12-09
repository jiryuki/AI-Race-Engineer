import threading
import unittest

from voice.voice_runtime import VoiceRuntime


class FakeTTS:
    def __init__(self):
        self.calls = []

    def speak(self, *args, **kwargs):
        self.calls.append((args, kwargs))


class VoiceCoachingRuntimeTests(unittest.TestCase):
    def make_runtime(self):
        runtime = object.__new__(VoiceRuntime)
        runtime.settings = {
            "voice_assistant_enabled": True,
            "tts_voice_id": "",
            "tts_rate": 185,
            "tts_volume": 1.0,
        }
        runtime._lock = threading.RLock()
        runtime._stopping = False
        runtime._recording = False
        runtime._processing = False
        runtime._tts_busy = False
        runtime._last_response = ""
        runtime.tts = FakeTTS()
        runtime.on_response = lambda text: None
        runtime.on_info = lambda text: None
        return runtime

    def test_speak_coaching_queues_dynamic_message(self):
        runtime = self.make_runtime()
        self.assertTrue(runtime.speak_coaching("We are down on the reference lap."))
        self.assertEqual(len(runtime.tts.calls), 1)
        self.assertEqual(runtime.tts.calls[0][0][0], "We are down on the reference lap.")

    def test_speak_coaching_does_not_interrupt_active_radio(self):
        runtime = self.make_runtime()
        runtime._processing = True
        self.assertFalse(runtime.speak_coaching("Coach message"))
        self.assertEqual(runtime.tts.calls, [])

    def test_speak_coaching_respects_voice_disabled(self):
        runtime = self.make_runtime()
        runtime.settings["voice_assistant_enabled"] = False
        self.assertFalse(runtime.speak_coaching("Coach message"))
        self.assertEqual(runtime.tts.calls, [])


if __name__ == "__main__":
    unittest.main()
