import { QueryClient, QueryClientProvider, useQuery } from "@tanstack/react-query";
import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, expect, it, vi } from "vitest";
import { ExportFolderSettings } from "./ExportFolderSettings";

vi.mock("@tanstack/react-query", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@tanstack/react-query")>();
  return { ...actual, useQuery: vi.fn() };
});

beforeEach(() => vi.resetAllMocks());

function render() {
  return renderToStaticMarkup(
    <QueryClientProvider client={new QueryClient()}>
      <ExportFolderSettings />
    </QueryClientProvider>,
  );
}

it("shows the persisted folder with accessible controls and global scope", () => {
  vi.mocked(useQuery).mockReturnValue({
    isPending: false,
    isError: false,
    data: { output_dir: "D:/English videos" },
  } as ReturnType<typeof useQuery>);
  const html = render();
  expect(html).toContain("D:/English videos");
  expect(html).toContain("Browse");
  expect(html).toContain("Save folder");
  expect(html).toContain("any template");
  expect(html).toContain('aria-describedby="export-folder-help"');
});

it("shows a retry action when settings cannot load", () => {
  vi.mocked(useQuery).mockReturnValue({
    isPending: false,
    isError: true,
    error: new Error("Server unavailable"),
  } as ReturnType<typeof useQuery>);
  const html = render();
  expect(html).toContain('role="alert"');
  expect(html).toContain("Server unavailable");
  expect(html).toContain("Retry");
  expect(html).not.toContain("Save folder");
});
