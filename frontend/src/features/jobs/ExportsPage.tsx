import { useState } from "react";
import { Link } from "@tanstack/react-router";
import { useMutation, useQuery } from "@tanstack/react-query";
import { getExports, openJobArtifact } from "../../services/api";
import type { OpenArtifactTarget } from "../../types/api";
import { formatBytes, formatDate, lessonLabel } from "./jobFormat";

const pageSize = 25;

function displayError(error: unknown): string {
  return error instanceof Error ? error.message : "The action could not be completed.";
}

export function ExportsPage() {
  const [offset, setOffset] = useState(0);
  const [notice, setNotice] = useState("");
  const exportsQuery = useQuery({
    queryKey: ["exports", offset],
    queryFn: () => getExports({ limit: pageSize, offset }),
  });
  const openMutation = useMutation({
    mutationFn: ({ jobId, target }: { jobId: number; target: OpenArtifactTarget }) =>
      openJobArtifact(jobId, target),
    onSuccess: (_result, variables) =>
      setNotice(`Opened ${variables.target.replaceAll("_", " ")} for job ${variables.jobId}.`),
    onError: (error) => setNotice(displayError(error)),
  });
  const result = exportsQuery.data;

  return (
    <main className="workspace-page">
      <div className="page-heading-row">
        <div>
          <h1>Exports</h1>
          <p>Only MP4 files that passed output verification appear in this library.</p>
        </div>
        <Link to="/jobs">View editing jobs</Link>
      </div>

      {notice && (
        <div className="job-notice" role="status" aria-live="polite">
          <span>{notice}</span>
          <button type="button" aria-label="Dismiss update" onClick={() => setNotice("")}>
            Dismiss
          </button>
        </div>
      )}
      {exportsQuery.isPending && <p className="muted">Loading verified exports…</p>}
      {exportsQuery.isError && (
        <p className="inline-error" role="alert">
          {displayError(exportsQuery.error)}
        </p>
      )}
      {result && result.items.length === 0 && (
        <div className="empty-state">
          <h2>No verified exports yet</h2>
          <p>When a CapCut export passes verification, it will be listed here.</p>
          <Link to="/editing">Start an edit</Link>
        </div>
      )}
      {result && result.items.length > 0 && (
        <>
          <p className="muted export-total">
            {result.total} verified export{result.total === 1 ? "" : "s"}
          </p>
          <section className="export-list" aria-label="Verified exports">
            {result.items.map((item) => {
              const title = lessonLabel(item.text_values) ?? item.file_name;
              return (
                <article
                  className={`export-card${item.available ? "" : " is-missing"}`}
                  key={item.job_id}
                >
                  <div className="job-card-heading">
                    <div className="job-title-copy">
                      <h2>{title}</h2>
                      <p className="recording-meta">
                        {item.file_name} · {item.template_name ?? "Saved template"} · Job #
                        {item.job_id}
                      </p>
                    </div>
                    <span
                      className={`job-status ${item.available ? "job-status-completed" : "job-status-failed"}`}
                    >
                      {item.available ? "Verified" : "File missing"}
                    </span>
                  </div>
                  <dl className="export-meta">
                    <dt>Recording</dt>
                    <dd>{item.recording_name ?? "Unknown"}</dd>
                    <dt>Created</dt>
                    <dd>{formatDate(item.created_at)}</dd>
                    <dt>Size</dt>
                    <dd>{formatBytes(item.size_bytes)}</dd>
                    <dt>Location</dt>
                    <dd>{item.path}</dd>
                  </dl>
                  <div className="job-actions">
                    <button
                      type="button"
                      onClick={() => openMutation.mutate({ jobId: item.job_id, target: "output" })}
                      disabled={!item.available || openMutation.isPending}
                    >
                      Open video
                    </button>
                    <button
                      type="button"
                      onClick={() =>
                        openMutation.mutate({ jobId: item.job_id, target: "output_folder" })
                      }
                      disabled={!item.available || openMutation.isPending}
                    >
                      Open folder
                    </button>
                    <Link to="/jobs">Job history</Link>
                  </div>
                </article>
              );
            })}
          </section>
        </>
      )}
      {result && result.total > pageSize && (
        <nav className="pagination" aria-label="Export pages">
          <button
            type="button"
            onClick={() => setOffset(Math.max(0, offset - pageSize))}
            disabled={offset === 0}
          >
            Previous
          </button>
          <span>
            Showing {offset + 1}–{Math.min(offset + result.items.length, result.total)} of{" "}
            {result.total}
          </span>
          <button
            type="button"
            onClick={() => setOffset(offset + pageSize)}
            disabled={offset + pageSize >= result.total}
          >
            Next
          </button>
        </nav>
      )}
    </main>
  );
}
