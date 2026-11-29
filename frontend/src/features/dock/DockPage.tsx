import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { getObsStatus, reconnectObs } from "../../services/api";
import type { ObsStatus } from "../../types/api";
import { RecordingsPanel } from "../recordings/RecordingsPanel";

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

      <section className="template-section" aria-labelledby="template-heading">
        <h2 id="template-heading">Template</h2>
        <p>Templates arrive in Phase 2.</p>
        <StartEditingButton />
        <small>Available after Phase 3</small>
      </section>
    </main>
  );
}
