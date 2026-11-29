import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useMemo, useState, type FormEvent } from "react";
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
  readSelectedRecordingId,
  resolveSelectedRecordingId,
  storeSelectedRecordingId,
} from "./selection";

type Props = { pollInterval?: number | false; compact?: boolean };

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
        <span className="badge">{recording.source.replace("_", " ")}</span>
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

export function RecordingsPanel({ pollInterval = false, compact = false }: Props) {
  const queryClient = useQueryClient();
  const recordingsQuery = useQuery({
    queryKey: ["recordings"],
    queryFn: () => getRecordings(50),
    refetchInterval: pollInterval,
  });
  const recordings = useMemo(() => recordingsQuery.data?.items ?? [], [recordingsQuery.data]);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [path, setPath] = useState("");
  const [pickerUnavailable, setPickerUnavailable] = useState(false);
  const [scanSummary, setScanSummary] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const addMutation = useMutation({
    mutationFn: addRecording,
    onSuccess: async () => {
      setPath("");
      setActionError(null);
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

  const newestId = useMemo(
    () =>
      resolveSelectedRecordingId(
        recordings,
        selectedId === null ? readSelectedRecordingId() : String(selectedId),
      ),
    [recordings, selectedId],
  );
  const selectedRecording = recordings.find((recording) => recording.id === newestId) ?? null;

  useEffect(() => {
    if (recordings.length === 0) {
      setSelectedId(null);
      return;
    }
    const nextId = resolveSelectedRecordingId(
      recordings,
      selectedId === null ? readSelectedRecordingId() : String(selectedId),
    );
    if (nextId !== selectedId) setSelectedId(nextId);
  }, [recordings, selectedId]);

  function selectRecording(id: number) {
    setSelectedId(id);
    storeSelectedRecordingId(id);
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
        {!compact && <h2 id="recordings-heading">Latest recording</h2>}
        {recordingsQuery.isPending && <p className="muted">Loading recordings…</p>}
        {recordingsQuery.isError && (
          <p className="inline-error">{errorMessage(recordingsQuery.error)}</p>
        )}
        {recordingsQuery.isSuccess && selectedRecording && (
          <>
            {compact && <h2 id="latest-heading">Latest recording</h2>}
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
                  className={`recording-choice${newestId === recording.id ? " selected" : ""}`}
                  aria-pressed={newestId === recording.id}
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
