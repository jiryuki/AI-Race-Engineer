"""Lightweight, telemetry-grounded comparison of current and reference laps.

All comparisons align by lap distance rather than wall-clock time. This module
reports measurable differences only; it does not assign official corner names
or infer undocumented tyre, fuel, weather, or damage values.
"""
from __future__ import annotations

import bisect
import math
from statistics import mean


_NUMERIC_FIELDS = (
    "elapsed_s", "speed_kmh", "throttle", "brake", "steering", "world_x", "world_z"
)


class DrivingAnalysis:
    """Pure analysis helpers; safe to use from the telemetry and UI threads."""

    @staticmethod
    def prepare_reference(samples):
        rows = []
        for row in sorted(samples or [], key=lambda item: float(item.get("lap_distance_m", -1))):
            try:
                distance = float(row["lap_distance_m"])
            except (KeyError, TypeError, ValueError):
                continue
            if not math.isfinite(distance) or distance < 0:
                continue
            clean = dict(row)
            clean["lap_distance_m"] = distance
            if rows and abs(rows[-1]["lap_distance_m"] - distance) < 1e-6:
                rows[-1] = clean
            else:
                rows.append(clean)
        return {"rows": rows, "distances": [row["lap_distance_m"] for row in rows]}

    @staticmethod
    def _interpolate(reference, distance):
        rows = reference.get("rows") or []
        distances = reference.get("distances") or []
        if len(rows) < 2 or not distances:
            return None
        distance = float(distance)
        if distance < distances[0] or distance > distances[-1]:
            return None
        index = bisect.bisect_left(distances, distance)
        if index <= 0:
            return dict(rows[0])
        if index >= len(rows):
            return dict(rows[-1])
        left, right = rows[index - 1], rows[index]
        span = right["lap_distance_m"] - left["lap_distance_m"]
        ratio = 0.0 if span <= 0 else (distance - left["lap_distance_m"]) / span
        result = {"lap_distance_m": distance}
        for field in _NUMERIC_FIELDS:
            a, b = left.get(field), right.get(field)
            try:
                if a is None or b is None:
                    result[field] = None
                else:
                    result[field] = float(a) + ratio * (float(b) - float(a))
            except (TypeError, ValueError):
                result[field] = None
        return result

    @classmethod
    def compare_at_distance(cls, current_sample, prepared_reference):
        """Return one current-vs-reference comparison point, or None outside overlap."""
        if not current_sample or not prepared_reference:
            return None
        distance = current_sample.get("lap_distance_m")
        try:
            distance = float(distance)
        except (TypeError, ValueError):
            return None
        reference = cls._interpolate(prepared_reference, distance)
        if reference is None:
            return None

        def numeric(row, key):
            try:
                value = float(row.get(key))
                return value if math.isfinite(value) else None
            except (TypeError, ValueError):
                return None

        current = {key: numeric(current_sample, key) for key in _NUMERIC_FIELDS}
        reference_values = {key: numeric(reference, key) for key in _NUMERIC_FIELDS}
        comparison = {
            "lap_distance_m": distance,
            "current_speed_kmh": current["speed_kmh"],
            "reference_speed_kmh": reference_values["speed_kmh"],
            "speed_delta_kmh": None,
            "current_throttle": current["throttle"],
            "reference_throttle": reference_values["throttle"],
            "throttle_delta": None,
            "current_brake": current["brake"],
            "reference_brake": reference_values["brake"],
            "brake_delta": None,
            "current_steering": current["steering"],
            "reference_steering": reference_values["steering"],
            "steering_delta": None,
            "position_offset_m": None,
        }
        for field, output in (
            ("speed_kmh", "speed_delta_kmh"),
            ("throttle", "throttle_delta"),
            ("brake", "brake_delta"),
            ("steering", "steering_delta"),
        ):
            a, b = current[field], reference_values[field]
            comparison[output] = a - b if a is not None and b is not None else None

        cx, cz = current["world_x"], current["world_z"]
        rx, rz = reference_values["world_x"], reference_values["world_z"]
        if None not in (cx, cz, rx, rz):
            comparison["position_offset_m"] = math.hypot(cx - rx, cz - rz)
        return comparison

    @classmethod
    def compare_samples(cls, current_samples, reference_samples, max_points=500):
        prepared = reference_samples if isinstance(reference_samples, dict) else cls.prepare_reference(reference_samples)
        rows = current_samples or []
        if len(rows) > max_points:
            stride = max(1, len(rows) // max_points)
            rows = rows[::stride]
        comparisons = []
        for sample in rows:
            item = cls.compare_at_distance(sample, prepared)
            if item is not None:
                comparisons.append(item)
        return comparisons

    @staticmethod
    def braking_zones(samples):
        """Infer brake-input zones; these are not official track corner labels."""
        zones, active = [], None
        rows = sorted(samples or [], key=lambda row: float(row.get("lap_distance_m", 0.0)))
        for row in rows:
            try:
                distance = float(row.get("lap_distance_m"))
                brake = float(row.get("brake") or 0.0)
                speed = float(row.get("speed_kmh") or 0.0)
                throttle = float(row.get("throttle") or 0.0)
            except (TypeError, ValueError):
                continue
            if active is None and brake >= 0.20:
                active = {
                    "start_m": distance, "end_m": distance, "peak_brake": brake,
                    "entry_speed_kmh": speed, "min_speed_kmh": speed,
                    "throttle_pickup_m": None, "exit_speed_kmh": speed,
                }
                continue
            if active is None:
                continue
            active["end_m"] = distance
            active["peak_brake"] = max(active["peak_brake"], brake)
            active["min_speed_kmh"] = min(active["min_speed_kmh"], speed)
            active["exit_speed_kmh"] = speed
            if active["throttle_pickup_m"] is None and brake <= 0.10 and throttle >= 0.20:
                active["throttle_pickup_m"] = distance
            if brake < 0.05:
                if active["end_m"] - active["start_m"] >= 2.0:
                    zones.append(active)
                active = None
        if active and active["end_m"] - active["start_m"] >= 2.0:
            zones.append(active)
        return zones

    @classmethod
    def analyze(cls, current_samples, reference_samples, current_snapshot=None):
        """Create a session comparison and cautious, bilingual coaching observations."""
        current_samples = list(current_samples or [])
        reference_samples = list(reference_samples or [])
        if len(current_samples) < 2 or len(reference_samples) < 2:
            return {
                "available": False, "points_compared": 0, "metrics": {},
                "braking_zone_comparison": [], "recommendations": [],
                "summary_en": "Complete a valid reference lap and collect more current-lap data before driving analysis is available.",
                "summary_id": "Selesaikan satu lap referensi yang valid dan kumpulkan lebih banyak data lap saat ini sebelum analisis mengemudi tersedia.",
            }

        prepared = cls.prepare_reference(reference_samples)
        comparisons = cls.compare_samples(current_samples, prepared)
        if not comparisons:
            return {
                "available": False, "points_compared": 0, "metrics": {},
                "braking_zone_comparison": [], "recommendations": [],
                "summary_en": "The current lap and reference lap do not have overlapping lap-distance samples.",
                "summary_id": "Lap saat ini dan lap referensi tidak memiliki sampel jarak lintasan yang saling tumpang tindih.",
            }

        def average(key, absolute=False):
            values = [row[key] for row in comparisons if row.get(key) is not None]
            if absolute:
                values = [abs(value) for value in values]
            return mean(values) if values else None

        current_zones = cls.braking_zones(current_samples)
        reference_zones = cls.braking_zones(reference_samples)
        zone_comparisons = []
        for index, (current_zone, reference_zone) in enumerate(
            zip(current_zones, reference_zones), start=1
        ):
            start_delta = current_zone["start_m"] - reference_zone["start_m"]
            pickup_delta = None
            if (current_zone.get("throttle_pickup_m") is not None
                    and reference_zone.get("throttle_pickup_m") is not None):
                pickup_delta = current_zone["throttle_pickup_m"] - reference_zone["throttle_pickup_m"]
            zone_comparisons.append({
                "zone_index": index,
                "current_brake_start_m": current_zone["start_m"],
                "reference_brake_start_m": reference_zone["start_m"],
                "brake_start_delta_m": start_delta,
                "current_throttle_pickup_m": current_zone.get("throttle_pickup_m"),
                "reference_throttle_pickup_m": reference_zone.get("throttle_pickup_m"),
                "throttle_pickup_delta_m": pickup_delta,
                "current_min_speed_kmh": current_zone["min_speed_kmh"],
                "reference_min_speed_kmh": reference_zone["min_speed_kmh"],
                "minimum_speed_delta_kmh": current_zone["min_speed_kmh"] - reference_zone["min_speed_kmh"],
            })

        metrics = {
            "average_speed_delta_kmh": average("speed_delta_kmh"),
            "average_throttle_delta": average("throttle_delta"),
            "average_brake_delta": average("brake_delta"),
            "average_absolute_steering_delta": average("steering_delta", absolute=True),
            "average_position_offset_m": average("position_offset_m"),
            "points_compared": len(comparisons),
        }
        recommendations = []
        speed_delta = metrics["average_speed_delta_kmh"]
        throttle_delta = metrics["average_throttle_delta"]
        steering_delta = metrics["average_absolute_steering_delta"]
        if speed_delta is not None and speed_delta <= -4.0:
            value = abs(speed_delta)
            recommendations.append({
                "kind": "speed", "severity": "info",
                "en": f"Average speed is {value:.1f} km/h below the reference at matched lap distances. Review the affected sections before changing your approach.",
                "id": f"Kecepatan rata-rata {value:.1f} km/jam di bawah referensi pada jarak lintasan yang sama. Tinjau bagian terkait sebelum mengubah cara mengemudi.",
            })
        if throttle_delta is not None and throttle_delta <= -0.12:
            value = abs(throttle_delta) * 100.0
            recommendations.append({
                "kind": "throttle", "severity": "info",
                "en": f"Throttle input averages {value:.0f} percentage points below the reference. Check throttle pickup and corner exits in the compared sections.",
                "id": f"Input throttle rata-rata {value:.0f} poin persentase di bawah referensi. Periksa waktu mulai membuka gas dan keluar tikungan pada bagian yang dibandingkan.",
            })
        if steering_delta is not None and steering_delta >= 0.30:
            recommendations.append({
                "kind": "steering", "severity": "info",
                "en": "Steering input differs noticeably from the reference. Review those sections; this alone does not prove understeer or oversteer.",
                "id": "Input kemudi cukup berbeda dari referensi. Tinjau bagian tersebut; perbedaan ini saja tidak membuktikan understeer atau oversteer.",
            })
        for zone in zone_comparisons:
            delta = zone["brake_start_delta_m"]
            if abs(delta) >= 15.0:
                direction_en = "later" if delta > 0 else "earlier"
                direction_id = "lebih lambat" if delta > 0 else "lebih awal"
                recommendations.append({
                    "kind": "braking", "severity": "info",
                    "en": f"In inferred braking zone {zone['zone_index']}, brake input begins about {abs(delta):.0f} m {direction_en} than on the reference lap. Review entry speed and stability before adjusting it.",
                    "id": f"Pada zona pengereman terindikasi {zone['zone_index']}, input rem dimulai sekitar {abs(delta):.0f} m {direction_id} dibanding lap referensi. Tinjau kecepatan masuk dan kestabilan sebelum mengubah titik rem.",
                })
            pickup = zone.get("throttle_pickup_delta_m")
            if pickup is not None and abs(pickup) >= 15.0:
                direction_en = "later" if pickup > 0 else "earlier"
                direction_id = "lebih lambat" if pickup > 0 else "lebih awal"
                recommendations.append({
                    "kind": "throttle", "severity": "info",
                    "en": f"Throttle pickup in inferred braking zone {zone['zone_index']} occurs about {abs(pickup):.0f} m {direction_en} than on the reference lap.",
                    "id": f"Pembukaan throttle pada zona pengereman terindikasi {zone['zone_index']} terjadi sekitar {abs(pickup):.0f} m {direction_id} dibanding lap referensi.",
                })

        if recommendations:
            summary_en = recommendations[0]["en"]
            summary_id = recommendations[0]["id"]
        else:
            summary_en = "No large input or speed differences were detected in the currently overlapping samples."
            summary_id = "Belum terdeteksi perbedaan input atau kecepatan yang besar pada sampel yang saat ini saling tumpang tindih."

        return {
            "available": True,
            "points_compared": len(comparisons),
            "metrics": metrics,
            "braking_zone_comparison": zone_comparisons,
            "recommendations": recommendations,
            "summary_en": summary_en,
            "summary_id": summary_id,
        }
