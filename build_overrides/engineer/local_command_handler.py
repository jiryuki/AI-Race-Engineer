"""Deterministic, telemetry-grounded radio responses for Alex.

No language model is required for factual race-state answers. All numeric
statements come from the validated context supplied by the telemetry engine.
"""
from __future__ import annotations

import re
from voice.language_manager import LanguageManager


class LocalCommandHandler:
    def __init__(self, engineer_name="Alex"):
        self.engineer_name = engineer_name

    @staticmethod
    def _clean(text):
        return re.sub(r"[^a-z0-9 ]+", " ", (text or "").lower()).strip()

    @staticmethod
    def _format_time(seconds):
        if seconds is None:
            return None
        minutes = int(float(seconds) // 60)
        remainder = float(seconds) - minutes * 60
        return f"{minutes}:{remainder:05.2f}"

    def respond(self, transcript, context=None, language_mode="Auto"):
        context = context or {}
        clean = self._clean(transcript)
        mode = str(language_mode or "Auto")
        if mode.lower().startswith("english"):
            lang = "English"
        elif mode.lower().startswith("indonesian"):
            lang = "Indonesian"
        else:
            lang = LanguageManager.detect_text_language(transcript, fallback="English")

        def reply(en, idn):
            return en if lang == "English" else idn

        if not clean:
            return lang, reply("I didn't catch that. Say again, please.",
                               "Maaf, saya belum menangkap ucapanmu. Bisa ulangi?")
        if any(term in clean for term in (
            "radio check", "are you there", "can you hear me", "tes komunikasi",
            "bisa mendengarku", "apakah kamu mendengar", "halo alex",
        )):
            return lang, reply(
                "Radio check, loud and clear. I'm here and ready.",
                "Radio check, terdengar jelas. Saya siap mendampingi."
            )
        if any(term in clean for term in ("stop talking", "be quiet", "diam dulu", "hentikan suara")):
            return lang, "__STOP_TTS__"
        if any(term in clean for term in ("repeat that", "say again", "ulangi", "ulang jawaban")):
            last = context.get("last_response")
            return lang, last or reply("I have nothing to repeat yet.", "Belum ada jawaban yang bisa saya ulangi.")
        if any(term in clean for term in ("telemetry", "connection", "koneksi", "terhubung", "status radio")):
            connected = bool(context.get("telemetry_connected"))
            return lang, reply(
                "Telemetry is receiving live data." if connected else "Telemetry is not receiving data right now.",
                "Telemetry sedang menerima data langsung." if connected else "Telemetry belum menerima data saat ini."
            )
        if any(term in clean for term in ("speed", "kecepatan", "seberapa cepat")):
            speed = context.get("speed_kmh")
            if speed is None:
                return lang, reply("I don't have a verified speed reading yet.",
                                   "Saya belum memiliki data kecepatan yang terverifikasi.")
            return lang, reply(f"Current speed is {speed:.0f} kilometres per hour.",
                               f"Kecepatan saat ini {speed:.0f} kilometer per jam.")
        if "rpm" in clean or "engine speed" in clean or "putaran mesin" in clean:
            rpm = context.get("rpm")
            if rpm is None:
                return lang, reply("Engine RPM is not available yet.", "Data RPM mesin belum tersedia.")
            return lang, reply(f"Engine speed is {rpm:,.0f} RPM.", f"Putaran mesin saat ini {rpm:,.0f} RPM.")
        if "gear" in clean or "gigi" in clean:
            gear = context.get("gear")
            if gear is None:
                return lang, reply("Gear data is not available yet.", "Data posisi gigi belum tersedia.")
            label = "neutral" if gear == 0 else ("reverse" if gear < 0 else str(gear))
            return lang, reply(f"We are in gear {label}.", f"Saat ini kita menggunakan gigi {label}.")
        if any(term in clean for term in ("best lap", "fastest lap", "lap terbaik", "waktu terbaik")):
            best = context.get("best_lap_time_s")
            formatted = self._format_time(best)
            if formatted is None:
                return lang, reply("We haven't recorded a completed lap for comparison yet.",
                                   "Belum ada lap selesai yang bisa digunakan sebagai pembanding.")
            return lang, reply(f"Our best recorded lap is {formatted}.",
                               f"Catatan lap terbaik yang tersimpan adalah {formatted}.")
        if any(term in clean for term in ("last lap", "previous lap", "lap terakhir", "putaran terakhir", "lap sebelumnya")):
            last = context.get("last_lap_time_s")
            if last is None:
                return lang, reply("The previous lap time is not available yet.",
                                   "Waktu lap sebelumnya belum tersedia.")
            return lang, reply(f"The last lap was {self._format_time(last)}.",
                               f"Waktu lap terakhir adalah {self._format_time(last)}.")
        if any(term in clean for term in ("delta", "pace", "lap comparison", "compare lap",
                                          "selisih", "kecepatan lap", "perbandingan lap")):
            delta = context.get("lap_delta_s")
            if delta is None:
                return lang, reply(
                    "I need one completed reference lap before I can compare your current pace.",
                    "Saya memerlukan satu lap referensi yang sudah selesai sebelum bisa membandingkan pace saat ini."
                )
            if delta > 0:
                return lang, reply(
                    f"We are {delta:.2f} seconds down on your best recorded lap at this point.",
                    f"Kita tertinggal {delta:.2f} detik dari lap terbaik yang tersimpan pada titik ini."
                )
            return lang, reply(
                f"We are {abs(delta):.2f} seconds up on your best recorded lap at this point.",
                f"Kita unggul {abs(delta):.2f} detik dari lap terbaik yang tersimpan pada titik ini."
            )
        if any(term in clean for term in ("lap time", "laptime", "waktu lap", "catatan lap")):
            lap_time = context.get("current_lap_time_s")
            if lap_time is None:
                return lang, reply("Current lap time is not available yet.", "Waktu lap saat ini belum tersedia.")
            return lang, reply(f"Current lap time is {self._format_time(lap_time)}.",
                               f"Waktu lap saat ini {self._format_time(lap_time)}.")
        analysis = context.get("driving_analysis") or {}
        observations = analysis.get("recommendations") or []

        if any(term in clean for term in ("brake point", "braking point", "braking analysis",
                                          "titik pengereman", "analisis pengereman")):
            items = [item for item in observations if item.get("kind") == "braking"]
            if items:
                return lang, " ".join(item.get("en" if lang == "English" else "id", "") for item in items[:2])
            return lang, reply(
                "There is not enough overlapping lap data to compare braking points yet.",
                "Belum ada cukup data lap yang saling tumpang tindih untuk membandingkan titik pengereman."
            )

        if any(term in clean for term in ("throttle analysis", "throttle pickup", "analisis throttle",
                                          "analisis gas", "waktu membuka gas")):
            items = [item for item in observations if item.get("kind") == "throttle"]
            if items:
                return lang, " ".join(item.get("en" if lang == "English" else "id", "") for item in items[:2])
            return lang, reply(
                "There is not enough overlapping lap data to compare throttle application yet.",
                "Belum ada cukup data lap yang saling tumpang tindih untuk membandingkan penggunaan throttle."
            )

        if any(term in clean for term in ("steering analysis", "analisis steering", "analisis kemudi",
                                          "analisis setir")):
            items = [item for item in observations if item.get("kind") == "steering"]
            if items:
                return lang, " ".join(item.get("en" if lang == "English" else "id", "") for item in items[:2])
            return lang, reply(
                "There is not enough overlapping lap data to compare steering input yet.",
                "Belum ada cukup data lap yang saling tumpang tindih untuk membandingkan input kemudi."
            )

        if any(term in clean for term in ("throttle", "accelerator", "gas", "pedal gas")):
            value = context.get("throttle")
            if value is None:
                return lang, reply("Throttle input is not available yet.", "Input throttle belum tersedia.")
            return lang, reply(f"Throttle input is {value * 100:.0f} percent.",
                               f"Input throttle saat ini {value * 100:.0f} persen.")
        if any(term in clean for term in ("brake", "braking", "brakes", "rem", "pengereman")):
            value = context.get("brake")
            if value is None:
                return lang, reply("Brake input is not available yet.", "Input rem belum tersedia.")
            return lang, reply(f"Brake input is {value * 100:.0f} percent.",
                               f"Input rem saat ini {value * 100:.0f} persen.")
        if any(term in clean for term in ("steering", "steer", "kemudi", "setir")):
            value = context.get("steering")
            if value is None:
                return lang, reply("Steering input is not available yet.", "Input kemudi belum tersedia.")
            return lang, reply(f"Steering input is {value:+.2f}.",
                               f"Input kemudi saat ini {value:+.2f}.")
        if any(term in clean for term in ("lap", "putaran")):
            lap, total = context.get("current_lap"), context.get("total_laps")
            if lap is None:
                return lang, reply("Lap information is not available yet.", "Informasi lap belum tersedia.")
            return lang, reply(f"We are on lap {lap} of {total}.",
                               f"Kita berada di lap {lap} dari {total}.")
        if any(term in clean for term in ("position", "place", "posisi", "peringkat")):
            pos = context.get("position")
            if pos is None:
                return lang, reply("Race position is not available yet.", "Posisi balapan belum tersedia.")
            return lang, reply(f"We are currently P{pos}.", f"Saat ini kita berada di posisi P{pos}.")
        if any(term in clean for term in ("racing line", "track map", "garis balap", "jalur balap")):
            analysis = context.get("driving_analysis") or {}
            metrics = analysis.get("metrics") or {}
            offset = metrics.get("average_position_offset_m")
            has_reference = bool(context.get("has_reference_lap"))
            if "comparison" in clean or "perbandingan" in clean:
                if offset is not None:
                    return lang, reply(
                        f"Your recorded vehicle position averages {offset:.1f} metres from the reference position at matched lap distances.",
                        f"Posisi kendaraan yang terekam rata-rata berjarak {offset:.1f} meter dari posisi referensi pada jarak lap yang sama."
                    )
            return lang, reply(
                "A completed best lap is available as a reference. Open Session Analysis to review the recorded line and braking zones."
                if has_reference else "We need one completed lap before a racing-line reference can be created.",
                "Lap terbaik yang selesai sudah tersedia sebagai referensi. Buka Session Analysis untuk melihat garis yang terekam dan zona pengereman."
                if has_reference else "Kita memerlukan satu lap yang selesai sebelum dapat membuat referensi racing line."
            )
        if any(term in clean for term in ("how am i driving", "how is my driving", "driving feedback",
                                          "what should i improve", "bagaimana cara saya mengemudi",
                                          "bagaimana mengemudi saya", "apa yang harus diperbaiki")):
            summary = context.get("driving_summary")
            if isinstance(summary, dict):
                summary = summary.get(lang) or summary.get("English") or summary.get("Indonesian")
            if summary:
                return lang, summary
            if context.get("telemetry_connected"):
                return lang, reply(
                    "I'm receiving your driving inputs. Complete a lap so I can compare your braking, throttle and pace with a reference.",
                    "Saya sedang menerima input mengemudi. Selesaikan satu lap agar saya bisa membandingkan pengereman, throttle, dan pace dengan referensi."
                )
            return lang, reply(
                "I need live telemetry before I can assess your driving.",
                "Saya memerlukan telemetry langsung sebelum bisa menilai cara mengemudimu."
            )
        if re.search(r"\bban\b", clean) or any(term in clean for term in ("tyre", "tyres", "tire", "tires")):
            return lang, reply(
                "I don't have verified tyre wear or tyre temperature data from this telemetry feed, so I won't guess.",
                "Telemetry saat ini belum menyediakan data keausan atau suhu ban yang terverifikasi, jadi saya tidak akan menebaknya."
            )
        if "fuel" in clean or "bahan bakar" in clean:
            return lang, reply(
                "The fuel field is only available as an unverified raw signal. I can't give a reliable fuel estimate yet.",
                "Data bahan bakar masih berupa sinyal mentah yang satuannya belum terverifikasi. Saya belum bisa memberi estimasi yang dapat diandalkan."
            )
        if "weather" in clean or "cuaca" in clean or "rain" in clean or "hujan" in clean:
            return lang, reply(
                "Weather data is not verified in the current telemetry packet.",
                "Data cuaca belum terverifikasi pada paket telemetry saat ini."
            )
        if "strategy" in clean or "strategi" in clean or "pit" in clean:
            return lang, reply(
                "Race strategy is not active yet. I need validated tyre and fuel data before recommending a pit window.",
                "Modul strategi balapan belum aktif. Saya memerlukan data ban dan bahan bakar yang terverifikasi sebelum merekomendasikan pit window."
            )
        if "status" in clean:
            return lang, reply(
                "I'm online. Telemetry is " + ("receiving data." if context.get("telemetry_connected") else "not receiving data."),
                "Saya siap. Telemetry " + ("sedang menerima data." if context.get("telemetry_connected") else "belum menerima data.")
            )
        return lang, reply(
            "Copy. I can report speed, RPM, gear, lap, position, inputs and lap delta when a reference is available. Tyre, fuel and weather values remain unavailable unless verified.",
            "Copy. Saya bisa melaporkan kecepatan, RPM, gigi, lap, posisi, input mengemudi, dan delta lap jika referensi tersedia. Data ban, bahan bakar, dan cuaca tetap tidak tersedia kecuali terverifikasi."
        )
