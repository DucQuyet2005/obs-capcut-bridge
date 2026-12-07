# Default export folder — 2026-12-07

## Scope and acceptance

- One application-wide export folder, independent of template mapping.
- Settings and the OBS dock offer the same folder field, Browse and Save controls.
- Persist the absolute path in SQLite; survive restart and packaged upgrades.
- Empty/unreachable/non-directory/non-writable paths fail with a clear error.
- Choose an existing folder; do not create a mistyped folder silently.
- Start Editing checks write access and pins the full destination before cloning.
- Save MP4 files directly in this folder, named after the entered lesson title.
- If a name exists or is reserved by another job, append job ID/counter.
- Changing settings affects new jobs only. Idempotent replays preserve destinations.
- Ignore legacy template output_dir for new jobs; remove its editable UI field.
- Legacy queued jobs retain the old per-job destination fallback.
- No automatic editing on Stop Recording. CapCut remains the rendering engine.
- This feature does not resolve the documented CapCut automation blocker.

## Implementation

1. Contract: GET/PUT /settings/export, POST /system/pick-folder; saved requests.
2. SQLite application_settings migration; validate folder with a temporary write probe.
3. Pin candidate_path at Start Editing; worker uses that persisted destination.
4. Shared form in Settings and dock; loading, cancellation and inline feedback.
5. Tests for persistence, invalid folders, pinned jobs and filename collisions.
6. Run required checks, review standards/spec separately, commit and push.

## Verification

- Backend: Ruff passed; 115 tests passed, 1 optional live test skipped after the
  native picker repair.
- Frontend: 43 tests passed; format, lint, typecheck and production build passed.
- Edge headless interaction: save, reload, picker cancellation and rejected-save
  preservation passed against mocked API responses (1 browser test).
- Code review against fb8955b: Standards 0 outstanding, Spec 0 outstanding after
  fixing malformed-path handling and moving the native picker into integrations.
- OpenAPI syntax lint passed. The Postman folder-picker request passed (1/1),
  including a real Windows dialog cancellation. Separate collection governance lint
  remains blocked by the CLI's unreadable Private Cloud manifest. No cloud publish
  occurred.
- The packaged build previously called Tk directly in the FastAPI worker thread and
  hid the resulting exception behind the generic unavailable response. It now starts
  a hidden helper process so Tk owns that process's main thread.
- Packaged Windows smoke check opened the native `Select Folder` dialog, selected
  the current folder, and confirmed `POST /system/pick-folder` returned its path.
  Cancel was also checked. Actual CapCut export to the selected destination remains
  pending.
- Windows package built and the per-user installation was upgraded. The `.env`
  hash was preserved; installed GET /settings/export returned the effective folder
  and /dock returned HTTP 200 after restarting Bridge.

## Use

Open Settings or expand **Export folder settings** in the OBS dock. Browse to an
existing folder (or paste its absolute path), then press **Save folder**. New jobs
use it immediately, including after an application restart. No terminal command is
needed to change this setting. Packaged installations need the updated application.

## Native picker repair — 2026-12-07

The packaged app previously created its Tk dialog directly inside the API's
`asyncio.to_thread` worker. The resulting Tk error was hidden behind the generic
“Folder picker is unavailable” message. Packaged mode now re-launches the app as a
hidden `--native-picker` helper; the dialog runs on the helper's main thread and
returns the selected path to the API. The API response shape is unchanged.

Verification: backend suite **115 passed, 1 skipped**; Ruff passed. A packaged
Windows smoke check opened the dialog, selected a folder, and received a path from
the live API; cancellation closed the helper cleanly. Actual CapCut export to the
selected destination remains to be accepted separately.
