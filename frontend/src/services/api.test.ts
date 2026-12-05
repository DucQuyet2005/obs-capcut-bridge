import { afterEach, describe, expect, it, vi } from "vitest";
import {
  discoverTemplates,
  cancelJob,
  getHealth,
  getJob,
  getJobs,
  getExports,
  getTemplates,
  importTemplate,
  retryJob,
  resolveApiBaseUrl,
  openJobArtifact,
  updateTemplateMapping,
  verifyJobOutput,
} from "./api";

describe("API base URL", () => {
  it("uses FastAPI same-origin paths outside the Vite dev port", () => {
    expect(resolveApiBaseUrl(undefined, "8765")).toBe("/api/v1");
    expect(resolveApiBaseUrl(undefined, "")).toBe("/api/v1");
  });

  it("uses the local API origin on Vite's development port and honors overrides", () => {
    expect(resolveApiBaseUrl(undefined, "5173")).toBe("http://127.0.0.1:8765/api/v1");
    expect(resolveApiBaseUrl("http://localhost:9999/api/v1/", "8765")).toBe(
      "http://localhost:9999/api/v1",
    );
  });
});

describe("API errors", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("exposes the server code and detail", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(JSON.stringify({ code: "invalid_video", detail: "Not a video file." }), {
          status: 422,
          headers: { "Content-Type": "application/json" },
        }),
      ),
    );
    await expect(getHealth()).rejects.toMatchObject({
      code: "invalid_video",
      detail: "Not a video file.",
      message: "Not a video file.",
    });
  });
});

describe("template API client", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("uses the relative API base for template endpoints and posts the expected body", async () => {
    const fetchMock = vi
      .fn()
      .mockImplementation(() =>
        Promise.resolve(
          new Response(JSON.stringify({ status: "ready", items: [] }), { status: 200 }),
        ),
      );
    vi.stubGlobal("fetch", fetchMock);
    await getTemplates();
    expect(fetchMock.mock.calls[0][0]).toBe("/api/v1/templates");
    await discoverTemplates();
    expect(fetchMock.mock.calls[1][0]).toBe("/api/v1/templates/discover");
    expect(fetchMock.mock.calls[1][1]).toMatchObject({ method: "POST" });
    await importTemplate("C:/Draft", undefined, true);
    expect(JSON.parse(fetchMock.mock.calls[2][1].body as string)).toEqual({
      draft_path: "C:/Draft",
      name: null,
      follow_latest: true,
    });
  });

  it("surfaces server mapping validation code and detail", async () => {
    vi.stubGlobal(
      "fetch",
      vi
        .fn()
        .mockResolvedValue(
          new Response(
            JSON.stringify({ code: "invalid_mapping", detail: "Mapping contains invalid fields." }),
            { status: 422 },
          ),
        ),
    );
    await expect(updateTemplateMapping("abc", {} as never)).rejects.toMatchObject({
      code: "invalid_mapping",
      detail: "Mapping contains invalid fields.",
    });
  });
});

describe("job API client", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("uses the job lifecycle endpoints and sends a fresh retry key", async () => {
    const fetchMock = vi
      .fn()
      .mockImplementation(() =>
        Promise.resolve(
          new Response(JSON.stringify({ id: 9, status: "WAITING_FOR_USER" }), { status: 200 }),
        ),
      );
    vi.stubGlobal("fetch", fetchMock);

    await getJob(9);
    expect(fetchMock.mock.calls[0][0]).toBe("/api/v1/jobs/9");
    await verifyJobOutput(9, "C:/Exports/lesson.mp4");
    expect(fetchMock.mock.calls[1][0]).toBe("/api/v1/jobs/9/verify-output");
    expect(JSON.parse(fetchMock.mock.calls[1][1].body as string)).toEqual({
      output_path: "C:/Exports/lesson.mp4",
    });
    await cancelJob(9);
    expect(fetchMock.mock.calls[2][0]).toBe("/api/v1/jobs/9/cancel");
    await retryJob(9);
    expect(fetchMock.mock.calls[3][0]).toBe("/api/v1/jobs/9/retry");
    expect(fetchMock.mock.calls[3][1]).toMatchObject({
      headers: { "Idempotency-Key": expect.stringMatching(/^[0-9a-f-]{36}$/i) },
    });
  });

  it("requests filtered history and verified exports, and opens only a named job target", async () => {
    const fetchMock = vi
      .fn()
      .mockImplementation(() =>
        Promise.resolve(
          new Response(JSON.stringify({ status: "ready", items: [], total: 0 }), { status: 200 }),
        ),
      );
    vi.stubGlobal("fetch", fetchMock);

    await getJobs({ status: "COMPLETED", limit: 10, offset: 20 });
    expect(fetchMock.mock.calls[0][0]).toBe("/api/v1/jobs?status=COMPLETED&limit=10&offset=20");
    await getExports({ limit: 10, offset: 20 });
    expect(fetchMock.mock.calls[1][0]).toBe("/api/v1/exports?limit=10&offset=20");
    await openJobArtifact(9, "draft_folder");
    expect(fetchMock.mock.calls[2][0]).toBe("/api/v1/jobs/9/open");
    expect(JSON.parse(fetchMock.mock.calls[2][1].body as string)).toEqual({
      target: "draft_folder",
    });
  });
});
