import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { ObsStatusPanel } from "./DockPage";
import type { ObsStatus } from "../../types/api";
import type { TemplateSummary } from "../../types/api";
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
  kind: "draft_project",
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
    template({ id: "old", last_used_at: "2026-01-01" }),
    template({ id: "used", last_used_at: "2026-02-01" }),
    template({ id: "bad", status: "incompatible" }),
  ];
  expect(resolveSelectedTemplateId(items, "old")).toBe("old");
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
  expect(empty).toContain("Import a CapCut project in Templates");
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

it("prefers the default ready template when nothing valid is stored", () => {
  const list = [
    template({ id: "a", last_used_at: "2026-11-01T00:00:00Z" }),
    template({ id: "b", is_default: true }),
    template({ id: "c", is_default: true, status: "incompatible" }),
  ];
  expect(resolveSelectedTemplateId(list, null)).toBe("b");
  expect(resolveSelectedTemplateId(list, "a")).toBe("a");
});
