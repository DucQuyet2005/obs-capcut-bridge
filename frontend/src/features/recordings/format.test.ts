import { describe, expect, it } from "vitest";
import { formatDateTime, formatDuration, formatSize } from "./format";

describe("recording formatters", () => {
  it("formats durations as mm:ss or hh:mm:ss", () => {
    expect(formatDuration(0)).toBe("00:00");
    expect(formatDuration(65_000)).toBe("01:05");
    expect(formatDuration(3_661_000)).toBe("1:01:01");
    expect(formatDuration(null)).toBe("—");
  });

  it("formats sizes as MB or GB", () => {
    expect(formatSize(1024 ** 2)).toBe("1.0 MB");
    expect(formatSize(2 * 1024 ** 3)).toBe("2.00 GB");
  });

  it("formats timezone-aware timestamps in the browser's local timezone", () => {
    const value = "2026-11-29T12:52:15+00:00";
    expect(formatDateTime(value)).toBe(new Date(value).toLocaleString());
  });
});
