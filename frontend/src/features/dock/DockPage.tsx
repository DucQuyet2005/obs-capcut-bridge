import { useEffect, useMemo, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  getLatestTemplate,
  getJob,
  getObsStatus,
  getRecordings,
  getTemplate,
  getTemplates,
  reconnectObs,
  cancelJob,
  retryJob,
  startEditing,
  verifyJobOutput,
  templateCoverUrl,
} from "../../services/api";
import type { ObsStatus, TemplateSummary } from "../../types/api";
import { RecordingsPanel } from "../recordings/RecordingsPanel";
import { isNewStoppedRecordingEvent } from "../recordings/selection";
import { SuggestionsPanel } from "../templates/SuggestionsPanel";
import { ExportFolderSettings } from "../settings/ExportFolderSettings";
import {
  resolveSelectedTemplateId,
  readSelectedTemplateId,
  selectableTemplates,
  storeSelectedTemplateId,
} from "./templateSelection";
import { templateStatusClass, templateStatusLabels } from "../templates/status";

const stateLabels: Record<ObsStatus["state"], string> = {
  dependency_missing: "Dependency missing",
  disabled_or_unreachable: "OBS unavailable",
  auth_failed: "Authentication failed",
  connected: "Connected",
  disabled: "Disabled",
};

const stateHints: Record<ObsStatus["state"], string> = {
  dependency_missing: "Run scripts/setup.ps1 to install OBS support.",
  disabled_or_unreachable: "Enable WebSocket Server in OBS: Tools > WebSocket Server Settings.",
  auth_failed: "Check OCCB_OBS_PASSWORD in .env.",
  connected: "OBS WebSocket is ready to receive recording events.",
  disabled: "Enable OBS integration in OCCB_OBS_ENABLED settings.",
};

export function ObsStatusPanel({
  status,
  reconnecting = false,
  onReconnect,
}: {
  status: ObsStatus;
  reconnecting?: boolean;
  onReconnect?: () => void;
}) {
  const canReconnect = status.state !== "connected";
  return (
    <div className="obs-status-block">
      <div className={`obs-pill${status.connected ? " is-connected" : ""}`}>
        <span className="obs-dot" />
        <span>{stateLabels[status.state]}</span>
        <span className="obs-message">{status.message}</span>
      </div>
      <p className="obs-hint">{stateHints[status.state]}</p>
      {status.recording_active && <span className="recording-indicator">Recording</span>}
      {canReconnect && (
        <button type="button" onClick={onReconnect} disabled={reconnecting}>
          {reconnecting ? "Reconnecting…" : "Reconnect"}
        </button>
      )}
    </div>
  );
}

