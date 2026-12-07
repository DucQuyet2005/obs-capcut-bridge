import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import { MappingEditor } from "./TemplatesPage";
import { suggestionHeadline } from "./SuggestionsPanel";
import { templateStatusClass, templateStatusLabels } from "./status";
import type { TemplateMapping } from "../../types/api";

const mapping: TemplateMapping = {
  main_video: { replace: true },
  variables: [
    {
      slot_id: null,
      kind: "counter",
      pattern: "Episode {n}",
      source: "auto_increment",
      keep_other_lines: true,
    },
  ],
  audio: [{ slot_id: null, policy: "trim" }],
  fit_to_template: { policy: "fail" },
  export: { resolution: "1920x1080", fps: 30, output_dir: null },
};

describe("template mapping editor", () => {
  it("renders validated fields and server validation errors", () => {
    const html = renderToStaticMarkup(
      <MappingEditor
        mapping={mapping}
        onSave={vi.fn()}
        error="invalid_mapping: Mapping contains invalid or unknown fields."
      />,
    );
    expect(html).toContain("Variable pattern");
    expect(html).toContain("Episode {n}");
    expect(html).toContain("Variable source");
    expect(html).toContain("Audio policy");
    expect(html).not.toContain("Day source");
    expect(html).toContain("Fit to template");
    expect(html).toContain("Export resolution");
    expect(html).toContain("Export fps");
    expect(html).toContain("Export folder is configured globally");
    expect(html).not.toContain("Output directory");
    expect(html).toContain('role="alert"');
    expect(html).toContain("invalid_mapping: Mapping contains invalid or unknown fields.");
  });
});

it("maps template states to readable badges", () => {
  expect(templateStatusLabels.ready).toBe("Ready");
  expect(templateStatusLabels.needs_mapping).toBe("Needs mapping");
  expect(templateStatusLabels.incompatible).toBe("Incompatible");
  expect(templateStatusLabels.missing_source).toBe("Missing source");
  expect(templateStatusLabels.needs_materialization).toBe("Needs materialization");
  expect(templateStatusClass("incompatible")).toContain("template-status-incompatible");
});

it("describes detected styles without implying anything was saved", () => {
  const base = {
    id: 1,
    status: "pending",
    draft_name: "Project A",
    draft_path: "C:/Drafts/Project A",
    matched_template_id: null,
    matched_template_name: null,
    similarity: null,
    cover_url: null,
    summary: {},
  } as const;
  expect(suggestionHeadline({ ...base, kind: "new_style", member_count: 74 })).toBe(
    "New editing style detected used by 74 projects",
  );
  expect(
    suggestionHeadline({
      ...base,
      kind: "new_version",
      member_count: 1,
      matched_template_name: "Lesson style",
      similarity: 0.857,
    }),
  ).toBe("Variant of “Lesson style” (86% similar)");
});
