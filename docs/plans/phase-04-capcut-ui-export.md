# Phase 4 — CapCut UI automation and verified export

- **Goal:** continue a Phase 3 draft into a verified MP4 while keeping CapCut as
  the only editor/render engine.
- **Status:** **in progress**. The first safe slice separates draft and export
  paths and verifies manual exports. The serialized worker, named-control UIA
  driver, manual fallback, cancellation checkpoints, retry, and restart recovery
  are now implemented in code. Automated and live CapCut checks remain unrun.
- **Source of truth:** [Roadmap](../ROADMAP.md), [CapCut automation](../CAPCUT_AUTOMATION.md),
  [MVP flow](../MVP_FLOW.md), and the existing [Phase 2C/3 plan](phase-02c-03-active-template-english-learning.md).

## Product flow

### Discovery fix — 2026-12-06

The installed CapCut was moved to drive E, while its uninstall registry still pointed
to drive C. Discovery now falls back to Windows Start Menu shortcuts, rejects the
uninstaller as an application target, and resolves version directories before the
root launcher (whose product version is only 1.0). Live discovery returns the actual
4.6.0.37651808da1 UI executable. Live UIA attachment also exposed a helper-process
selection bug: attachment now uses the visible window handle for the selected
executable, and launch sets its working directory. The live CapCut window was
successfully attached after this fix. Automated export calibration remains pending.

1. The user chooses a recording, reusable template/version, and text, then presses
   **Start Editing**. That explicit action creates one idempotent job.
2. Phase 3 clones the template into a new CapCut project. Its location is returned
   as `draft_path`; it is never represented as an exported video.
3. Phase 4 attempts to open the clone and export it only when the installed CapCut
   UI has a verified automation profile. Otherwise the job says
   `WAITING_FOR_USER` and tells the user to open that clone and export in CapCut.
4. A verified manual or automatic output is stored in `output_path`. The job may
   become `COMPLETED` only after ffprobe confirms an MP4 with video and audio and
   a duration within ±1 second of the generated draft duration.
5. A rejected file leaves the job waiting for another export path. It must never
   overwrite the source recording, saved template, or another export.

## Phase slices and implementation order

### P4.1 — Job/output contract and manual verification (implemented)

- Add `jobs.draft_path` and migrate the old waiting-job `output_path` values,
  which actually held draft directories, into it.
- Keep `output_path` reserved for the verified MP4.
- Add `POST /jobs/{jobId}/verify-output`, OpenAPI and a runnable Postman request.
- Verify file exists, is non-empty `.mp4`, has video and audio streams, and has
  duration within one second of `draft_meta_info.json.tm_duration`; compare
  resolution and FPS against the pinned template mapping when configured.
- Return `COMPLETED` only on verification success. An invalid export returns a
  specific error and the job returns to `WAITING_FOR_USER`.
- The verification request is a fallback until automated export is verified.

### P4.2 — UI automation spike and compatibility profile

- Record CapCut executable/product version and inspect its UIA tree on Home,
  project editor, export dialog, and export-complete screen.
- Determine a reliable project-open operation and whether export controls expose
  stable automation identifiers. Never assume a keyboard shortcut from another
  CapCut build.
- Add a per-version profile only after a human-run calibration proves each
  transition and destination field. Unsupported versions must stay on manual
  fallback.
- **Current finding:** CapCut 4.6.0.37651808da1 exposes a sparse QML accessibility
  tree; project cards are detectable, but the relevant controls are not reliably
  named. Blind coordinates are not an acceptable unattended export driver.
- **Implemented:** a fail-closed UIA adapter is pinned to the observed version and
  clicks only the unique named project card and Export controls; it requires named
  export name/folder/resolution/FPS fields. Missing or ambiguous controls return a
  specific manual-fallback code without blind coordinates.
- **Must be calibrated by the user:** the supported-version entry and each field
  selector are provisional until a live export verifies them on this installation.

### P4.3 — Serialized export worker (implemented; untested)

- Start a single background worker from FastAPI lifespan; serialize all CapCut
  UI work through `SerializedCapCutWorker`.
- Worker steps: validate clone and CapCut profile → open exact cloned draft →
  confirm expected project identity → set export directory/name/resolution/FPS →
  start export → wait with timeout → pass candidate to P4.1 verifier.
- Run blocking Windows UI automation outside the asyncio event loop.
- Never close or terminate an unrelated CapCut project/process. If the current
  user session is ambiguous, fall back to `WAITING_FOR_USER`.
- The worker queues jobs after Start Editing, uses a process-wide thread lock,
  creates one deterministic per-job export destination, waits for a stable file,
  and invokes the same ffprobe verifier before completion.

### P4.4 — cancellation, retry, and recovery

- **Implemented, untested:** `POST /jobs/{id}/cancel` immediately cancels `QUEUED` or
  `WAITING_FOR_USER` jobs. For active CapCut/export states, it records a cancel request
  and the worker honors it at a safe checkpoint without killing CapCut.
