import type { TemplateStatus } from "../../types/api";

export const templateStatusLabels: Record<TemplateStatus, string> = {
  ready: "Ready",
  needs_mapping: "Needs mapping",
  incompatible: "Incompatible",
  missing_source: "Missing source",
  needs_materialization: "Needs materialization",
};

export function templateStatusClass(status: TemplateStatus): string {
  return `badge template-status template-status-${status}`;
}
