import { afterEach, describe, expect, it, vi } from "vitest";
import type { RecordingSummary } from "../../types/api";
import {
  LAST_SEEN_OBS_RECORDING_ID_KEY,
  isNewStoppedRecordingEvent,
  readLastSeenObsRecordingId,
  readSelectedRecordingId,
  resolveRecordingSelection,
  SELECTED_RECORDING_KEY,
  storeLastSeenObsRecordingId,
  storeSelectedRecordingId,
} from "./selection";

const recording = (
  id: number,
  source: RecordingSummary["source"] = "obs_event",
  recordedAt = `2026-11-29T00:00:${String(id).padStart(2, "0")}Z`,
): RecordingSummary => ({
  id,
  path: `C:/videos/${id}.mkv`,
  file_name: `${id}.mkv`,
  source,
  status: "READY",
  size_bytes: 100,
  duration_ms: null,
  width: null,
  height: null,
  fps: null,
  probe_state: "unavailable",
  probe_error: null,
  recorded_at: recordedAt,
  discovered_at: "2026-11-29T00:00:00Z",
  created_at: "2026-11-29T00:00:00Z",
  updated_at: "2026-11-29T00:00:00Z",
});

afterEach(() => vi.unstubAllGlobals());

describe("recording selection", () => {
  it("auto-selects the newest recording after a new OBS stop even when the stored watermark is current", () => {
    const records = [recording(11), recording(10), recording(8, "folder_scan")];
    expect(resolveRecordingSelection(records, "8", 11, true).selectedId).toBe(11);
  });

  it("detects only a changed OBS event that reports recording stopped", () => {
    expect(isNewStoppedRecordingEvent("event-2", "event-1", false)).toBe(true);
    expect(isNewStoppedRecordingEvent("event-2", "event-1", true)).toBe(false);
    expect(isNewStoppedRecordingEvent("event-1", "event-1", false)).toBe(false);
    expect(isNewStoppedRecordingEvent("event-2", undefined, false)).toBe(false);
  });

  it("selects the newest on first load and baselines existing OBS ids", () => {
    expect(resolveRecordingSelection([recording(6), recording(4)], null, null)).toEqual({
      selectedId: 6,
      lastSeenObsId: 6,
    });
  });

  it("selects a newly arrived OBS event with an id above the last seen id", () => {
    expect(resolveRecordingSelection([recording(8), recording(7)], "4", 7)).toEqual({
      selectedId: 8,
      lastSeenObsId: 8,
    });
  });

  it("keeps a manual selection until a newer OBS event arrives", () => {
    const recordings = [recording(8), recording(6), recording(3)];
    expect(resolveRecordingSelection(recordings, "3", 8).selectedId).toBe(3);
    expect(resolveRecordingSelection([recording(9), ...recordings], "3", 8).selectedId).toBe(9);
  });

  it("falls back to the newest recording when the stored id vanished", () => {
    expect(resolveRecordingSelection([recording(5), recording(3)], "1", 5).selectedId).toBe(5);
  });

  it.each([
    ["older", recording(10, "folder_scan", "2026-11-28T00:00:00Z")],
    ["newer", recording(11, "folder_scan", "2026-11-30T00:00:00Z")],
  ] as const)("does not let a %s folder scan change a manual selection", (_, scanAdded) => {
    const result = resolveRecordingSelection([scanAdded, recording(8), recording(3)], "3", 8);
    expect(result.selectedId).toBe(3);
    expect(result.lastSeenObsId).toBe(8);
  });

  it("orders the initial fallback by recorded_at instead of list position", () => {
    const older = recording(7, "folder_scan", "2026-11-28T00:00:00Z");
    const newer = recording(2, "manual", "2026-11-30T00:00:00Z");
    expect(resolveRecordingSelection([older, newer], null, null).selectedId).toBe(2);
  });

  it("safely reads and writes both localStorage keys when storage is unavailable", () => {
    const throwingStorage = {
      getItem: () => {
        throw new Error("storage blocked");
      },
      setItem: () => {
        throw new Error("storage blocked");
      },
    };
    vi.stubGlobal("window", { localStorage: throwingStorage });
    expect(readSelectedRecordingId()).toBeNull();
    expect(readLastSeenObsRecordingId()).toBeNull();
    expect(() => storeSelectedRecordingId(5)).not.toThrow();
    expect(() => storeLastSeenObsRecordingId(8)).not.toThrow();
  });

  it("persists the selected id and last seen OBS id under separate keys", () => {
    const values = new Map<string, string>();
    vi.stubGlobal("window", {
      localStorage: {
        getItem: (key: string) => values.get(key) ?? null,
        setItem: (key: string, value: string) => values.set(key, value),
      },
    });
    storeSelectedRecordingId(4);
    storeLastSeenObsRecordingId(9);
    expect(values.get(SELECTED_RECORDING_KEY)).toBe("4");
    expect(values.get(LAST_SEEN_OBS_RECORDING_ID_KEY)).toBe("9");
  });
});

describe("legacy stored selection", () => {
  it("ignores a stored id with no last-seen marker and selects the newest recording", () => {
    const list = [recording(6), recording(5), recording(4, "folder_scan")];
    const result = resolveRecordingSelection(list, "4", null);
    expect(result.selectedId).toBe(6);
    expect(result.lastSeenObsId).toBe(6);
    // Once the marker exists, a manual choice of the older recording is respected.
    expect(resolveRecordingSelection(list, "4", result.lastSeenObsId).selectedId).toBe(4);
  });
});