export function TemplatePicker({
  templates,
  loading = false,
  failed = false,
  selectedRecordingId,
  onRecordingChange,
}: {
  templates: TemplateSummary[];
  loading?: boolean;
  failed?: boolean;
  selectedRecordingId?: number | null;
  onRecordingChange?: (id: number) => void;
}) {
  const [storedId, setStoredId] = useState<string | null>(() => readSelectedTemplateId());
  const selectedId = resolveSelectedTemplateId(templates, storedId);
  const available = useMemo(() => selectableTemplates(templates), [templates]);
  const selected = available.find((template) => template.id === selectedId) ?? null;
  const queryClient = useQueryClient();
  const recordingsQuery = useQuery({ queryKey: ["recordings"], queryFn: () => getRecordings() });
  const detailQuery = useQuery({
    queryKey: ["templates", selectedId],
    queryFn: () => getTemplate(selectedId ?? ""),
    enabled: Boolean(selectedId),
  });
  const [textValues, setTextValues] = useState<Record<string, string>>({});
  const [jobResult, setJobResult] = useState<import("../../types/api").JobDetail | null>(null);
  const [manualOutputPath, setManualOutputPath] = useState("");
  const [recordingId, setRecordingId] = useState<number | null>(null);
  // Reused only after a failed request (e.g. timeout) so a retry cannot create a second job.
  const pendingKey = useRef<{ signature: string; key: string } | null>(null);
  const startMutation = useMutation({
    mutationFn: startEditing,
    onSuccess: async (job) => {
      pendingKey.current = null;
      await queryClient.invalidateQueries({ queryKey: ["jobs"] });
      setJobResult(job);
      queryClient.setQueryData(["jobs", job.id], job);
    },
  });
  const jobQuery = useQuery({
    queryKey: ["jobs", jobResult?.id],
    queryFn: () => getJob(jobResult!.id),
    enabled: Boolean(jobResult?.id),
    refetchInterval: (query) => {
      if (query.state.status === "error") return false; // stop polling a dead connection
      const status = query.state.data?.status;
      return status && ["COMPLETED", "FAILED", "CANCELLED", "WAITING_FOR_USER"].includes(status)
        ? false
        : 1000;
    },
  });
  const currentJob = jobQuery.data ?? jobResult;
  const verifyMutation = useMutation({
    mutationFn: () => verifyJobOutput(currentJob!.id, manualOutputPath),
    onSuccess: (job) => {
      setJobResult(job);
      queryClient.setQueryData(["jobs", job.id], job);
    },
  });
  const cancelMutation = useMutation({
    mutationFn: () => cancelJob(currentJob!.id),
    onSuccess: (job) => {
      setJobResult(job);
      queryClient.setQueryData(["jobs", job.id], job);
    },
  });
  const retryMutation = useMutation({
    mutationFn: () => retryJob(currentJob!.id),
    onSuccess: (job) => {
      setJobResult(job);
      queryClient.setQueryData(["jobs", job.id], job);
    },
  });
  const readyRecordings = (recordingsQuery.data?.items ?? []).filter(
    (recording) => recording.status === "READY" && recording.duration_ms,
  );
  const requestedRecordingId =
    selectedRecordingId === undefined ? recordingId : selectedRecordingId;
  const chosenRecordingId = readyRecordings.some((item) => item.id === requestedRecordingId)
    ? requestedRecordingId
    : selectedRecordingId === undefined
      ? (readyRecordings[0]?.id ?? null)
      : null;
  const textRules =
    detailQuery.data?.mapping.variables.filter((rule) => rule.source !== "keep") ?? [];
  const latestQuery = useQuery({
    queryKey: ["templates", "latest"],
    queryFn: getLatestTemplate,
    enabled: Boolean(selected?.follow_latest),
    refetchInterval: selected?.follow_latest ? 5000 : false,
    retry: false,
  });
  useEffect(() => {
    if (selectedId && selectedId !== storedId) {
      storeSelectedTemplateId(selectedId);
      setStoredId(selectedId);
    }
  }, [selectedId, storedId]);
  useEffect(() => {
    setManualOutputPath(currentJob?.candidate_path ?? "");
  }, [currentJob?.id, currentJob?.candidate_path]);
  function choose(id: string) {
    storeSelectedTemplateId(id);
    setStoredId(id);
  }
  return (
    <div className="template-picker">
      {loading && <p className="muted">Loading templates…</p>}
      {failed && (
        <p className="inline-error" role="alert">
          Template library unavailable.
        </p>
      )}
      {!loading && !failed && available.length === 0 && (
        <p className="muted">
          No reusable templates available. Save a CapCut project as a reusable template in{" "}
          <a href="/templates">Templates</a>.
        </p>
      )}
      {available.length > 0 && (
        <>
          <label htmlFor="dock-template-select">Choose template</label>
          <select
            id="dock-template-select"
            value={selectedId ?? ""}
            onChange={(event) => choose(event.target.value)}
          >
            {available.map((template) => (
              <option key={template.id} value={template.id}>
                {template.follow_latest ? "Latest project" : template.name}
              </option>
            ))}
          </select>
          {selected && (
            <div className="dock-template-card">
              {selected.cover_url && (
                <img
                  className="template-cover"
                  src={templateCoverUrl(selected.cover_url) ?? undefined}
                  alt={`Cover for ${selected.follow_latest ? "Latest project" : selected.name}`}
                />
              )}
              <div className="template-library-copy">
                <strong>{selected.follow_latest ? "Latest project" : selected.name}</strong>
                <span className={templateStatusClass(selected.status)}>
                  {templateStatusLabels[selected.status]}
                </span>
                {selected.follow_latest && (
                  <p className="recording-meta">
                    Currently resolves to:{" "}
                    {latestQuery.data?.source_path?.split(/[\\/]/).pop() ??
                      (latestQuery.isLoading
                        ? "Checking latest project…"
                        : latestQuery.isError
                          ? "Unavailable"
                          : selected.name)}
                  </p>
                )}
                {selected.warnings.slice(0, 2).map((warning, index) => (
                  <p className="inline-warning" key={`${warning.code}-${index}`}>
                    {warning.code}
                  </p>
                ))}
              </div>
            </div>
          )}
        </>
      )}
      {selected && selected.kind === "captured_template" && detailQuery.data && (
        <div className="dock-editing-form">
          <label htmlFor="dock-recording-select">Recording</label>
          <select
            id="dock-recording-select"
            value={chosenRecordingId ?? ""}
            onChange={(event) => {
              const id = Number(event.target.value);
              setRecordingId(id);
              onRecordingChange?.(id);
            }}
          >
            {chosenRecordingId === null && <option value="">Choose a ready recording</option>}
            {readyRecordings.map((recording) => (
              <option key={recording.id} value={recording.id}>
                {recording.file_name}
              </option>
            ))}
          </select>
          {textRules.map((rule, index) => (
            <label key={rule.slot_id ?? index}>
              {rule.label ?? `Text ${index + 1}`}
              <input
                value={textValues[rule.slot_id ?? ""] ?? ""}
                maxLength={rule.max_chars ?? undefined}
                onChange={(event) =>
                  setTextValues((current) => ({
                    ...current,
                    [rule.slot_id ?? ""]: event.target.value,
                  }))
                }
              />
              {rule.keep_other_lines && (
                <small className="muted">
                  Only the first line changes; the remaining lines stay from the template.
                </small>
              )}
            </label>
          ))}
          <button
            type="button"
            disabled={!chosenRecordingId || startMutation.isPending}
            onClick={() => {
              if (!chosenRecordingId || !detailQuery.data) return;
              const values = Object.fromEntries(
                textRules.map((rule) => [rule.slot_id ?? "", textValues[rule.slot_id ?? ""] ?? ""]),
              );
              const signature = JSON.stringify([
                chosenRecordingId,
                detailQuery.data.id,
                detailQuery.data.version,
                values,
              ]);
              let pending = pendingKey.current;
              if (!pending || pending.signature !== signature) {
                pending = { signature, key: crypto.randomUUID() };
                pendingKey.current = pending;
              }
              startMutation.mutate({
                recording_id: chosenRecordingId,
                template_id: detailQuery.data.id,
                template_version: detailQuery.data.version,
                text_values: values,
                idempotency_key: pending.key,
              });
            }}
          >
            {startMutation.isPending ? "Preparing CapCut project…" : "Start Editing"}
          </button>
          {readyRecordings.length === 0 && (
            <p className="muted">No ready recording with a measured duration.</p>
          )}
          {selectedRecordingId != null && chosenRecordingId === null && (
            <p className="inline-warning">The selected recording is not ready for editing.</p>
          )}
          {startMutation.isError && (
            <p className="inline-error" role="alert">
              {startMutation.error.message}
            </p>
          )}
          {currentJob && (
            <p className="inline-warning" role="status">
              {currentJob.status} · {currentJob.progress}% · {currentJob.message}{" "}
              {currentJob.draft_path && `Project: ${currentJob.draft_path}`}{" "}
              {currentJob.output_path && `Export: ${currentJob.output_path}`}
            </p>
          )}
          {currentJob?.status === "WAITING_FOR_USER" && (
            <div>
              <label htmlFor="dock-job-export-path">Exported MP4 path</label>
              <input
                id="dock-job-export-path"
                value={manualOutputPath}
                onChange={(event) => setManualOutputPath(event.target.value)}
                placeholder="C:\\Videos\\Exports\\Lesson.mp4"
              />
              <button
                type="button"
                disabled={!manualOutputPath && !currentJob.candidate_path}
                onClick={() => verifyMutation.mutate()}
              >
                Verify export
              </button>
            </div>
          )}
          {currentJob && !["COMPLETED", "FAILED", "CANCELLED"].includes(currentJob.status) && (
            <button
              type="button"
              disabled={currentJob.cancel_requested || cancelMutation.isPending}
              onClick={() => cancelMutation.mutate()}
            >
              {currentJob.cancel_requested ? "Cancellation requested…" : "Cancel job"}
            </button>
          )}
          {currentJob && ["FAILED", "CANCELLED"].includes(currentJob.status) && (
            <button
              type="button"
              disabled={retryMutation.isPending}
              onClick={() => retryMutation.mutate()}
            >
              Retry with a new CapCut draft
            </button>
          )}
          {(verifyMutation.isError || cancelMutation.isError || retryMutation.isError) && (
            <p className="inline-error" role="alert">
              {verifyMutation.error?.message ??
                cancelMutation.error?.message ??
                retryMutation.error?.message}
            </p>
          )}
        </div>
      )}
      {selected && detailQuery.isError && (
        <p className="inline-error" role="alert">
          Could not load this reusable template: {detailQuery.error.message}
        </p>
      )}
    </div>
  );
}

