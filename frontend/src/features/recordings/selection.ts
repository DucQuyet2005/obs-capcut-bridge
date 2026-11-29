import type { RecordingSummary } from "../../types/api";

export const SELECTED_RECORDING_KEY = "occb.selectedRecordingId";

export function resolveSelectedRecordingId(
  recordings: RecordingSummary[],
  storedId: string | null,
): number | null {
  if (recordings.length === 0) return null;
  const selected = recordings.find((recording) => String(recording.id) === storedId);
  return selected?.id ?? recordings[0].id;
}

export function readSelectedRecordingId(): string | null {
  try {
    return window.localStorage.getItem(SELECTED_RECORDING_KEY);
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
