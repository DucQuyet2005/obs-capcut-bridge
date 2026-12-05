import { describe, expect, it } from "vitest";
import { formatBytes, isActiveJob, jobStatusLabels, lessonLabel } from "./jobFormat";

describe("job display helpers", () => {
  it("distinguishes active work from terminal and attention states", () => {
    expect(isActiveJob("EXPORTING")).toBe(true);
    expect(isActiveJob("WAITING_FOR_USER")).toBe(false);
    expect(isActiveJob("COMPLETED")).toBe(false);
    expect(jobStatusLabels.FAILED).toBe("Failed");
  });

  it("formats pinned lesson text and export size without inventing values", () => {
    expect(lessonLabel({ title: "Day 464\nListening practice" })).toBe("Day 464");
    expect(lessonLabel({ title: "  " })).toBeNull();
    expect(formatBytes(1_572_864)).toBe("1.5 MB");
    expect(formatBytes(null)).toBe("File missing");
  });
});
