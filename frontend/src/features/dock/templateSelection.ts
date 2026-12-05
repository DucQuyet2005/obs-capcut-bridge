import type { TemplateSummary } from "../../types/api";

export const SELECTED_TEMPLATE_KEY = "occb.selectedTemplateId";

export function selectableTemplates(templates: TemplateSummary[]): TemplateSummary[] {
  return templates.filter(
    (template) =>
      template.kind === "captured_template" &&
      template.status !== "incompatible" &&
      template.status !== "missing_source",
  );
}

export function resolveSelectedTemplateId(
  templates: TemplateSummary[],
  storedId: string | null,
): string | null {
  const selectable = selectableTemplates(templates);
  if (!selectable.length) return null;
  if (storedId && selectable.some((template) => template.id === storedId)) return storedId;
  const preferred = selectable.find((template) => template.is_default);
  if (preferred) return preferred.id;
  const lastUsed = selectable
    .filter((template) => template.last_used_at)
    .sort((a, b) => (b.last_used_at ?? "").localeCompare(a.last_used_at ?? ""))[0];
  return (
    lastUsed?.id ??
    selectable.find((template) => template.status === "ready")?.id ??
    selectable[0].id
  );
}

export function readSelectedTemplateId(): string | null {
  try {
    return window.localStorage.getItem(SELECTED_TEMPLATE_KEY);
  } catch {
    return null;
  }
}

export function storeSelectedTemplateId(id: string): void {
  try {
    window.localStorage.setItem(SELECTED_TEMPLATE_KEY, id);
  } catch {
    // The picker remains usable when browser storage is unavailable.
  }
}