- **Implemented, untested:** `POST /jobs/{id}/retry` accepts failed/cancelled jobs,
  reuses their pinned recording/template version/text inputs, and calls the normal
  Start Editing path to create a new job and clone. The caller supplies a fresh
  idempotency key; replays with that key return the same job.
- **Implemented, untested:** active cancellation is persisted and honored before
  opening/export and after an export has safely finished; CapCut is not killed.
- **Implemented, untested:** on startup, interrupted UI/export/verify jobs return
  to `WAITING_FOR_USER`, retaining draft and candidate paths. Retry creates a
  fresh job and clone from the original pinned inputs.

## State and progress contract

`QUEUED → VALIDATING → CLONING_TEMPLATE → REPLACING_MEDIA → UPDATING_TIMELINE
→ OPENING_CAPCUT → EDITING → EXPORTING → VERIFYING_OUTPUT → COMPLETED`.

Any unsupported UI, ambiguous project identity, or user action required must
move to `WAITING_FOR_USER` with a machine-readable reason and the `draft_path`.
Export errors must not produce `COMPLETED`; `output_path` stays empty until
verification passes. Cancellation and retry must preserve the transition rules
and record the last useful error.

## Safety rules

- CapCut stays the render engine. Do not synthesize or re-encode output through
  another library.
- Never write to the saved template snapshot, source recording, or original
  CapCut project. Export to a distinct, deterministic job destination.
- Use one UI worker and a lock shared by all worker instances in the process.
- Pin supported app/UI versions. Fail closed on unknown builds or inaccessible
  dialogs; no blind image/coordinate clicking in unattended mode.
- Verify the candidate file from disk; an export dialog closing or progress bar
  reaching 100% is not proof of a valid export.
- Keep UI/video dependencies optional. Missing automation dependencies must
  report manual fallback, not success.

## Acceptance criteria

### Automated checks

- [x] Code: migration preserves old generated draft paths and clears their misleading
  `output_path` values.
- [x] Code: API contract distinguishes `draft_path` and verified `output_path`.
- [x] Code: verifier checks streams/duration and configured resolution/FPS.
- [x] Code: cancel preserves drafts; retry creates a new job from pinned inputs.
- [ ] NOT RUN (user will run): migration/API/verifier/worker/cancel/retry automated tests.
- [x] Quality checks: backend Ruff; frontend format, lint, typecheck, and production build;
  OpenAPI syntax lint; Postman collection lint.
- [ ] NOT RUN: authenticated Postman governance lint (requires Postman login; syntax lint passed).
- [ ] Missing/empty/non-MP4/corrupt/no-audio/wrong-duration/resolution/FPS candidates cannot
  complete a job.
- [ ] Only a successful ffprobe result transitions to `COMPLETED`.
- [ ] Two queued CapCut jobs never manipulate the UI concurrently.
- [ ] Unsupported CapCut version, missing dependency, timeout, and restart each
  return a visible recoverable state with a useful error code.
- [ ] Cancel/retry never edits the original template or reuses a failed clone.

### Live CapCut gate

- [ ] NOT RUN: On the user's installed CapCut build, verify open-project targeting, template
  text/font rendering, 30× speed, duration, and music policy for both a shorter
  and longer recording.
- [ ] NOT RUN: Export at configured resolution/FPS. Confirm the named MP4 and streams/duration
  with ffprobe, and verify an invalid file does not complete.
- [ ] NOT RUN: Run a second job after the first; confirm UI serialization and that neither
  source draft nor saved template changed.

## Current result and remaining work

P4.1–P4.4 code paths are implemented: manual and automated output verification,
the version-pinned UIA driver, serialized queue, safe cancellation, fresh-clone
retry, and restart reconciliation. Contract, UI, Postman requests, and docs are
updated. **Quality checks passed** (backend Ruff; frontend format/lint/typecheck/build;
OpenAPI syntax lint; Postman collection lint). The automated test suites and live
CapCut checks have not been run, per the user's instruction to leave testing to them.

Phase 4 code is present, but Phase 4 is **not accepted complete until the
following validation passes**. The UI selectors and product-version pin are
provisional and may need adjustment from live evidence:

1. Run the automated test suites and `scripts/test.ps1`; record exact results here.
2. On the user's CapCut 4.6.0.37651808da1, calibrate project targeting and export
   controls. Do not implement unattended coordinate clicks if stable controls
   cannot be established.
3. Confirm the worker opens the exact clone, sets output folder/name/resolution/FPS,
   exports and finds a stable file; if a named control is missing, provide its UIA
   name and update the selector rather than introducing coordinate clicks.
4. Run two real recordings (shorter and longer), verify timeline/text/font/music,
   output resolution/FPS/audio/duration, rejection of a bad MP4, idempotent retry,
   and source/template immutability. Save evidence and mark each gate.
5. Only after automated and live gates pass, mark Phase 4 accepted. Its current
   implementation commit is `06cfc84`; that commit does not mean the phase passed testing.
