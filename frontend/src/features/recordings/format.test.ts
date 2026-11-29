import { describe, expect, it } from "vitest";
import { formatDuration, formatSize } from "./format";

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
});
