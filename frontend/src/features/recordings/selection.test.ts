import { describe, expect, it } from "vitest";
import type { RecordingSummary } from "../../types/api";
import { resolveSelectedRecordingId } from "./selection";

const recording = (id: number): RecordingSummary => ({
  id,
  path: `C:/videos/${id}.mkv`,
  file_name: `${id}.mkv`,
  source: "obs_event",
  status: "READY",
  size_bytes: 100,
  duration_ms: null,
  width: null,
  height: null,
  fps: null,
  probe_state: "unavailable",
  probe_error: null,
  recorded_at: "2026-11-29T00:00:00Z",
  discovered_at: "2026-11-29T00:00:00Z",
  created_at: "2026-11-29T00:00:00Z",
  updated_at: "2026-11-29T00:00:00Z",
});

describe("selected recording fallback", () => {
  it("keeps a stored recording if it is still present", () => {
    expect(resolveSelectedRecordingId([recording(3), recording(2)], "2")).toBe(2);
  });

  it("falls back to the newest recording when the saved id vanished", () => {
    expect(resolveSelectedRecordingId([recording(3), recording(2)], "1")).toBe(3);
    expect(resolveSelectedRecordingId([recording(3)], null)).toBe(3);
    expect(resolveSelectedRecordingId([], "1")).toBeNull();
  });
});
