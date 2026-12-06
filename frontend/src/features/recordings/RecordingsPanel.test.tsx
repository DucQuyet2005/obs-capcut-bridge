import { QueryClient, QueryClientProvider, useQuery } from "@tanstack/react-query";
import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { RecordingSummary } from "../../types/api";
import { RecordingsPanel } from "./RecordingsPanel";

vi.mock("@tanstack/react-query", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@tanstack/react-query")>();
  return { ...actual, useQuery: vi.fn() };
});

vi.mock("../../services/api", () => ({
  addRecording: vi.fn(),
  getRecordings: vi.fn(),
  pickVideo: vi.fn(),
  scanRecordings: vi.fn(),
}));

const recording = (id: number, source: RecordingSummary["source"]): RecordingSummary => ({
  id,
  path: `C:/videos/${id}.mkv`,
  file_name: `${id}.mkv`,
  source,
  status: "READY",
  size_bytes: 1,
  duration_ms: null,
  width: null,
  height: null,
  fps: null,
  probe_state: "unavailable",
  probe_error: null,
  recorded_at: `2026-11-29T00:00:${String(id).padStart(2, "0")}Z`,
  discovered_at: "2026-11-29T00:00:00Z",
  created_at: "2026-11-29T00:00:00Z",
  updated_at: "2026-11-29T00:00:00Z",
});

function renderPanel(
  items: RecordingSummary[],
  forceLatestRecordingEvent: string | null = null,
): string {
  vi.mocked(useQuery).mockReturnValue({
    data: { status: "ready", items },
    isPending: false,
    isError: false,
    isSuccess: true,
  } as ReturnType<typeof useQuery>);
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const html = renderToStaticMarkup(
    <QueryClientProvider client={client}>
      <RecordingsPanel
        pollInterval={3000}
        compact
        forceLatestRecordingEvent={forceLatestRecordingEvent}
      />
    </QueryClientProvider>,
  );
  client.clear();
  return html;
}

describe("dock recording selection", () => {
  beforeEach(() => {
    const storage = new Map<string, string>([
      ["occb.selectedRecordingId", "8"],
      ["occb.lastSeenObsRecordingId", "10"],
    ]);
    vi.stubGlobal("window", {
      localStorage: {
        getItem: (key: string) => storage.get(key) ?? null,
        setItem: (key: string, value: string) => storage.set(key, value),
      },
    });
  });

  it("selects the newly listed OBS recording after polling updates the list", () => {
    const oldList = [recording(10, "obs_event"), recording(8, "folder_scan")];
    const withNewRecording = [recording(11, "obs_event"), ...oldList];
    const oldHtml = renderPanel(oldList);
    expect(oldHtml).toContain(
      'class="recording-choice selected" aria-pressed="true"><span class="recording-choice-name">8.mkv',
    );
    expect(oldHtml).toContain("Selected recording");

    const html = renderPanel(withNewRecording);
    expect(html).toContain(
      'class="recording-choice selected" aria-pressed="true"><span class="recording-choice-name">11.mkv',
    );
    expect(html).toContain("11.mkv");
    expect(html).toContain("OBS Event");
    expect(html).toContain("Latest recording");
  });

  it("picks the latest recording when the dock receives a new stopped OBS event", () => {
    const html = renderPanel(
      [recording(11, "obs_event"), recording(10, "obs_event"), recording(8, "folder_scan")],
      "2026-12-06T04:54:58Z",
    );
    expect(html).toContain(
      'class="recording-choice selected" aria-pressed="true"><span class="recording-choice-name">11.mkv',
    );
    expect(html).toContain("Latest recording");
  });
});
