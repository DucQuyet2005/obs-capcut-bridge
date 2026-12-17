import type {
  Health,
  ObsStatus,
  PickVideoResult,
  RecordingList,
  RecordingSummary,
  RecordingScanResult,
  SystemStatus,
  CapCutStatus,
  TemplateDetail,
  TemplateDiscovery,
  TemplateList,
  TemplateMapping,
  TemplateSuggestion,
  TemplateSuggestionList,
  SuggestionScanResult,
  JobDetail,
  JobHistory,
  ExportList,
  OpenArtifactTarget,
  OpenArtifactResult,
} from "../types/api";

export type ApiError = Error & { code?: string; detail?: string };

export function getExportSettings(): Promise<{ output_dir: string }> {
  return request("/settings/export");
}

export function saveExportSettings(output_dir: string): Promise<{ output_dir: string }> {
  return request("/settings/export", { method: "PUT", body: JSON.stringify({ output_dir }) });
}

export function pickExportFolder(): Promise<PickVideoResult> {
  return request("/system/pick-folder", { method: "POST" });
}

export function resolveApiBaseUrl(configuredUrl: string | undefined, pagePort: string): string {
  if (configuredUrl) return configuredUrl.replace(/\/$/, "");
  return pagePort === "5173" ? "http://127.0.0.1:8765/api/v1" : "/api/v1";
}

const API_BASE = resolveApiBaseUrl(
  import.meta.env.VITE_API_URL,
  typeof window === "undefined" ? "" : window.location.port,
);

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(API_BASE + path, {
    ...init,
    headers: { "Content-Type": "application/json", ...init?.headers },
  });
  if (!response.ok) {
    let payload: { code?: string; detail?: unknown } = {};
    try {
      payload = (await response.json()) as typeof payload;
    } catch {
      // Keep the HTTP status useful when a server returns a non-JSON error.
    }
    // FastAPI validation errors (422) return `detail` as a list of {msg} objects.
    const detail =
      typeof payload.detail === "string"
        ? payload.detail
        : Array.isArray(payload.detail)
          ? payload.detail
              .map((item) =>
                typeof item === "object" && item !== null && "msg" in item
                  ? String((item as { msg: unknown }).msg)
                  : String(item),
              )
              .join("; ")
          : undefined;
    const error = new Error(detail ?? `Request failed (${response.status})`) as ApiError;
    error.code = payload.code;
    error.detail = detail;
    throw error;
  }
  return (await response.json()) as T;
}

export function getHealth(): Promise<Health> {
  return request("/health");
}

export function getObsStatus(): Promise<ObsStatus> {
  return request("/obs/status");
}

export function reconnectObs(): Promise<ObsStatus> {
  return request("/obs/reconnect", { method: "POST" });
}

export function getRecordings(limit = 50): Promise<RecordingList> {
  return request(`/recordings?limit=${limit}`);
}

export function startEditing(input: {
  recording_id: number;
  template_id: string;
  template_version: number;
  text_values: Record<string, string>;
  idempotency_key: string;
}): Promise<JobDetail> {
  const { idempotency_key, ...body } = input;
  return request("/jobs", {
    method: "POST",
    headers: { "Idempotency-Key": idempotency_key },
    body: JSON.stringify(body),
  });
}

export function getJob(jobId: number): Promise<JobDetail> {
  return request(`/jobs/${jobId}`);
}

export function getJobs(
  params: {
    status?: string;
    limit?: number;
    offset?: number;
  } = {},
): Promise<JobHistory> {
  const query = new URLSearchParams();
  if (params.status) query.set("status", params.status);
  query.set("limit", String(params.limit ?? 25));
  query.set("offset", String(params.offset ?? 0));
  return request(`/jobs?${query.toString()}`);
}

export function getExports(params: { limit?: number; offset?: number } = {}): Promise<ExportList> {
  const query = new URLSearchParams({
    limit: String(params.limit ?? 25),
    offset: String(params.offset ?? 0),
  });
  return request(`/exports?${query.toString()}`);
}

export function openJobArtifact(
  jobId: number,
  target: OpenArtifactTarget,
): Promise<OpenArtifactResult> {
  return request(`/jobs/${jobId}/open`, {
    method: "POST",
    body: JSON.stringify({ target }),
  });
}

