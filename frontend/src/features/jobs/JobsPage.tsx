import { useEffect, useRef, useState } from "react";
import { Link } from "@tanstack/react-router";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { cancelJob, getJobs, openJobArtifact, retryJob } from "../../services/api";
import type { JobHistoryItem, JobStatus, OpenArtifactTarget } from "../../types/api";
import { formatDate, isActiveJob, jobStatuses, jobStatusLabels, lessonLabel } from "./jobFormat";

const pageSize = 25;
const notableStatuses: JobStatus[] = ["COMPLETED", "FAILED", "WAITING_FOR_USER"];

function displayError(error: unknown): string {
  return error instanceof Error ? error.message : "The action could not be completed.";
}

function JobCard({
  job,
  onOpen,
  opening,
  onCancel,
  cancelling,
  onRetry,
  retrying,
}: {
  job: JobHistoryItem;
  onOpen: (jobId: number, target: OpenArtifactTarget) => void;
  opening: boolean;
  onCancel: (jobId: number) => void;
  cancelling: boolean;
  onRetry: (jobId: number) => void;
  retrying: boolean;
}) {
  const title = lessonLabel(job.text_values) ?? job.recording_name ?? `Job ${job.id}`;
  const active = isActiveJob(job.status);
  return (
    <article className="job-card">
      <div className="job-card-heading">
        <div className="job-title-copy">
          <h2>{title}</h2>
          <p className="recording-meta">
            Job #{job.id} · {job.template_name ?? "Saved template"} ·{" "}
            {job.recording_name ?? "Recording"}
          </p>
        </div>
        <span className={`job-status job-status-${job.status.toLowerCase()}`}>
          {jobStatusLabels[job.status]}
        </span>
      </div>
      <div className="job-progress-copy">
        <span>{job.message ?? jobStatusLabels[job.status]}</span>
        <span>{job.progress}%</span>
      </div>
      <progress aria-label={`Job ${job.id} progress`} max={100} value={job.progress} />
      {job.error && (
        <p className="inline-error" role="alert">
          {job.error}
        </p>
      )}
      {job.cancel_requested && (
        <p className="inline-warning">
          Cancellation requested; CapCut will stop at a safe checkpoint.
        </p>
      )}
      <p className="recording-meta">Started {formatDate(job.created_at)}</p>
      <div className="job-actions">
        <button type="button" onClick={() => onOpen(job.id, "source")} disabled={opening}>
          Open recording
        </button>
        <button type="button" onClick={() => onOpen(job.id, "source_folder")} disabled={opening}>
          Recording folder
        </button>
        {job.draft_path && (
          <button type="button" onClick={() => onOpen(job.id, "draft_folder")} disabled={opening}>
            Draft folder
          </button>
        )}
        {job.output_path && job.status === "COMPLETED" && (
          <>
            <button type="button" onClick={() => onOpen(job.id, "output")} disabled={opening}>
              Open export
            </button>
            <button
              type="button"
              onClick={() => onOpen(job.id, "output_folder")}
              disabled={opening}
            >
              Export folder
            </button>
          </>
        )}
        {active && (
          <button type="button" onClick={() => onCancel(job.id)} disabled={cancelling}>
            {job.cancel_requested ? "Cancel requested" : "Cancel job"}
          </button>
        )}
        {(job.status === "FAILED" || job.status === "CANCELLED") && (
          <button type="button" onClick={() => onRetry(job.id)} disabled={retrying}>
            {retrying ? "Creating retry…" : "Retry"}
          </button>
        )}
      </div>
      <details id={`job-${job.id}`} className="job-details">
        <summary>Job details</summary>
        <dl>
          <dt>Recording</dt>
          <dd>{job.source_path}</dd>
          <dt>Draft project folder</dt>
          <dd>{job.draft_path ?? "Not created"}</dd>
          <dt>Verified export</dt>
          <dd>{job.output_path ?? "Not available"}</dd>
          <dt>Submitted text</dt>
          <dd>{Object.values(job.text_values).filter(Boolean).join(" · ") || "No text values"}</dd>
        </dl>
      </details>
    </article>
  );
}

