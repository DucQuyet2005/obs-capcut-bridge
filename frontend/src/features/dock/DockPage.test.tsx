import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { ObsStatusPanel } from "./DockPage";
import type { ObsStatus } from "../../types/api";
import type { RecordingSummary, TemplateDetail, TemplateSummary } from "../../types/api";
import { TemplatePicker } from "./DockPage";
import { resolveSelectedTemplateId } from "./templateSelection";

const baseStatus: ObsStatus = {
  connected: false,
  configured: false,
  host: "127.0.0.1",
  port: 4455,
  message: "OBS WebSocket is unreachable.",
  state: "disabled_or_unreachable",
  recording_active: false,
  last_event_at: null,
  last_error: null,
};

describe("OBS status panel", () => {
  it.each([
    ["dependency_missing", "Run scripts/setup.ps1"],
    ["disabled_or_unreachable", "Tools &gt; WebSocket Server Settings"],
    ["auth_failed", "Check OCCB_OBS_PASSWORD in .env"],
    ["connected", "ready to receive recording events"],
    ["disabled", "Enable OBS integration"],
  ] as const)("shows the %s state and its hint", (state, hint) => {
    const status = {
      ...baseStatus,
      state,
      connected: state === "connected",
      message: `Message for ${state}`,
      recording_active: state === "connected",
    } satisfies ObsStatus;
    const html = renderToStaticMarkup(<ObsStatusPanel status={status} />);
    expect(html).toContain(`Message for ${state}`);
    expect(html).toContain(hint);
    expect(html).toContain(state === "connected" ? "Recording" : "Reconnect");
  });
});

const template = (overrides: Partial<TemplateSummary>): TemplateSummary => ({
  id: "one",
  name: "Day 500",
  kind: "captured_template",
  status: "ready",
  follow_latest: false,
  source_path: "C:/Drafts/Day 500",
  cover_url: "/api/v1/templates/one/cover",
  version: 1,
  warnings: [],
  analysis_summary: {},
  is_default: false,
  fingerprint: null,
  last_used_at: null,
  ...overrides,
});

it("resolves a stored selection and falls back to last-used then first ready", () => {
  const items = [
    template({ id: "raw", kind: "draft_project", is_default: true }),
    template({ id: "old", last_used_at: "2026-01-01" }),
    template({ id: "used", last_used_at: "2026-02-01" }),
    template({ id: "bad", status: "incompatible" }),
  ];
  expect(resolveSelectedTemplateId(items, "old")).toBe("old");
  expect(resolveSelectedTemplateId(items, "raw")).toBe("used");
  expect(resolveSelectedTemplateId(items, "removed")).toBe("used");
  expect(
    resolveSelectedTemplateId(
      [template({ id: "needs", status: "needs_mapping" }), template({ id: "ready" })],
      null,
    ),
  ).toBe("ready");
  expect(
    resolveSelectedTemplateId(
      [template({ status: "incompatible" }), template({ id: "missing", status: "missing_source" })],
      null,
    ),
  ).toBeNull();
});

it("shows the empty picker hint and excludes incompatible entries", () => {
  const empty = renderToStaticMarkup(
    <QueryClientProvider client={new QueryClient()}>
      <TemplatePicker templates={[]} />
    </QueryClientProvider>,
  );
  expect(empty).toContain("Save a CapCut project as a reusable template");
  const ready = renderToStaticMarkup(
    <QueryClientProvider client={new QueryClient()}>
      <TemplatePicker
        templates={[template({}), template({ id: "bad", name: "Broken", status: "incompatible" })]}
      />
    </QueryClientProvider>,
  );
  expect(ready).toContain("Day 500");
  expect(ready).not.toContain("Broken");
  expect(ready).toContain("Ready");
});

it("hides raw projects and keeps a captured template available during materialization", () => {
  const items = [
    template({ id: "raw", name: "Day 463", kind: "draft_project", status: "ready" }),
    template({
      id: "captured",
      name: "Template english",
      status: "needs_materialization",
      is_default: true,
    }),
  ];
  expect(resolveSelectedTemplateId(items, "raw")).toBe("captured");
  const html = renderToStaticMarkup(
    <QueryClientProvider client={new QueryClient()}>
      <TemplatePicker templates={items} selectedRecordingId={4} />
    </QueryClientProvider>,
  );
  expect(html).toContain("Template english");
  expect(html).not.toContain("Day 463");
});

it("prefers the default ready template when nothing valid is stored", () => {
  const list = [
    template({ id: "a", last_used_at: "2026-11-01T00:00:00Z" }),
    template({ id: "b", is_default: true }),
    template({ id: "c", is_default: true, status: "incompatible" }),
  ];
  expect(resolveSelectedTemplateId(list, null)).toBe("b");
  expect(resolveSelectedTemplateId(list, "a")).toBe("a");
});

it("prefers the default captured template even when it needs materialization", () => {
  const list = [
    template({ id: "first", status: "ready" }),
    template({ id: "default", status: "needs_materialization", is_default: true }),
  ];
  expect(resolveSelectedTemplateId(list, null)).toBe("default");
});

it("uses the recording selected in the dock edit form without falling back to another video", () => {
  const client = new QueryClient();
  const chosenTemplate = template({ id: "captured", status: "needs_materialization" });
  const detail: TemplateDetail = {
    ...chosenTemplate,
    analysis: { slots: [], warnings: [] },
    mapping: {
      main_video: { replace: true },
      variables: [],
      audio: [],
      fit_to_template: { policy: "trim" },
      export: { resolution: "1920x1080", fps: 30, output_dir: null },
    },
    versions: [],
  };
  const recording = (id: number): RecordingSummary => ({
    id,
    path: `C:/videos/${id}.mkv`,
    file_name: `${id}.mkv`,
    source: "obs_event",
    status: "READY",
    size_bytes: 100,
    duration_ms: 1000,
    width: 1920,
    height: 1080,
    fps: 60,
    probe_state: "ok",
    probe_error: null,
    recorded_at: "2026-12-06T00:00:00Z",
    discovered_at: "2026-12-06T00:00:00Z",
    created_at: "2026-12-06T00:00:00Z",
    updated_at: "2026-12-06T00:00:00Z",
  });
  client.setQueryData(["recordings"], { status: "ready", items: [recording(4), recording(3)] });
  client.setQueryData(["templates", "captured"], detail);
  const renderPicker = (selectedRecordingId: number) =>
    renderToStaticMarkup(
      <QueryClientProvider client={client}>
        <TemplatePicker templates={[chosenTemplate]} selectedRecordingId={selectedRecordingId} />
      </QueryClientProvider>,
    );
  const selected = renderPicker(3);
  expect(selected).toContain('<option value="3" selected="">3.mkv</option>');
  expect(selected).toContain("Start Editing");
  const missing = renderPicker(99);
  expect(missing).toContain("The selected recording is not ready for editing.");
  expect(missing).toContain('disabled=""');
  client.clear();
});
