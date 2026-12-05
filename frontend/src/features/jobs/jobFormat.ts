import type { JobStatus } from "../../types/api";

export const jobStatusLabels: Record<JobStatus, string> = {
  QUEUED: "Queued",
  VALIDATING: "Preparing",
  CLONING_TEMPLATE: "Cloning template",
  REPLACING_MEDIA: "Replacing media",
  UPDATING_TIMELINE: "Building timeline",
  OPENING_CAPCUT: "Opening CapCut",
  EDITING: "Editing",
  EXPORTING: "Exporting",
  VERIFYING_OUTPUT: "Verifying export",
  WAITING_FOR_USER: "Needs your attention",
  COMPLETED: "Completed",
  FAILED: "Failed",
  CANCELLED: "Cancelled",
};

export const jobStatuses = Object.keys(jobStatusLabels) as JobStatus[];

export function isActiveJob(status: JobStatus): boolean {
  return !["COMPLETED", "FAILED", "CANCELLED", "WAITING_FOR_USER"].includes(status);
}

export function formatDate(value: string): string {
  return new Intl.DateTimeFormat(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(new Date(value));
}

export function formatBytes(value: number | null): string {
  if (value === null) return "File missing";
  if (value < 1024 * 1024) return `${(value / 1024).toFixed(0)} KB`;
  return `${(value / (1024 * 1024)).toFixed(1)} MB`;
}

export function lessonLabel(values: Record<string, string>): string | null {
  return (
    Object.values(values)
      .find((value) => value.trim())
      ?.split("\n", 1)[0] ?? null
  );
}
