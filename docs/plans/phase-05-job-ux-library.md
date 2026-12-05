# Phase 5 — Job UX and Export Library

- **Status:** implementation complete; acceptance is pending automated tests and
  manual Windows checks. The Phase 4 implementation is committed as `06cfc84`,
  but its automated and live CapCut checks remain outstanding. Phase 5 builds on
  the persisted job/output records and does not claim Phase 4 is accepted.
- **Goal:** give the user one reliable place to understand past and active edits,
  recover jobs, and open verified local artifacts.
- **Scope:** job history and filters, progress/errors/actions, verified exports,
  safe Windows open actions, overview metrics, and in-app update notices.
- **Source of truth:** [Roadmap](../ROADMAP.md), [requirements](../REQUIREMENTS.md),
  [Phase 4](phase-04-capcut-ui-export.md), and the API contract in
  [template-workflow.openapi.yaml](../../postman/specs/template-workflow.openapi.yaml).

## User flow

1. The overview shows global job counts and the newest jobs, with links to history
   and verified exports. The existing Edit Video route gives access to the same
   recording/template form used by the OBS dock.
2. Job history supports status filtering and bounded pagination. Each row/card
   shows the pinned lesson/recording/template, progress, timestamps, and a useful
   state/error message.
3. A user can cancel a queued or waiting job, retry a failed/cancelled job, and
   open a known recording, generated draft folder, verified export, or containing
   folder. Phase 4 continues to own opening/exporting a CapCut project itself.
4. Exports contains only `COMPLETED` jobs with a verified `output_path`. A file
   deleted outside the app remains visible as missing and cannot be opened.
5. In-app, screen-reader-announced notices report job completion or a state that
   needs user action. No OS notification permission or background notification
   service is introduced.

## API contract (write before implementation)

- `GET /jobs?status=&limit=25&offset=0`: newest-first paginated history, optional
  `JobStatus` filter, total matching count, global counts by status, and safe list
  fields needed by the UI. `limit` is 1–100; `offset` is non-negative.
- `GET /exports?limit=25&offset=0`: paginated verified outputs only, newest first,
  including job id, display text, path, file name, availability and size.
- `POST /jobs/{jobId}/open` with a closed target enum: `source`, `source_folder`,
  `draft_folder`, `output`, or `output_folder`. The server resolves paths only
  from the selected job row; callers never submit an arbitrary filesystem path.
  Open actions report unsupported platform, missing artifact, and shell failure
  explicitly. They do not create, delete, move, or edit files.
- Existing job creation, verification, cancellation, and retry semantics stay
  unchanged. Update OpenAPI and saved Postman requests/assertions before API code.

## Implementation slices

### P5.1 — Contract and bounded query services

- Add paginated/filterable job and export response schemas.
- Build newest-first job summaries from persisted pinned inputs and DB records;
  cap page size and return exact counts.
- Return only verified exports, checking current file availability without
  promoting a missing file back to success.
- Add a job-scoped open operation using allowlisted targets and the Windows shell.
- Add service/API tests for filtering, pagination, output-only exports, missing
  files, path allowlisting, unsupported platforms, and failed shell launches.
- Update OpenAPI, collection requests, examples, and assertions first.

### P5.2 — Job history

- Replace the placeholder `/jobs` page with responsive job cards, status filter,
  pagination, progress, timestamps, pinned text, and details/errors.
- Provide contextual cancel/retry/open actions; refresh cached history after each
  mutation and show recoverable API errors next to the action.
- Poll only while the visible filtered history contains non-terminal jobs.
- Announce newly completed/attention-required transitions through an accessible
  in-app live region.

### P5.3 — Export library and overview

- Replace `/exports` placeholder with verified output list, missing-file state,
  created date, lesson label, size, and open/open-folder actions.
- Replace dashboard placeholder with accurate global counts, newest jobs, and
  clear links to continue work.
- Connect the existing Edit Video route to the reusable dock editor form so the
  overview CTA is a working entry point outside OBS.
- Add empty, loading, error, and stale-file states; preserve keyboard focus and
  avoid horizontal overflow at dock/mobile widths.

## Safety and product decisions

- `output_path` is the sole source for the official export library; candidate MP4s
  remain unverified and never appear as exports.
- Open operations accept only job id + target. No arbitrary path-opening endpoint.
- Opened draft target means the generated project folder in Explorer. It does not
  claim to launch a CapCut project; Phase 4 owns CapCut UI automation.
- Retry always uses the existing pinned-input retry service and creates a fresh
  job/draft. No history row can mutate the saved template or source recording.
- This phase does not add job deletion, export deletion, native OS notifications,
  or a new database table.

## Implementation status (2026-12-05)

- [x] P5.1 contract, bounded job/export queries, allowlisted artifact opening, and Postman requests implemented.
- [x] P5.2 job history UI with status filters, pagination, progress polling, cancel/retry, artifact actions, and in-app state notices implemented.
- [x] P5.3 verified export library, overview metrics/recent jobs, and Edit Video entry point implemented.
- [x] Backend Ruff, frontend format/lint/typecheck/build, OpenAPI syntax lint, Postman collection lint, and `git diff --check` passed.
- [ ] Automated backend and frontend tests not run; manual Windows shell/open flow not verified. Phase 5 is not accepted until these checks pass.

## Acceptance and test plan

- [ ] Jobs list shows all states and exact filtered/paginated counts.
- [ ] Progress stops polling once every visible job is terminal.
- [ ] Cancel/retry actions obey existing state rules and update history.
- [ ] Completion/attention notices are visible and announced accessibly.
- [ ] Exports lists only verified outputs; missing output is clearly unavailable.
- [ ] Open actions use only paths read from the selected job and fail clearly when
  a path is missing or the host cannot open it.
- [ ] API service/route tests and frontend component/API tests pass.
- [ ] Frontend format, lint, typecheck, build and Postman/OpenAPI lint pass.
- [ ] Manual Windows test opens source, draft folder, export, and export folder;
  verify no unrelated path is opened.
- [ ] At least one completed job and one failed/waiting job are reviewed through
  history, retry/cancel, and export flows.

Tests are added with the implementation but are not run in this pass. Record their
results and the Windows live checks before accepting Phase 5.