export function DockPage() {
  const queryClient = useQueryClient();
  const [selectedRecordingId, setSelectedRecordingId] = useState<number | null>(null);
  const [stoppedRecordingEvent, setStoppedRecordingEvent] = useState<string | null>(null);
  const obsQuery = useQuery({
    queryKey: ["obs-status"],
    queryFn: getObsStatus,
    refetchInterval: 3000,
  });
  const reconnect = useMutation({
    mutationFn: reconnectObs,
    onSuccess: async () => queryClient.invalidateQueries({ queryKey: ["obs-status"] }),
  });
  const templatesQuery = useQuery({
    queryKey: ["templates"],
    queryFn: getTemplates,
    refetchInterval: 5000,
  });
  const lastObsEventAt = useRef<string | null | undefined>(undefined);
  useEffect(() => {
    const status = obsQuery.data;
    if (!status) return;
    const previousEventAt = lastObsEventAt.current;
    lastObsEventAt.current = status.last_event_at;
    if (
      isNewStoppedRecordingEvent(status.last_event_at, previousEventAt, status.recording_active)
    ) {
      void queryClient
        .invalidateQueries({ queryKey: ["recordings"] })
        .then(() => setStoppedRecordingEvent(status.last_event_at));
    }
  }, [obsQuery.data, queryClient]);

  return (
    <main className="dock-main">
      <header className="dock-header">
        <div>
          <p className="eyebrow">OBS CapCut Bridge</p>
          <h1>Recording dock</h1>
        </div>
        {obsQuery.data ? (
          <>
            <ObsStatusPanel
              status={obsQuery.data}
              reconnecting={reconnect.isPending}
              onReconnect={() => reconnect.mutate()}
            />
            {reconnect.isError && (
              <p className="inline-error" role="alert">
                {reconnect.error.message}
              </p>
            )}
          </>
        ) : obsQuery.isError ? (
          <div className="obs-status-block">
            <div className="obs-pill is-error">OBS status unavailable</div>
            <p className="obs-hint">{obsQuery.error.message}</p>
            <button type="button" onClick={() => void obsQuery.refetch()}>
              Retry status
            </button>
          </div>
        ) : (
          <div className="obs-status-block">
            <div className="obs-pill">Checking OBS…</div>
          </div>
        )}
      </header>

      <RecordingsPanel
        pollInterval={3000}
        compact
        selectedRecordingId={selectedRecordingId}
        onSelectionChange={setSelectedRecordingId}
        forceLatestRecordingEvent={stoppedRecordingEvent}
      />

      <details>
        <summary>Export folder settings</summary>
        <ExportFolderSettings />
      </details>

      <SuggestionsPanel compact />

      <section className="template-section" aria-labelledby="template-heading">
        <h2 id="template-heading">Template</h2>
        <TemplatePicker
          templates={templatesQuery.data?.items ?? []}
          loading={templatesQuery.isPending}
          failed={templatesQuery.isError}
          selectedRecordingId={selectedRecordingId}
          onRecordingChange={setSelectedRecordingId}
        />
      </section>
    </main>
  );
}
