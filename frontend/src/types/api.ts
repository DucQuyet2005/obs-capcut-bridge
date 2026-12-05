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
export type JobDetail = {
  id: number;
  status: string;
  recording_id: number;
  template_id: string;
  template_version: number;
  text_values: Record<string, string>;
  progress: number;
  message: string | null;
  draft_path: string | null;
  candidate_path: string | null;
  output_path: string | null;
  cancel_requested: boolean;
  error: { code: string; detail: string; retryable: boolean } | null;
  created_at: string;
};
export type JobStatus =
  | "QUEUED"
  | "VALIDATING"
  | "CLONING_TEMPLATE"
  | "REPLACING_MEDIA"
  | "UPDATING_TIMELINE"
  | "OPENING_CAPCUT"
  | "EDITING"
  | "EXPORTING"
  | "VERIFYING_OUTPUT"
  | "WAITING_FOR_USER"
  | "COMPLETED"
  | "FAILED"
  | "CANCELLED";
export type JobHistoryItem = {
  id: number;
  status: JobStatus;
  progress: number;
  message: string | null;
  recording_name: string | null;
  template_name: string | null;
  text_values: Record<string, string>;
  source_path: string;
  draft_path: string | null;
  candidate_path: string | null;
  output_path: string | null;
  cancel_requested: boolean;
  error: string | null;
  created_at: string;
  updated_at: string;
};
export type JobCounts = Partial<Record<JobStatus, number>>;
export type JobHistory = {
  status: string;
  items: JobHistoryItem[];
  total: number;
  limit: number;
  offset: number;
  counts: JobCounts;
};
export type VerifiedExport = {
  job_id: number;
  path: string;
  file_name: string;
  recording_name: string | null;
  template_name: string | null;
  text_values: Record<string, string>;
  available: boolean;
  size_bytes: number | null;
  created_at: string;
};
export type ExportList = {
  status: string;
  items: VerifiedExport[];
  total: number;
  limit: number;
  offset: number;
};
export type OpenArtifactTarget =
  "source" | "source_folder" | "draft_folder" | "output" | "output_folder";
export type OpenArtifactResult = { status: "opened"; target: OpenArtifactTarget };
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

export type TemplateStatus =
  "ready" | "needs_mapping" | "incompatible" | "missing_source" | "needs_materialization";
export type TemplateWarning = { code: string; detail?: string; [key: string]: unknown };
export type TemplateAnalysis = {
  slots: TemplateSlot[];
  warnings: TemplateWarning[];
  canvas?: { width?: number; height?: number; [key: string]: unknown };
  fps?: number | null;
  duration_us?: number | null;
};
export type TemplateSlot = {
  role: string;
  confidence: number;
  detail: unknown;
  material_id?: string | null;
  segment_id?: string | null;
  [key: string]: unknown;
};
export type VariableRule = {
  slot_id: string | null;
  label?: string | null;
  kind: "counter" | "text" | "filename" | "date";
  pattern: string;
  source: "auto_increment" | "manual" | "filename" | "date" | "keep";
  keep_other_lines: boolean;
  max_chars?: number | null;
};
export type AudioRule = {
  slot_id: string | null;
  policy: "trim" | "loop" | "stop" | "keep";
  trim_to_video?: boolean;
  fade_out_us?: number | null;
};
export type TemplateMapping = {
  main_video: {
    replace: boolean;
    slot_id?: string | null;
    use_entire_source?: boolean;
    speed?: number | null;
  };
  variables: VariableRule[];
  audio: AudioRule[];
  duration?: { policy: "follow_source" };
  fit_to_template: { policy: "fail" | "trim" | "speed_adjust" };
  export: { resolution: string; fps: number; output_dir: string | null };
};
export type TemplateSummary = {
  id: string;
  name: string;
  kind: string;
  status: TemplateStatus;
  follow_latest: boolean;
  source_path: string | null;
  cover_url: string | null;
  version: number;
  warnings: TemplateWarning[];
  analysis_summary: {
    main_video?: { speed?: number | null } | null;
    canvas?: { width?: number; height?: number; [key: string]: unknown };
    fps?: number | null;
    duration_us?: number | null;
    title_pattern?: string | null;
    music_policy?: string | null;
    item_count?: number;
  };
  is_default: boolean;
  fingerprint: string | null;
  last_used_at: string | null;
};
export type TemplateDetail = TemplateSummary & {
  analysis: TemplateAnalysis;
  mapping: TemplateMapping;
  versions: { version: number; content_hash: string; created_at: string }[];
};
export type TemplateList = { status: string; items: TemplateSummary[] };
export type TemplateDiscovery = {
  status: string;
  reason: string | null;
  items: TemplateCandidate[];
};
export type TemplateCandidate = {
  path: string;
  name: string;
  modified_at: string;
  duration: number;
  cover: string | null;
  empty: boolean;
  importable: boolean;
  status: TemplateStatus;
  warnings: TemplateWarning[];
  slots: TemplateSlot[];
  analysis_summary: TemplateSummary["analysis_summary"];
};
export type CapCutStatus = {
  state: string;
  installed: boolean;
  exe_path: string | null;
  version: string | null;
  drafts_root: string | null;
  drafts_state: string;
  draft_count: number;
  running: boolean;
  reason: string | null;
  drafts_reason: string | null;
};
export type TemplateSuggestion = {
  id: number;
  kind: "new_style" | "new_version";
  status: string;
  draft_name: string;
  draft_path: string;
  member_count: number;
  matched_template_id: string | null;
  matched_template_name: string | null;
  similarity: number | null;
  cover_url: string | null;
  summary: Record<string, unknown>;
};
export type TemplateSuggestionList = { status: string; items: TemplateSuggestion[] };
export type SuggestionScanResult = { status: string; analyzed?: number };
