import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import { MappingEditor } from "./TemplatesPage";
import { templateStatusClass, templateStatusLabels } from "./status";
import type { TemplateMapping } from "../../types/api";

const mapping: TemplateMapping = {
  main_video: { replace: true },
  title: { pattern: "Day {day}", day_source: "auto_increment", keep_other_lines: true },
  background_music: { policy: "trim" },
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
    expect(html).toContain("Title pattern");
    expect(html).toContain("Day source");
    expect(html).toContain("Background music policy");
    expect(html).toContain("Fit to template");
    expect(html).toContain("Export resolution");
    expect(html).toContain("Export fps");
    expect(html).toContain("Output directory");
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
