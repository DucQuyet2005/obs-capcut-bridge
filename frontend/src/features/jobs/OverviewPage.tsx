import { Link } from "@tanstack/react-router";
import { useQuery } from "@tanstack/react-query";
import { getExports, getJobs } from "../../services/api";
import { formatDate, isActiveJob, jobStatusLabels, lessonLabel } from "./jobFormat";

export function OverviewPage() {
  const jobsQuery = useQuery({
    queryKey: ["jobs", "overview"],
    queryFn: () => getJobs({ limit: 5 }),
    refetchInterval: (query) =>
      query.state.data?.items.some((job) => isActiveJob(job.status)) ? 3000 : false,
  });
  const exportsQuery = useQuery({
    queryKey: ["exports", "overview-count"],
    queryFn: () => getExports({ limit: 1 }),
  });
  const result = jobsQuery.data;
  const counts = result?.counts ?? {};
  const activeCount = Object.entries(counts).reduce((sum, [status, value]) => {
    return ["COMPLETED", "FAILED", "CANCELLED", "WAITING_FOR_USER"].includes(status)
      ? sum
      : sum + (value ?? 0);
  }, 0);

  return (
    <main className="workspace-page">
      <div className="page-heading-row">
        <div>
          <h1>Overview</h1>
          <p>Local workflow from OBS recordings through CapCut to verified exports.</p>
        </div>
        <Link className="primary-link" to="/editing">
          Start editing
        </Link>
      </div>
      <section className="job-metrics" aria-label="Workflow status">
        <div>
          <span>In progress</span>
          <strong>{activeCount}</strong>
        </div>
        <div>
          <span>Completed jobs</span>
          <strong>{counts.COMPLETED ?? 0}</strong>
        </div>
        <div>
          <span>Needs attention</span>
          <strong>{counts.WAITING_FOR_USER ?? 0}</strong>
        </div>
        <div>
          <span>Verified exports</span>
          <strong>{exportsQuery.data?.total ?? 0}</strong>
        </div>
      </section>
      <section className="overview-links" aria-label="Workflow pages">
        <Link to="/jobs">
          <strong>Editing jobs</strong>
          <span>Review progress, recover, cancel, or retry work.</span>
        </Link>
        <Link to="/exports">
          <strong>Verified exports</strong>
          <span>Open completed MP4 files and their folders.</span>
        </Link>
        <Link to="/recordings">
          <strong>Recordings</strong>
          <span>Choose a recent OBS recording.</span>
        </Link>
        <Link to="/templates">
          <strong>Templates</strong>
          <span>Manage reusable CapCut templates.</span>
        </Link>
      </section>
      <section className="overview-recent">
        <div className="page-heading-row">
          <div>
            <h2>Recent jobs</h2>
            <p>Newest first</p>
          </div>
          <Link to="/jobs">View history</Link>
        </div>
        {jobsQuery.isPending && <p className="muted">Loading recent jobs…</p>}
        {jobsQuery.isError && (
          <p className="inline-error" role="alert">
            {jobsQuery.error.message}
          </p>
        )}
        {result && result.items.length === 0 && (
          <div className="empty-state">
            <h3>No edits started yet</h3>
            <p>Choose a recording and reusable template to create your first job.</p>
            <Link to="/editing">Choose a recording</Link>
          </div>
        )}
        {result?.items.map((job) => (
          <article className="overview-job" key={job.id}>
            <div>
              <strong>
                {lessonLabel(job.text_values) ?? job.recording_name ?? `Job ${job.id}`}
              </strong>
              <span className={`job-status job-status-${job.status.toLowerCase()}`}>
                {jobStatusLabels[job.status]}
              </span>
              <p className="recording-meta">
                {job.message ?? ""} · {formatDate(job.created_at)}
              </p>
            </div>
            <progress aria-label={`Job ${job.id} progress`} max={100} value={job.progress} />
          </article>
        ))}
      </section>
    </main>
  );
}
