import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useMemo, useRef, useState, type FormEvent } from "react";
import {
  addRecording,
  getRecordings,
  pickVideo,
  scanRecordings,
  type ApiError,
} from "../../services/api";
import type { RecordingSummary } from "../../types/api";
import { formatDateTime, formatDuration, formatFrameRate, formatSize } from "./format";
import {
  readLastSeenObsRecordingId,
  readSelectedRecordingId,
  resolveRecordingSelection,
  newestRecording,
  storeLastSeenObsRecordingId,
  storeSelectedRecordingId,
} from "./selection";

const recordingSourceLabels: Record<RecordingSummary["source"], string> = {
  obs_event: "OBS Event",
  folder_scan: "Folder Scan",
  manual: "Manual",
};

type Props = {
  pollInterval?: number | false;
  compact?: boolean;
  selectedRecordingId?: number | null;
  onSelectionChange?: (id: number) => void;
  forceLatestRecordingEvent?: string | null;
};

function errorMessage(error: Error | null): string | null {
  if (!error) return null;
  const apiError = error as ApiError;
  return apiError.code ? `${apiError.code}: ${apiError.detail ?? error.message}` : error.message;
}

function metadata(recording: RecordingSummary) {
  const dimensions =
    recording.width !== null && recording.height !== null
      ? `${recording.width}×${recording.height}`
      : "—";
  return `${formatDuration(recording.duration_ms)} · ${dimensions} · ${formatFrameRate(recording.fps)} · ${formatSize(recording.size_bytes)}`;
}

function RecordingCard({ recording }: { recording: RecordingSummary }) {
  return (
    <article className="recording-card">
      <div className="recording-title-row">
        <h3 title={recording.file_name}>{recording.file_name}</h3>
        <span className="badge">{recordingSourceLabels[recording.source]}</span>
      </div>
      <p className="recording-meta">{metadata(recording)}</p>
      <p className="recorded-time">Recorded {formatDateTime(recording.recorded_at)}</p>
      {recording.status === "MISSING" && (
        <p className="inline-warning" role="status">
          File is missing from disk.
        </p>
      )}
      {recording.probe_state !== "ok" && (
        <p className="inline-warning" role="status">
          Video details {recording.probe_state}
          {recording.probe_error ? `: ${recording.probe_error}` : "."}
        </p>
      )}
    </article>
  );
}

