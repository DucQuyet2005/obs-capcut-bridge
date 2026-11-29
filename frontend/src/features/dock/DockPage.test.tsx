import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import { DockPage, ObsStatusPanel, StartEditingButton } from "./DockPage";
import type { ObsStatus } from "../../types/api";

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

it("renders Start Editing disabled with no click handler or API request", () => {
  const fetchMock = vi.fn();
  vi.stubGlobal("fetch", fetchMock);
  const button = StartEditingButton();
  expect(button.props.disabled).toBe(true);
  expect(button.props.onClick).toBeUndefined();
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const html = renderToStaticMarkup(
    <QueryClientProvider client={client}>
      <DockPage />
    </QueryClientProvider>,
  );
  expect(html).toContain('disabled=""');
  expect(html).toContain("Start Editing");
  expect(fetchMock).not.toHaveBeenCalled();
  vi.unstubAllGlobals();
  client.clear();
});