export function JobsPage() {
  const [status, setStatus] = useState("");
  const [offset, setOffset] = useState(0);
  const [notice, setNotice] = useState("");
  const seenStatuses = useRef(new Map<number, JobStatus>());
  const queryClient = useQueryClient();
  const jobsQuery = useQuery({
    queryKey: ["jobs", "history", status, offset],
    queryFn: () => getJobs({ status: status || undefined, limit: pageSize, offset }),
    refetchInterval: (query) =>
      query.state.data?.items.some((job) => isActiveJob(job.status)) ? 2500 : false,
  });
  const openMutation = useMutation({
    mutationFn: ({ jobId, target }: { jobId: number; target: OpenArtifactTarget }) =>
      openJobArtifact(jobId, target),
    onSuccess: (_result, variables) =>
      setNotice(`Opened ${variables.target.replaceAll("_", " ")} for job ${variables.jobId}.`),
    onError: (error) => setNotice(displayError(error)),
  });
  const cancelMutation = useMutation({
    mutationFn: cancelJob,
    onSuccess: async (job) => {
      setNotice(
        job.cancel_requested
          ? `Cancellation requested for job ${job.id}.`
          : `Job ${job.id} cancelled.`,
      );
      await queryClient.invalidateQueries({ queryKey: ["jobs"] });
    },
    onError: (error) => setNotice(displayError(error)),
  });
  const retryMutation = useMutation({
    mutationFn: retryJob,
    onSuccess: async (job) => {
      setNotice(`Retry created as job ${job.id}.`);
      setStatus("");
      setOffset(0);
      await queryClient.invalidateQueries({ queryKey: ["jobs"] });
    },
    onError: (error) => setNotice(displayError(error)),
  });

  useEffect(() => {
    for (const job of jobsQuery.data?.items ?? []) {
      const previous = seenStatuses.current.get(job.id);
      if (previous && previous !== job.status && notableStatuses.includes(job.status)) {
        setNotice(`Job ${job.id}: ${jobStatusLabels[job.status]}. ${job.message ?? ""}`.trim());
      }
      seenStatuses.current.set(job.id, job.status);
    }
  }, [jobsQuery.data?.items]);

  const result = jobsQuery.data;
  const counts = result?.counts ?? {};
  const activeCount = jobStatuses
    .filter(isActiveJob)
    .reduce((sum, jobStatus) => sum + (counts[jobStatus] ?? 0), 0);

  return (
    <main className="workspace-page">
      <div className="page-heading-row">
        <div>
          <h1>Editing jobs</h1>
          <p>Track CapCut work, recover interrupted jobs, and open the files attached to a job.</p>
        </div>
        <Link className="primary-link" to="/editing">
          Start editing
        </Link>
      </div>

      <section className="job-metrics" aria-label="Job totals">
        <div>
          <span>In progress</span>
          <strong>{activeCount}</strong>
        </div>
        <div>
          <span>Completed</span>
          <strong>{counts.COMPLETED ?? 0}</strong>
        </div>
        <div>
          <span>Needs attention</span>
          <strong>{counts.WAITING_FOR_USER ?? 0}</strong>
        </div>
        <div>
          <span>Failed</span>
          <strong>{counts.FAILED ?? 0}</strong>
        </div>
      </section>

      {notice && (
        <div className="job-notice" role="status" aria-live="polite">
          <span>{notice}</span>
          <button type="button" aria-label="Dismiss update" onClick={() => setNotice("")}>
            Dismiss
          </button>
        </div>
      )}

      <div className="job-toolbar">
        <label htmlFor="job-status-filter">Filter jobs</label>
        <select
          id="job-status-filter"
          value={status}
          onChange={(event) => {
            setStatus(event.target.value);
            setOffset(0);
          }}
        >
          <option value="">All statuses</option>
          {jobStatuses.map((jobStatus) => (
            <option key={jobStatus} value={jobStatus}>
              {jobStatusLabels[jobStatus]}
            </option>
          ))}
        </select>
        <button
          type="button"
          onClick={() => void jobsQuery.refetch()}
          disabled={jobsQuery.isFetching}
        >
          {jobsQuery.isFetching ? "Refreshing…" : "Refresh"}
        </button>
        <span className="muted">{result?.total ?? 0} matching jobs</span>
      </div>

      {jobsQuery.isPending && <p className="muted">Loading job history…</p>}
      {jobsQuery.isError && (
        <p className="inline-error" role="alert">
          {displayError(jobsQuery.error)}
        </p>
      )}
      {result && result.items.length === 0 && (
        <div className="empty-state">
          <h2>{result.total ? "No jobs on this page" : "No editing jobs yet"}</h2>
          <p>Jobs appear here after you choose a recording and press Start Editing.</p>
          <Link to="/editing">Choose a recording</Link>
        </div>
      )}
      {result && result.items.length > 0 && (
        <section className="job-list" aria-label="Editing job history">
          {result.items.map((job) => (
            <JobCard
              key={job.id}
              job={job}
              onOpen={(jobId, target) => openMutation.mutate({ jobId, target })}
              opening={openMutation.isPending}
              onCancel={(jobId) => cancelMutation.mutate(jobId)}
              cancelling={cancelMutation.isPending && cancelMutation.variables === job.id}
              onRetry={(jobId) => retryMutation.mutate(jobId)}
              retrying={retryMutation.isPending && retryMutation.variables === job.id}
            />
          ))}
        </section>
      )}

      {result && result.total > pageSize && (
        <nav className="pagination" aria-label="Job history pages">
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
