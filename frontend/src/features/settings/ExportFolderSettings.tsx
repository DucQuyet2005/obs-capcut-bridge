import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { getExportSettings, pickExportFolder, saveExportSettings } from "../../services/api";

export function ExportFolderSettings() {
  const queryClient = useQueryClient();
  const query = useQuery({ queryKey: ["export-settings"], queryFn: getExportSettings });
  const [draft, setDraft] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [saved, setSaved] = useState(false);

  async function browse() {
    setBusy(true);
    setError("");
    setSaved(false);
    try {
      const result = await pickExportFolder();
      if ("status" in result) {
        setError("Folder picker is unavailable. Paste an existing folder path below.");
      } else if (result.path) {
        setDraft(result.path);
      }
    } catch (error) {
      setError(error instanceof Error ? error.message : "Could not choose a folder.");
    } finally {
      setBusy(false);
    }
  }

  async function save() {
    setBusy(true);
    setError("");
    setSaved(false);
    try {
      const result = await saveExportSettings(draft ?? query.data?.output_dir ?? "");
      queryClient.setQueryData(["export-settings"], result);
      setDraft(null);
      setSaved(true);
    } catch (error) {
      setError(error instanceof Error ? error.message : "Could not save the folder.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section
      className="template-section export-folder-settings"
      aria-label="Export folder settings"
    >
      <h2>Default export folder</h2>
      <p>Applies to new edits with any template. Existing jobs keep their saved destination.</p>
      {query.isPending ? (
        <p role="status">Loading export folder…</p>
      ) : query.isError ? (
        <>
          <p className="inline-error" role="alert">
            {query.error.message}
          </p>
          <button type="button" onClick={() => void query.refetch()}>
            Retry
          </button>
        </>
      ) : (
        <form
          onSubmit={(event) => {
            event.preventDefault();
            void save();
          }}
        >
          <label>
            Export folder
            <input
              value={draft ?? query.data.output_dir}
              disabled={busy}
              onChange={(event) => {
                setDraft(event.target.value);
                setSaved(false);
                setError("");
              }}
              required
              aria-describedby="export-folder-help"
            />
          </label>
          <p id="export-folder-help">
            MP4 files are saved directly here. Duplicate names get a suffix.
          </p>
          <div className="export-folder-actions">
            <button type="button" disabled={busy} onClick={() => void browse()}>
              Browse
            </button>
            <button type="submit" disabled={busy || !(draft ?? query.data.output_dir).trim()}>
              {busy ? "Please wait…" : "Save folder"}
            </button>
          </div>
        </form>
      )}
      {error && (
        <p className="inline-error" role="alert">
          {error}
        </p>
      )}
      {saved && <p role="status">Export folder saved.</p>}
    </section>
  );
}
