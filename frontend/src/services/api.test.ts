import { afterEach, describe, expect, it, vi } from "vitest";
import { getHealth, resolveApiBaseUrl } from "./api";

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
