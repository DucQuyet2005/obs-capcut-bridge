export type ObsState =
  "dependency_missing" | "disabled_or_unreachable" | "auth_failed" | "connected" | "disabled";

export type ObsStatus = {
  connected: boolean;
  configured: boolean;
  host: string;
  port: number;
  message: string;
  state: ObsState;
  recording_active: boolean;
  last_event_at: string | null;
  last_error: string | null;
};

export type RecordingSummary = {
  id: number;
  path: string;
  file_name: string;
  source: "obs_event" | "folder_scan" | "manual";
  status: "READY" | "MISSING";
  size_bytes: number;
  duration_ms: number | null;
  width: number | null;
  height: number | null;
  fps: number | null;
  probe_state: "ok" | "unavailable" | "failed";
  probe_error: string | null;
  recorded_at: string;
  discovered_at: string;
  created_at: string;
  updated_at: string;
};

export type RecordingList = { status: string; items: RecordingSummary[] };
export type RecordingScanResult = {
  status: string;
  added: number;
  updated: number;
  skipped: number;
};
export type PickVideoResult = { path: string | null } | { status: "unavailable" };
export type Health = { status: string; service: string };
export type SystemStatus = {
  status: string;
  platform: string;
  architecture: string;
  ffprobe: boolean;
  opencv: boolean;
  obsws_python: boolean;
};
