import { useEffect, useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  getLatestTemplate,
  getObsStatus,
  getTemplates,
  reconnectObs,
  templateCoverUrl,
} from "../../services/api";
import type { ObsStatus, TemplateSummary } from "../../types/api";
import { RecordingsPanel } from "../recordings/RecordingsPanel";
import { SuggestionsPanel } from "../templates/SuggestionsPanel";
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

export function StartEditingButton() {
  return (
    <button type="button" disabled title="Available after Phase 3">
      Start Editing
    </button>
  );
}

export function TemplatePicker({
  templates,
  loading = false,
  failed = false,
}: {
  templates: TemplateSummary[];
  loading?: boolean;
  failed?: boolean;
}) {
  const [storedId, setStoredId] = useState<string | null>(() => readSelectedTemplateId());
  const selectedId = resolveSelectedTemplateId(templates, storedId);
  const available = useMemo(() => selectableTemplates(templates), [templates]);
  const selected = available.find((template) => template.id === selectedId) ?? null;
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
        <p className="muted">No templates available. Import a CapCut project in Templates.</p>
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
      <StartEditingButton />
      <small>Available after Phase 3</small>
    </div>
  );
}

export function DockPage() {
  const queryClient = useQueryClient();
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

      <RecordingsPanel pollInterval={3000} compact />

      <SuggestionsPanel compact />

      <section className="template-section" aria-labelledby="template-heading">
        <h2 id="template-heading">Template</h2>
        <TemplatePicker
          templates={templatesQuery.data?.items ?? []}
          loading={templatesQuery.isPending}
          failed={templatesQuery.isError}
        />
      </section>
    </main>
  );
}
