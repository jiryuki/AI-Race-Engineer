AI RACE ENGINEER — F1 2014 ADVANCED PORTABLE
===========================================

CARA MENJALANKAN
1. Ekstrak seluruh isi ZIP ke satu folder yang bisa ditulis.
2. Jalankan AI_Race_Engineer.exe atau START_AI_RACE_ENGINEER.bat.
3. UDP telemetry mulai mendengarkan otomatis pada IP/port di config.json.
4. Buka F1 2014 dan mulai sesi balapan.
5. Tekan dan tahan F9 untuk berbicara kepada Alex, lalu lepaskan untuk memproses suara.

BACKGROUND MODE
- Tombol X atau Minimize menyembunyikan dashboard ke Windows System Tray jika Background Mode aktif.
- Alex, PTT, dan telemetry tetap berjalan selama aplikasi berada di System Tray.
- Klik kanan ikon AI Race Engineer di System Tray untuk membuka dashboard atau mengaktifkan/menonaktifkan Voice Assistant, Live Coaching, dan Telemetry.
- Gunakan Exit Application dari menu System Tray untuk menghentikan seluruh aplikasi.

FITUR
- Telemetry UDP F1 2014 dengan decoder konservatif untuk paket legacy 264-byte yang telah diamati.
- Rekam telemetry per lap dan simpan lap yang selesai di database lokal.
- Lap delta terhadap lap terbaik yang direkam pada sesi yang sama.
- Analisis zona pengereman berdasarkan input brake/throttle.
- Perbandingan garis racing line dari koordinat world position, jika field tersebut tersedia.
- Live coaching ringan berbasis delta lap, dengan cooldown agar tidak terlalu sering berbicara.
- Push-to-Talk keyboard/controller, default F9.
- Speech-to-Text offline menggunakan Whisper.cpp multilingual tiny.
- Text-to-Speech menggunakan Windows SAPI5 dan voice yang tersedia di Windows.
- Mode bahasa Auto / English / Indonesian.
- Team Radio History dan Session Analysis.

KOMPONEN SUARA
- Speech recognition: Whisper.cpp multilingual tiny, offline.
- TTS: Windows SAPI5, menggunakan voice yang tersedia di Windows.
- PTT default: F9.
- Bahasa: Auto / English / Indonesian.

BATASAN DATA
- Racing line membutuhkan world-position samples yang valid dan lap referensi yang telah selesai.
- Zona pengereman adalah hasil inferensi dari input pedal, bukan nama tikungan resmi.
- Lap delta hanya tersedia setelah satu lap referensi selesai direkam dalam sesi yang sama.
- Decoder saat ini belum memverifikasi tyre wear, fuel quantity, weather, car damage, atau strategi pit.
- Data yang tidak tersedia/terverifikasi akan tetap ditampilkan sebagai Unavailable dan tidak boleh ditebak.
- Pengujian sintetis tidak membuktikan integrasi dengan sesi F1 2014 asli; pengujian perangkat fisik tetap diperlukan.

TIDAK PERLU DIINSTAL
Portable release membawa runtime Python, library aplikasi, Whisper.cpp,
DLL, model multilingual, dan komponen System Tray. Jangan memindahkan file
secara terpisah. Jangan menghapus folder _internal, models, tools, atau licenses.

Log, konfigurasi, riwayat radio, dan sesi telemetry disimpan di folder aplikasi.
Simpan salinan config.json sebelum mengganti versi aplikasi.


ADVANCED DRIVING ANALYSIS
-------------------------
After at least one valid lap has been completed, the application can compare
current-lap samples with the saved best-lap reference at matching lap distances.
The comparison reports observed speed, throttle, brake, steering and recorded
world-position differences. Brake zones are inferred from brake-pedal input;
they are not official circuit corner names.

LIVE COACHING
-------------
Live Coach can provide brief cues from verified lap delta and matched-distance
driver-input comparisons. In Auto language mode, the coaching language follows
the most recently recognized driver language; before the first voice exchange,
English is used as the fallback. Coaching has a cooldown to avoid excessive
radio messages.

LIMITATIONS
-----------
- Driving comparisons require a completed reference lap and overlapping samples.
- Racing-line position offset is a world-position difference at matched lap
  distance; it is not a certified lateral deviation from an ideal racing line.
- Brake zones are inferred from pedal input and are not official corner labels.
- The application does not infer tyre wear, fuel quantity, weather or car damage
  from unverified raw telemetry signals.
- Automated CI checks do not replace a physical test with F1 2014, a microphone,
  speakers and a controller on the target Windows 10 PC.
- Alex uses a lightweight local command/intent engine for telemetry-grounded
  answers. This build does not include a general-purpose local LLM.
