# OBS CapCut Bridge

Local-first Windows scaffold connecting OBS recordings with CapCut Desktop. CapCut remains the editing and rendering engine.

Prerequisites: Windows x64, CPython 3.11, uv, Bun 1.3+, and Git. OBS, FFmpeg, and CapCut automation remain optional integrations.

Run scripts/setup.ps1, then scripts/doctor.ps1. Use scripts/dev.ps1 for separate hot-reload servers (API on 8765, Vite on 5173). Use scripts/build.ps1 followed by scripts/start.ps1 for the local app served by FastAPI at http://127.0.0.1:8765. API docs are at /docs.