export function RecordingsPanel({
  pollInterval = false,
  compact = false,
  selectedRecordingId,
  onSelectionChange,
  forceLatestRecordingEvent,
}: Props) {
  const queryClient = useQueryClient();
  const recordingsQuery = useQuery({
    queryKey: ["recordings"],
    queryFn: () => getRecordings(50),
    refetchInterval: pollInterval,
  });
  const recordings = useMemo(() => recordingsQuery.data?.items ?? [], [recordingsQuery.data]);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [lastSeenObsId, setLastSeenObsId] = useState<number | null>(() =>
    readLastSeenObsRecordingId(),
  );
  const handledStopEvent = useRef<string | null>(null);
  const [path, setPath] = useState("");
  const [pickerUnavailable, setPickerUnavailable] = useState(false);
  const [scanSummary, setScanSummary] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const addMutation = useMutation({
    mutationFn: addRecording,
    onSuccess: async (recording) => {
      setPath("");
      setActionError(null);
      setSelectedId(recording.id);
      storeSelectedRecordingId(recording.id);
      onSelectionChange?.(recording.id);
      await queryClient.invalidateQueries({ queryKey: ["recordings"] });
    },
    onError: (error: Error) => setActionError(errorMessage(error)),
  });
  const scanMutation = useMutation({
    mutationFn: () => scanRecordings(),
    onSuccess: async (result) => {
      setActionError(null);
      setScanSummary(
        `Scan complete: ${result.added} added, ${result.updated} updated, ${result.skipped} skipped.`,
      );
      await queryClient.invalidateQueries({ queryKey: ["recordings"] });
    },
    onError: (error: Error) => setActionError(errorMessage(error)),
  });

  const activeId = selectedRecordingId === undefined ? selectedId : selectedRecordingId;
  const forceLatest = Boolean(
    forceLatestRecordingEvent && forceLatestRecordingEvent !== handledStopEvent.current,
  );
  const selection = useMemo(
    () =>
      resolveRecordingSelection(
        recordings,
        activeId === null ? readSelectedRecordingId() : String(activeId),
        lastSeenObsId,
        forceLatest,
      ),
    [recordings, activeId, lastSeenObsId, forceLatest],
  );
  const selectedRecording =
    recordings.find((recording) => recording.id === selection.selectedId) ?? null;
  const latestRecording = newestRecording(recordings);
  const firstCardTitle =
    selectedRecording?.id === latestRecording?.id ? "Latest recording" : "Selected recording";

  useEffect(() => {
    if (!recordingsQuery.isSuccess) return;
    if (forceLatest && selection.selectedId !== null) {
      handledStopEvent.current = forceLatestRecordingEvent ?? null;
    }
    if (selection.selectedId !== null && selection.selectedId !== activeId) {
      setSelectedId(selection.selectedId);
      storeSelectedRecordingId(selection.selectedId);
      onSelectionChange?.(selection.selectedId);
    }
    if (selection.lastSeenObsId !== null && selection.lastSeenObsId !== lastSeenObsId) {
      setLastSeenObsId(selection.lastSeenObsId);
      storeLastSeenObsRecordingId(selection.lastSeenObsId);
    }
  }, [
    recordingsQuery.isSuccess,
    selection,
    activeId,
    lastSeenObsId,
    onSelectionChange,
    forceLatest,
    forceLatestRecordingEvent,
  ]);

  function selectRecording(id: number) {
    setSelectedId(id);
    storeSelectedRecordingId(id);
    onSelectionChange?.(id);
  }

  function submitPath(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setActionError(null);
    setPickerUnavailable(false);
    setScanSummary(null);
    addMutation.mutate(path.trim());
  }

  async function browse() {
    setActionError(null);
    setPickerUnavailable(false);
    setScanSummary(null);
    try {
      const result = await pickVideo();
      if ("status" in result) {
        setPickerUnavailable(true);
      } else if (result.path) {
        addMutation.mutate(result.path);
      }
    } catch (error) {
      setActionError(errorMessage(error as Error));
    }
  }

  async function scan() {
    setActionError(null);
    setScanSummary(null);
    setPickerUnavailable(false);
    scanMutation.mutate();
  }

  return (
    <div className="recordings-content">
      <section aria-labelledby={compact ? "latest-heading" : "recordings-heading"}>
        {!compact && <h2 id="recordings-heading">{firstCardTitle}</h2>}
        {recordingsQuery.isPending && <p className="muted">Loading recordings…</p>}
        {recordingsQuery.isError && (
          <p className="inline-error">{errorMessage(recordingsQuery.error)}</p>
        )}
        {recordingsQuery.isSuccess && selectedRecording && (
          <>
            {compact && <h2 id="latest-heading">{firstCardTitle}</h2>}
            <RecordingCard recording={selectedRecording} />
          </>
        )}
        {recordingsQuery.isSuccess && !selectedRecording && (
          <p className="muted">No recordings yet. Browse for a video or scan your folders.</p>
        )}
      </section>

      <section aria-labelledby="recent-heading">
        <h2 id="recent-heading">Recent recordings</h2>
        {recordings.slice(0, 5).length > 0 ? (
          <ul className="recording-list">
            {recordings.slice(0, 5).map((recording) => (
              <li key={recording.id}>
                <button
                  type="button"
                  className={`recording-choice${selection.selectedId === recording.id ? " selected" : ""}`}
                  aria-pressed={selection.selectedId === recording.id}
                  onClick={() => selectRecording(recording.id)}
                >
                  <span className="recording-choice-name">{recording.file_name}</span>
                  <span className="recording-choice-meta">
                    {formatDateTime(recording.recorded_at)}
                  </span>
                </button>
              </li>
            ))}
          </ul>
        ) : recordingsQuery.isSuccess ? (
          <p className="muted">No recent recordings.</p>
        ) : null}
      </section>

      <section aria-labelledby="choose-heading" className="choose-section">
        <h2 id="choose-heading">Choose another video</h2>
        <div className="action-row">
          <button type="button" onClick={() => void browse()} disabled={addMutation.isPending}>
            Browse
          </button>
          <button type="button" onClick={() => void scan()} disabled={scanMutation.isPending}>
            {scanMutation.isPending ? "Scanning…" : "Scan folders"}
          </button>
        </div>
        <form className="path-form" onSubmit={submitPath}>
          <label htmlFor="recording-path">Video file path</label>
          <div className="action-row">
            <input
              id="recording-path"
              value={path}
              onChange={(event) => setPath(event.target.value)}
              placeholder="Paste a video path"
            />
            <button type="submit" disabled={!path.trim() || addMutation.isPending}>
              Add
            </button>
          </div>
        </form>
        {pickerUnavailable && (
          <p className="inline-warning" role="status">
            File picker is unavailable on this system.
          </p>
        )}
        {actionError && (
          <p className="inline-error" role="alert">
            {actionError}
          </p>
        )}
        {scanSummary && (
          <p className="inline-success" role="status">
            {scanSummary}
          </p>
        )}
      </section>
    </div>
  );
}
