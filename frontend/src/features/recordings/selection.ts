import type { RecordingSummary } from "../../types/api";

export const SELECTED_RECORDING_KEY = "occb.selectedRecordingId";
export const LAST_SEEN_OBS_RECORDING_ID_KEY = "occb.lastSeenObsRecordingId";

export type RecordingSelection = {
  selectedId: number | null;
  lastSeenObsId: number | null;
};

export function isNewStoppedRecordingEvent(
  currentEventAt: string | null,
  previousEventAt: string | null | undefined,
  recordingActive: boolean,
): boolean {
  return Boolean(
    previousEventAt !== undefined &&
    currentEventAt &&
    currentEventAt !== previousEventAt &&
    !recordingActive,
  );
}

export function newestRecording(recordings: RecordingSummary[]): RecordingSummary | null {
  return recordings.reduce<RecordingSummary | null>((newest, recording) => {
    if (!newest) return recording;
    return Date.parse(recording.recorded_at) > Date.parse(newest.recorded_at) ? recording : newest;
  }, null);
}

export function resolveRecordingSelection(
  recordings: RecordingSummary[],
  storedId: string | null,
  lastSeenObsId: number | null,
  forceLatest = false,
): RecordingSelection {
  const newest = newestRecording(recordings);
  if (!newest) return { selectedId: null, lastSeenObsId: lastSeenObsId ?? 0 };

  const obsEventIds = recordings
    .filter((recording) => recording.source === "obs_event")
    .map((recording) => recording.id);
  const currentMaxObsId = obsEventIds.length ? Math.max(...obsEventIds) : null;
  const validStoredId = recordings.find((recording) => String(recording.id) === storedId)?.id;
  const isFirstObservation = lastSeenObsId === null;
  const hasNewObsEvent =
    !isFirstObservation && currentMaxObsId !== null && currentMaxObsId > lastSeenObsId;

  return {
    // No last-seen marker means any stored id predates auto-selection (it was never a
    // deliberate choice), so the first observation selects the newest recording.
    selectedId: forceLatest
      ? newest.id
      : hasNewObsEvent
        ? currentMaxObsId
        : ((isFirstObservation ? undefined : validStoredId) ?? newest.id),
    lastSeenObsId:
      currentMaxObsId === null
        ? lastSeenObsId
        : Math.max(lastSeenObsId ?? currentMaxObsId, currentMaxObsId),
  };
}

export function readSelectedRecordingId(): string | null {
  try {
    return window.localStorage.getItem(SELECTED_RECORDING_KEY);
  } catch {
    return null;
  }
}

export function readLastSeenObsRecordingId(): number | null {
  try {
    const value = window.localStorage.getItem(LAST_SEEN_OBS_RECORDING_ID_KEY);
    if (value === null) return null;
    const id = Number(value);
    return Number.isSafeInteger(id) && id >= 0 ? id : null;
  } catch {
    return null;
  }
}

export function storeSelectedRecordingId(id: number): void {
  try {
    window.localStorage.setItem(SELECTED_RECORDING_KEY, String(id));
  } catch {
    // Selection still works for this page session when storage is unavailable.
  }
}

export function storeLastSeenObsRecordingId(id: number): void {
  try {
    window.localStorage.setItem(LAST_SEEN_OBS_RECORDING_ID_KEY, String(id));
  } catch {
    // Selection still works for this page session when storage is unavailable.
  }
}
