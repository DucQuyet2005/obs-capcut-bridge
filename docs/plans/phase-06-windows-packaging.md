# Phase 6 — Windows packaging and installation

- **Status:** implementation complete; acceptance is pending Windows build and
  install lifecycle checks. Phases 1–5 remain subject
  to their recorded acceptance checks; packaging work does not certify those
  workflows.
- **Goal:** let a Windows user install and launch the local app without Python,
  uv, Bun, or a source checkout, while keeping the app bound to localhost.
- **Scope:** PyInstaller one-folder package, per-user install/upgrade/uninstall,
  optional login startup, local logs/storage, environment doctor, and OBS dock
  setup instructions.
- **Out of scope:** MSI/MSIX, code signing, automatic OBS profile edits, automatic
  CapCut/OBS installation, cloud services, and machine-wide/admin installation.

## User flow

1. A developer builds the React assets and runs `scripts/package.ps1` to produce
   `dist/OBS CapCut Bridge`.
2. The user runs `scripts/install.ps1` from that package. It installs under the
   current user's LocalAppData, creates Start Menu shortcuts, and preserves an
   existing `.env` and `storage` data on upgrades.
3. The user starts the app from the shortcut. A hidden local process serves
   `http://127.0.0.1:8765`; logs go under the install's `storage/logs` folder.
4. The user adds the Custom Browser Dock once in OBS using the documented URL.
   Login startup is opt-in and uses the Windows Startup folder.
5. `scripts/doctor.ps1` reports app health, writable storage, OBS WebSocket,
   CapCut, and optional media tools without printing secrets.
6. Uninstall removes app files and shortcuts but preserves `.env` and `storage`
   unless the user explicitly passes `-RemoveUserData`.

## Implementation slices

### P6.1 — Frozen runtime paths and entry point

- Add a PyInstaller entry point that launches the existing FastAPI app through
  Uvicorn.
- Resolve bundled Alembic migrations and React assets from PyInstaller's bundle;
  keep `.env` and relative database/output paths anchored to the app runtime
  working directory.
- Keep development paths and current `scripts/start.ps1` behavior working.

### P6.2 — Reproducible one-folder package

- Use the already-declared PyInstaller development extra; add no dependency.
- Bundle app code, runtime integrations, migration files, and built frontend.
- Produce a clearly named folder under `dist`; include launcher/install scripts,
  `.env.example`, and setup notes. Exclude source secrets, databases, media, and
  logs.

### P6.3 — Per-user lifecycle

- Add install, launch, stop, and uninstall scripts.
- Create Start Menu shortcuts and optional login startup; do not opt in silently.
- Make upgrade idempotent and preserve `.env` plus `storage`; require an explicit
  switch to delete user data at uninstall.
- Never bind the packaged server outside `127.0.0.1` by default.

### P6.4 — Doctor and OBS setup

- Expand the doctor to check installed/development mode, local API health, app
  storage writability, OBS WebSocket config, CapCut, and ffmpeg/ffprobe.
- Keep OBS profile configuration read-only. Document the one-time Custom Browser
  Dock setup and the packaged app URL.

## Safety decisions

- Install per-user under `%LOCALAPPDATA%`; no elevation and no machine-wide writes.
- The package contains no `.env`, database, media, export, or user template data.
- Upgrade copies program files without deleting user data. Uninstall preserves
  user data unless `-RemoveUserData` is explicitly supplied.
- Startup is optional. OBS and CapCut remain user-installed dependencies.
- Doctor output must not display the OBS password or other secret values.

## Acceptance and test plan

- [ ] A clean Windows build creates a runnable one-folder package without a
  source checkout or developer Python/Bun installations.
- [ ] The bundled frontend and Alembic migrations load from the package.
- [ ] Fresh per-user install creates shortcuts and initializes `.env` and storage.
- [ ] Upgrade preserves the existing `.env`, database, templates, and exports.
- [ ] Login startup is opt-in, launches only one instance, and can be removed.
- [ ] Stop and uninstall target only the installed app process and files.
- [ ] Uninstall preserves user data by default and removes it only with the flag.
- [ ] Doctor reports API and dependency state accurately without secret leakage.
- [ ] OBS Custom Browser Dock connects to the packaged app after restart.
- [ ] Python lint/tests, frontend checks, package build, fresh install, upgrade,
  startup, stop, uninstall, and OBS dock smoke checks pass on Windows.

## Implementation status (2026-12-05)

- [x] P6.1 frozen entry point and bundle-aware migration/frontend paths.
- [x] P6.2 PyInstaller one-folder spec and package assembly script.
- [x] `scripts/package.ps1` completed a PyInstaller package build on Windows with
  the repository's Python 3.11 environment. The packaged executable was not run.
- [x] P6.3 per-user install/upgrade, launch/stop, optional login startup, and
  data-preserving uninstall scripts.
- [x] P6.4 doctor checks and OBS dock installation guide.
- [x] Existing-install upgrade smoke check: packaged executable starts, upgrades
  the existing SQLite database to `0007_capcut_worker_recovery`, serves `/dock`
  and its built JavaScript bundle with HTTP 200, and preserves the install's
  `.env` and `storage` directories.
- [ ] Windows package build, fresh install, upgrade, startup, stop, uninstall,
  and OBS UI dock smoke checks have not all been run. The existing-install
  upgrade and HTTP dock checks above passed; fresh install, login startup,
  stop/uninstall, and reconnect inside OBS remain pending.
- [ ] Automated backend/frontend test suites have not been run for this phase.

The code and packaging workflow are in place. Phase 6 is not accepted until the
Windows-specific checks above pass; keep the package marked preview until then.
