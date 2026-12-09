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

    def evaluate(self, telemetry_snapshot, language_mode="English"):
        """Select one concise cue from verified lap delta and matched-distance inputs."""
        if not telemetry_snapshot:
            return None

        candidate = None
        delta = telemetry_snapshot.get("lap_delta_s")
        try:
            delta = float(delta) if delta is not None else None
        except (TypeError, ValueError):
            delta = None
        if delta is not None and abs(delta) >= self.delta_threshold_s:
            bucket = ("delta", "down" if delta > 0 else "up", int(abs(delta) * 2))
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
            message_id = (
                f"Kita tertinggal {abs(delta):.1f} detik dari lap terbaik pada titik ini. "
                "Fokus menyamai referensi di bagian berikutnya."
                if delta > 0 else
                f"Kita unggul {abs(delta):.1f} detik dari lap terbaik pada titik ini. Pertahankan ritmenya."
            )
            candidate = (bucket, message, message_id)

        comparison = telemetry_snapshot.get("reference_comparison") or {}
        if candidate is None and comparison:
            throttle_delta = comparison.get("throttle_delta")
            speed_delta = comparison.get("speed_delta_kmh")
            brake_delta = comparison.get("brake_delta")
            steering_delta = comparison.get("steering_delta")
            position_offset = comparison.get("position_offset_m")
            current_brake = comparison.get("current_brake")
            try:
                if (throttle_delta is not None and speed_delta is not None
                        and float(throttle_delta) <= -0.25 and float(speed_delta) <= -5.0
                        and (current_brake is None or float(current_brake) <= 0.10)):
                    gap = abs(float(throttle_delta)) * 100
                    speed_gap = abs(float(speed_delta))
                    message_en = (
                        f"At this point, throttle is {gap:.0f} percentage points lower than your best lap and speed is "
                        f"{speed_gap:.0f} kilometres per hour down. Review the corner exit and apply throttle progressively when the car is stable."
                    )
                    message_id = (
                        f"Pada titik ini, input throttle {gap:.0f} poin persentase lebih rendah dari lap terbaik dan "
                        f"kecepatan tertinggal {speed_gap:.0f} km/jam. Tinjau keluar tikungan dan buka gas bertahap saat mobil stabil."
                    )
                    candidate = (("throttle", int(gap // 5)), message_en, message_id)
                elif brake_delta is not None and float(brake_delta) >= 0.30:
                    gap = float(brake_delta) * 100
                    message_en = f"Brake input is {gap:.0f} percentage points higher than your best lap at this distance. Review your braking and release phase."
                    message_id = f"Input rem {gap:.0f} poin persentase lebih tinggi dibanding lap terbaik pada jarak ini. Tinjau fase pengereman dan pelepasan rem."
                    candidate = (("brake", int(gap // 5)), message_en, message_id)
                elif steering_delta is not None and abs(float(steering_delta)) >= 0.35:
                    message_en = "Steering input differs noticeably from your best lap at this distance. Review the steering trace after the session."
                    message_id = "Input kemudi cukup berbeda dari lap terbaik pada jarak ini. Tinjau grafik steering setelah sesi."
                    candidate = (("steering", int(abs(float(steering_delta)) * 10)), message_en, message_id)
                elif position_offset is not None and float(position_offset) >= 8.0:
                    message_en = f"Your recorded vehicle position is {float(position_offset):.0f} metres from the reference position at this lap distance. Review this section in the session analysis."
                    message_id = f"Posisi kendaraan yang terekam berjarak {float(position_offset):.0f} meter dari posisi referensi pada jarak lap ini. Tinjau bagian ini di analisis sesi."
                    candidate = (("position", int(float(position_offset) // 2)), message_en, message_id)
            except (TypeError, ValueError):
                candidate = None

        if candidate is None:
            return None
        bucket, message_en, message_id = candidate
        language = str(language_mode or "English").lower()
        message = message_id if language.startswith("indonesian") else message_en
        now = time.monotonic()
        with self._lock:
            if now - self._last_spoken_at < self.cooldown_seconds:
                return None
            if bucket == self._last_bucket and now - self._last_spoken_at < self.cooldown_seconds * 1.5:
                return None
            self._last_spoken_at = now
            self._last_bucket = bucket
        self.on_message(message)
        return message
