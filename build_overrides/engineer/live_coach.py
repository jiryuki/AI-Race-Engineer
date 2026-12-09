"""Low-cost, telemetry-grounded live coaching with cooldown protection."""
from __future__ import annotations

import threading
import time


class LiveCoach:
    def __init__(self, on_message=None, cooldown_seconds=20.0, delta_threshold_s=0.50):
        self.on_message = on_message or (lambda _message: None)
        self.cooldown_seconds = max(5.0, float(cooldown_seconds))
        self.delta_threshold_s = max(0.1, float(delta_threshold_s))
        self._last_spoken_at = 0.0
        self._last_bucket = None
        self._lock = threading.Lock()

    def evaluate(self, telemetry_snapshot):
        """Speak only when a verified live lap delta against a completed best lap exists."""
        if not telemetry_snapshot:
            return None
        delta = telemetry_snapshot.get("lap_delta_s")
        if delta is None:
            return None
        try:
            delta = float(delta)
        except (TypeError, ValueError):
            return None
        if abs(delta) < self.delta_threshold_s:
            return None
        bucket = ("down" if delta > 0 else "up", int(abs(delta) * 2))
        now = time.monotonic()
        with self._lock:
            if now - self._last_spoken_at < self.cooldown_seconds:
                return None
            if bucket == self._last_bucket and now - self._last_spoken_at < self.cooldown_seconds * 1.5:
                return None
            self._last_spoken_at = now
            self._last_bucket = bucket
        if delta > 0:
            message = (
                f"We are {abs(delta):.1f} seconds down on your best lap at this point. "
                "Focus on matching the reference through the next section."
            )
        else:
            message = (
                f"We are {abs(delta):.1f} seconds up on your best lap at this point. "
                "Good work. Keep the rhythm."
            )
        self.on_message(message)
        return message