export function verifyJobOutput(jobId: number, output_path: string): Promise<JobDetail> {
  return request(`/jobs/${jobId}/verify-output`, {
    method: "POST",
    body: JSON.stringify({ output_path }),
  });
}

export function cancelJob(jobId: number): Promise<JobDetail> {
  return request(`/jobs/${jobId}/cancel`, { method: "POST" });
}

export function retryJob(jobId: number): Promise<JobDetail> {
  return request(`/jobs/${jobId}/retry`, {
    method: "POST",
    headers: { "Idempotency-Key": crypto.randomUUID() },
  });
}

export function addRecording(path: string): Promise<RecordingSummary> {
  return request("/recordings", { method: "POST", body: JSON.stringify({ path }) });
}

export function scanRecordings(directories?: string[]): Promise<RecordingScanResult> {
  return request("/recordings/scan", {
    method: "POST",
    body: JSON.stringify({ directories: directories ?? null }),
  });
}

export function pickVideo(): Promise<PickVideoResult> {
  return request("/system/pick-video", { method: "POST" });
}

export function getSystemStatus(): Promise<SystemStatus> {
  return request("/system/status");
}

export function getCapCutStatus(): Promise<CapCutStatus> {
  return request("/capcut/status");
}

export function getTemplates(): Promise<TemplateList> {
  return request("/templates");
}

export function discoverTemplates(): Promise<TemplateDiscovery> {
  return request("/templates/discover", { method: "POST" });
}

export function importTemplate(
  draftPath = "",
  name?: string,
  followLatest = false,
): Promise<TemplateDetail> {
  return request("/templates/import", {
    method: "POST",
    body: JSON.stringify({
      draft_path: draftPath,
      name: name ?? null,
      follow_latest: followLatest,
    }),
  });
}

export function captureTemplate(
  draftPath: string,
  name: string,
  mapping: TemplateMapping,
  setDefault = false,
): Promise<TemplateDetail> {
  return request("/templates/capture", {
    method: "POST",
    body: JSON.stringify({ draft_path: draftPath, name, mapping, set_default: setDefault }),
  });
}

export function getTemplate(id: string): Promise<TemplateDetail> {
  return request(`/templates/${encodeURIComponent(id)}`);
}

export function updateTemplateMapping(
  id: string,
  mapping: TemplateMapping,
): Promise<TemplateDetail> {
  return request(`/templates/${encodeURIComponent(id)}/mapping`, {
    method: "PUT",
    body: JSON.stringify(mapping),
  });
}

export function refreshTemplate(id: string): Promise<TemplateDetail> {
  return request(`/templates/${encodeURIComponent(id)}/refresh`, { method: "POST" });
}

export function deleteTemplate(id: string): Promise<{ status: string }> {
  return request(`/templates/${encodeURIComponent(id)}`, { method: "DELETE" });
}

export function getLatestTemplate(): Promise<TemplateDetail> {
  return request("/templates/latest");
}

export function templateCoverUrl(coverUrl: string | null): string | null {
  return coverUrl
    ? coverUrl.startsWith("http")
      ? coverUrl
      : API_BASE.replace(/\/api\/v1$/, "") + coverUrl
    : null;
}

export function getSuggestions(status = "pending"): Promise<TemplateSuggestionList> {
  return request(`/template-suggestions?status=${encodeURIComponent(status)}`);
}

export function scanSuggestions(): Promise<SuggestionScanResult> {
  return request("/template-suggestions/scan", { method: "POST" });
}

export function acceptSuggestion(
  id: number,
  name?: string,
  setDefault = false,
): Promise<TemplateSuggestion> {
  return request(`/template-suggestions/${id}/accept`, {
    method: "POST",
    body: JSON.stringify({ name: name ?? null, set_default: setDefault }),
  });
}

export function dismissSuggestion(id: number): Promise<TemplateSuggestion> {
  return request(`/template-suggestions/${id}/dismiss`, { method: "POST" });
}

export function setDefaultTemplate(id: string): Promise<TemplateDetail> {
  return request(`/templates/${encodeURIComponent(id)}/default`, { method: "POST" });
}
