# Phase 4 — CapCut UI automation and verified export

- **Goal:** continue a Phase 3 draft into a verified MP4 while keeping CapCut as
  the only editor/render engine.
- **Status:** **in progress**. The first safe slice separates draft and export
  paths and lets the user submit a manual CapCut export for ffprobe verification.
  Automatic opening/export, cancellation, retry, and crash recovery remain open.
- **Source of truth:** [Roadmap](../ROADMAP.md), [CapCut automation](../CAPCUT_AUTOMATION.md),
  [MVP flow](../MVP_FLOW.md), and the existing [Phase 2C/3 plan](phase-02c-03-active-template-english-learning.md).

## Product flow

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
  duration within one second of `draft_meta_info.json.tm_duration`.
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

### P4.3 — Serialized export worker

- Start a single background worker from FastAPI lifespan; serialize all CapCut
  UI work through `SerializedCapCutWorker`.
- Worker steps: validate clone and CapCut profile → open exact cloned draft →
  confirm expected project identity → set export directory/name/resolution/FPS →
  start export → wait with timeout → pass candidate to P4.1 verifier.
- Run blocking Windows UI automation outside the asyncio event loop.
- Never close or terminate an unrelated CapCut project/process. If the current
  user session is ambiguous, fall back to `WAITING_FOR_USER`.

### P4.4 — cancellation, retry, and recovery

- Cancel queued work immediately. During UI/export, cancel only at a safe
  checkpoint; do not kill CapCut or remove a draft while CapCut may write it.
- Retry creates a new job and a new clone with the same pinned recording,
  template version, and text inputs; it never reuses a potentially damaged draft.
- On application restart, reconcile in-progress jobs. Preserve their draft and
  output candidates; move interrupted work to an explicit recoverable state,
  not a permanent spinner or false completion.
- Preserve idempotency for Start Editing and make retry idempotent separately.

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

- Migration preserves old generated draft paths and clears their misleading
  `output_path` values.
- API contract distinguishes `draft_path` and verified `output_path`.
- Missing/empty/non-MP4/corrupt/no-audio/wrong-duration candidates cannot
  complete a job.
- Only a successful ffprobe result transitions to `COMPLETED`.
- Two queued CapCut jobs never manipulate the UI concurrently.
- Unsupported CapCut version, missing dependency, timeout, and restart each
  return a visible recoverable state with a useful error code.
- Cancel/retry never edits the original template or reuses a failed clone.

### Live CapCut gate

- On the user's installed CapCut build, verify open-project targeting, template
  text/font rendering, 30× speed, duration, and music policy for both a shorter
  and longer recording.
- Export at configured resolution/FPS. Confirm the named MP4 and streams/duration
  with ffprobe, and verify an invalid file does not complete.
- Run a second job after the first; confirm UI serialization and that neither
  source draft nor saved template changed.

## Current result and remaining work

P4.1 is implemented and reviewable. The job API now keeps the generated project
in `draft_path`; manual output verification is available. The actual automation
profile for the installed CapCut UI is not verified, so automatic export is not
enabled and Phase 4 is not complete. The next concrete task is the P4.2 live UI
spike, followed by P4.3 only if controls can be targeted reliably.
