# AI Race Engineer — F1 2014 Portable Build

This repository builds a Windows x64 portable package for Codemasters F1 2014.

## Source bundle required

The full Stage 3 source bundle is provided separately as `AI_Race_Engineer_Source_Bundle.zip`.
Upload that ZIP to the **root of this private repository** using GitHub's web interface. Do not extract it locally and do not rename it.

Once `AI_Race_Engineer_Source_Bundle.zip` is committed to the repository root, the workflow **Build AI Race Engineer Windows Portable** starts automatically on a GitHub-hosted Windows 2022 runner.

## Build pipeline

The workflow:
1. Extracts the Stage 3 source bundle and validates required files.
2. Installs Python dependencies on the hosted runner (not on the user's PC).
3. Runs the automated test suite.
4. Builds Whisper.cpp for Windows x64.
5. Downloads the multilingual `ggml-tiny.bin` model and verifies its SHA-256.
6. Runs a CPU smoke test of Whisper.
7. Builds the one-folder application with PyInstaller.
8. Packages the portable folder as `AI_Race_Engineer_F1_2014_Portable_Full.zip`.
9. Uploads the ZIP as a GitHub Actions artifact for 14 days.

## Download the build

After the workflow finishes successfully:
- Open the repository's **Actions** tab.
- Open the latest successful **Build AI Race Engineer Windows Portable** run.
- Download the artifact named `AI_Race_Engineer_F1_2014_Portable_Full`.

Extract the artifact ZIP and run `AI_Race_Engineer.exe` or `START_AI_RACE_ENGINEER.bat`.

## Important

- The repository is private; keep it private unless you intentionally want to publish the source.
- This repository does not yet contain the full application source until the source bundle ZIP is uploaded.
- The build workflow is not evidence of a successful build until a Windows Actions run finishes successfully.
- Microphone, controller, and F1 2014 UDP telemetry still require testing on the actual Windows PC.
- Whisper and its model are included in the generated portable artifact; the user's PC does not need Git, CMake, Visual Studio Build Tools, Python, or a separate Whisper installation.
- Only verified telemetry fields may be reported. Unknown tyre wear, fuel, weather, damage, and strategy values must remain unavailable rather than invented.
