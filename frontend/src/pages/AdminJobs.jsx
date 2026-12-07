import { useEffect, useState } from "react";
import { api } from "../api";
import Modal from "../components/Modal.jsx";
import { AdminNotice, AdminPager, AdminStat, CopyButton } from "../components/admin.jsx";
import { AlertIcon } from "../components/Icons.jsx";
import { ErrorBox, Progress, StatusPill } from "../components/ui.jsx";
import { fmtBytes, fmtDate, fmtDuration } from "../util";

const PAGE_SIZE = 10;

const TASK_LABELS = {
  video_processing: "Video processing",
  teaser_generation: "Teaser generation",
};

const FILTERS = [
  { key: "all", label: "All" },
  { key: "queued", label: "Queued" },
  { key: "running", label: "Running" },
  { key: "completed", label: "Completed" },
  { key: "failed", label: "Failed" },
  { key: "cancelled", label: "Cancelled" },
];

function taskLabel(job) {
  return TASK_LABELS[job.task_type] || job.task_type?.replace(/_/g, " ") || "Job";
}

function resourceLabel(job) {
  if (job.resource_label) return job.resource_label;
  if (job.resource_type) return job.resource_type;
  return "—";
}

function isActive(job) {
  return job.status === "queued" || job.status === "running";
}

function jobTiming(job) {
  const created = new Date(job.created_at);
  if (Number.isNaN(created.getTime())) return { date: "—", time: "—" };
  return {
    date: created.toLocaleDateString([], { day: "2-digit", month: "short", year: "numeric" }),
    time: created.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
  };
}

function DetailItem({ label, children }) {
  return (
    <div className="admin-detail-item">
      <span className="admin-detail-label">{label}</span>
      <div className="admin-detail-value">{children}</div>
    </div>
  );
}

function DetailSection({ title, children }) {
  return (
    <section className="admin-detail-section">
      <h4>{title}</h4>
      {children}
    </section>
  );
}

function LinkedResource({ job }) {
  const details = job.resource_details;
  if (!details) return null;

  if (details.kind === "video") {
    return (
      <DetailSection title="Linked Resource">
        <div className="admin-detail-grid-2">
          <DetailItem label="Video">{details.original_name || "—"}</DetailItem>
          <DetailItem label="Size">{fmtBytes(details.size_bytes)}</DetailItem>
          <DetailItem label="Dimensions">
            {details.width && details.height ? `${details.width} × ${details.height}` : "—"}
          </DetailItem>
          <DetailItem label="Duration">{fmtDuration(details.duration_seconds)}</DetailItem>
          <DetailItem label="Format">{details.mime_type || "—"}</DetailItem>
          <DetailItem label="Frame rate">{details.fps ? `${Number(Number(details.fps).toFixed(2))} fps` : "—"}</DetailItem>
        </div>
      </DetailSection>
    );
  }

  if (details.kind === "generation") {
    return (
      <DetailSection title="Linked Resource">
        <div className="admin-detail-grid-2">
          <DetailItem label="Source video">{details.video_name || "—"}</DetailItem>
          <DetailItem label="Launch date">{details.launch_date || "—"}</DetailItem>
        </div>
      </DetailSection>
    );
  }

  return null;
}

function AdvancedDetails({ job }) {
  const details = job.resource_details || {};
  const entries = [
    ["Task ID", job.task_id || "Not assigned"],
    ["Resource type", job.resource_type || "—"],
    ["Resource ID", job.resource_id || "—"],
  ];
  if (details.project_id) entries.push(["Project ID", details.project_id]);
  if (details.video_id) entries.push(["Video ID", details.video_id]);

  return (
    <details className="admin-advanced">
      <summary>Advanced details</summary>
      <div className="admin-advanced-body">
        <dl className="admin-detail admin-detail-grid">
          {entries.map(([label, value]) => (
            <div className="admin-detail-pair" key={label}>
              <dt>{label}</dt>
              <dd className="admin-break">{value}</dd>
            </div>
          ))}
        </dl>
        {job.metadata_json && Object.keys(job.metadata_json).length > 0 && (
          <>
            <h5>Metadata</h5>
            <pre className="admin-json">{JSON.stringify(job.metadata_json, null, 2)}</pre>
          </>
        )}
      </div>
    </details>
  );
}

export default function AdminJobs() {
  const [statusFilter, setStatusFilter] = useState("all");
  const [taskType, setTaskType] = useState("all");
  const [search, setSearch] = useState("");
  const [stuckOnly, setStuckOnly] = useState(false);
  const [page, setPage] = useState(1);
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [reload, setReload] = useState(0);
  const [notice, setNotice] = useState(null);

  const [detail, setDetail] = useState(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState(null);

  const [action, setAction] = useState(null);
  const [reason, setReason] = useState("Worker stopped responding.");
  const [actionBusy, setActionBusy] = useState(false);
  const [actionError, setActionError] = useState("");

  useEffect(() => {
    if (!notice) return undefined;
    const timer = setTimeout(() => setNotice(null), 5000);
    return () => clearTimeout(timer);
  }, [notice]);

  useEffect(() => {
    let active = true;
    setLoading(true);
    const timer = setTimeout(async () => {
      try {
        const result = await api.adminJobs({
          status: statusFilter,
          task_type: taskType,
          search: search.trim(),
          stuck_only: stuckOnly ? "true" : "",
          page,
          page_size: PAGE_SIZE,
        });
        if (!active) return;
        if (result.pages > 0 && page > result.pages) {
          setPage(result.pages);
          return;
        }
        setData(result);
        setError(null);
      } catch (err) {
        if (active) setError(err);
      } finally {
        if (active) setLoading(false);
      }
    }, search ? 300 : 0);
    return () => { active = false; clearTimeout(timer); };
  }, [statusFilter, taskType, search, stuckOnly, page, reload]);

  const items = data?.items || [];
  const counts = data?.counts || {};
  const totalJobs = Object.values(counts).reduce((sum, value) => sum + (Number(value) || 0), 0);
  const processing = (counts.queued || 0) + (counts.running || 0);

  const openDetail = async (job) => {
    setDetail({ job });
    setDetailLoading(true);
    setDetailError(null);
    try {
      const full = await api.adminJob(job.id);
      setDetail({ job: full });
    } catch (err) {
      setDetailError(err);
    } finally {
      setDetailLoading(false);
    }
  };

  const refresh = () => setReload((value) => value + 1);

  const beginAction = (job, kind, closeDetail = false) => {
    if (closeDetail) setDetail(null);
    setAction({ job, kind });
    setReason("Worker stopped responding.");
    setActionError("");
  };

  const confirmAction = async () => {
    if (!action) return;
    setActionBusy(true);
    setActionError("");
    try {
      if (action.kind === "retry") {
        await api.adminRetryJob(action.job.id);
        setNotice({ kind: "success", text: "The job was queued for another attempt." });
      } else if (action.kind === "cancel") {
        await api.adminCancelJob(action.job.id);
        setNotice({ kind: "success", text: "The job was cancelled." });
      } else {
        await api.adminMarkJobFailed(action.job.id, reason.trim());
        setNotice({ kind: "success", text: "The stuck job was marked as failed." });
      }
      setAction(null);
      setDetail(null);
      refresh();
    } catch (err) {
      setActionError(err.message);
    } finally {
      setActionBusy(false);
    }
  };

  const detailJob = detail?.job;

  return (
    <div className="admin-page">
      <div className="top">
        <div>
          <h1>Jobs</h1>
          <div className="mut">Monitor background tasks and resolve failures.</div>
        </div>
      </div>

      <AdminNotice notice={notice} />
      <ErrorBox error={error} />

      <div className="admin-stats admin-stats-4">
        <AdminStat label="Total jobs" value={totalJobs} hint="All task records" />
        <AdminStat
          label="Processing"
          value={processing}
          hint={`${counts.queued || 0} queued · ${counts.running || 0} running`}
          tone={processing ? "warn" : ""}
        />
        <AdminStat label="Completed" value={counts.completed || 0} hint="Finished successfully" tone="good" />
        <AdminStat
          label="Failed"
          value={counts.failed || 0}
          hint={counts.failed ? "Needs attention" : "No failures"}
          tone={counts.failed ? "warn" : ""}
        />
      </div>

      <div className="admin-toolbar">
        <div className="admin-filter-tabs" role="tablist" aria-label="Filter jobs by status">
          {FILTERS.map((filter) => (
            <button
              key={filter.key}
              type="button"
              role="tab"
              aria-selected={statusFilter === filter.key}
              className={statusFilter === filter.key ? "on" : ""}
              onClick={() => { setStatusFilter(filter.key); setPage(1); }}
            >
              {filter.label}
            </button>
          ))}
        </div>
        <select
          value={taskType}
          onChange={(event) => { setTaskType(event.target.value); setPage(1); }}
          aria-label="Filter jobs by task type"
        >
          <option value="all">All task types</option>
          <option value="video_processing">Video processing</option>
          <option value="teaser_generation">Teaser generation</option>
        </select>
        <div className="admin-search">
          <input
            type="search"
            value={search}
            onChange={(event) => { setSearch(event.target.value); setPage(1); }}
            placeholder="Search user or task"
            aria-label="Search jobs"
          />
        </div>
        <label className="admin-check">
          <input
            type="checkbox"
            checked={stuckOnly}
            onChange={(event) => { setStuckOnly(event.target.checked); setPage(1); }}
          />
          Stuck only
        </label>
        {data?.stuck_count > 0 && <span className="pill warn">{data.stuck_count} stuck</span>}
      </div>

      <div className="card admin-table-card">
        <table className="admin-table admin-jobs-table admin-responsive">
          <thead>
            <tr>
              <th>Job Name</th>
              <th>User</th>
              <th>Status</th>
              <th>Progress</th>
              <th>Created Date</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            {items.map((job) => (
              <tr key={job.id} className={job.is_stuck ? "admin-row-warn" : ""}>
                <td data-label="Job Name">
                  <div className="admin-job-cell">
                    <b>{taskLabel(job)}</b>
                    {resourceLabel(job) !== "—" && (
                      <small className="mut" title={resourceLabel(job)}>{resourceLabel(job)}</small>
                    )}
                  </div>
                </td>
                <td data-label="User">
                  <div className="admin-user-name">
                    <b>{job.owner_name}</b>
                    <small title={job.owner_email}>{job.owner_email}</small>
                  </div>
                </td>
                <td data-label="Status">
                  <div className="admin-status-stack">
                    <StatusPill status={job.status} />
                    {job.is_stuck && <span className="pill warn">Stuck</span>}
                  </div>
                </td>
                <td data-label="Progress">
                  <div className="admin-progress-cell">
                    <Progress value={job.progress_percentage} />
                    <small className="mut">{job.progress_percentage}%</small>
                  </div>
                </td>
                <td data-label="Created">
                  <div className="admin-timing-cell">
                    <span>{jobTiming(job).date}</span>
                    <small className="mut">{jobTiming(job).time}</small>
                  </div>
                </td>
                <td data-label="Actions">
                  <div className="admin-actions">
                    <button className="btn o sm" onClick={() => openDetail(job)}>View</button>
                  </div>
                </td>
              </tr>
            ))}
            {!loading && items.length === 0 && (
              <tr>
                <td colSpan={6}>
                  <div className="admin-empty mut">
                    {stuckOnly ? "No stuck jobs right now." : "No jobs match these filters."}
                  </div>
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      <AdminPager
        page={page}
        pages={data?.pages || 0}
        total={data?.total || 0}
        pageSize={data?.page_size || PAGE_SIZE}
        loading={loading}
        onPage={setPage}
        noun="job"
      />

      {detail && detailJob && (
        <Modal
          title="Job details"
          wide
          onClose={() => setDetail(null)}
          footer={(
            <>
              {detailJob.status === "failed" && (
                <button
                  type="button"
                  className="btn o sm"
                  onClick={() => beginAction(detailJob, "retry", true)}
                >
                  Retry
                </button>
              )}
              {isActive(detailJob) && (
                <button
                  type="button"
                  className="btn o sm danger"
                  onClick={() => beginAction(detailJob, "cancel", true)}
                >
                  Cancel
                </button>
              )}
              {detailJob.is_stuck && (
                <button
                  type="button"
                  className="btn o sm danger"
                  onClick={() => beginAction(detailJob, "mark-failed", true)}
                >
                  Mark failed
                </button>
              )}
              <button type="button" className="btn o sm" onClick={() => setDetail(null)}>Close</button>
            </>
          )}
        >
          <ErrorBox error={detailError} />
          {detailLoading && <p className="mut small">Refreshing job details…</p>}

          <div className="admin-job-detail-head">
            <div>
              <h3>{taskLabel(detailJob)}</h3>
              <div className="admin-job-id">
                <span className="admin-detail-label">Job ID</span>
                <code>{detailJob.id}</code>
                <CopyButton value={detailJob.id} label="job ID" />
              </div>
            </div>
            <div className="admin-status-stack">
              <StatusPill status={detailJob.status} />
              {detailJob.is_stuck && <span className="pill warn">Stuck</span>}
            </div>
          </div>

          <DetailSection title="Job Information">
            <div className="admin-detail-grid-2">
              <DetailItem label="Account">
                <b>{detailJob.owner_name}</b>
                <span className="mut small">{detailJob.owner_email}</span>
              </DetailItem>
              <DetailItem label="Task type">{taskLabel(detailJob)}</DetailItem>
              <DetailItem label="Resource name">{resourceLabel(detailJob)}</DetailItem>
              <DetailItem label="Progress">
                <div className="admin-progress-row">
                  <Progress value={detailJob.progress_percentage} />
                  <b>{detailJob.progress_percentage}%</b>
                </div>
              </DetailItem>
            </div>
          </DetailSection>

          <DetailSection title="Timing">
            <div className="admin-detail-grid-2">
              <DetailItem label="Created">{fmtDate(detailJob.created_at)}</DetailItem>
              <DetailItem label="Started">
                {detailJob.started_at ? fmtDate(detailJob.started_at) : "Not started"}
              </DetailItem>
              <DetailItem label="Completed">
                {detailJob.completed_at ? fmtDate(detailJob.completed_at) : "—"}
              </DetailItem>
              <DetailItem label="Duration">{fmtDuration(detailJob.duration_seconds)}</DetailItem>
            </div>
          </DetailSection>

          <LinkedResource job={detailJob} />

          {detailJob.error_message && (
            <div className="err-box" role="alert">{detailJob.error_message}</div>
          )}

          <AdvancedDetails job={detailJob} />
        </Modal>
      )}

      {action && (
        <Modal
          title={
            action.kind === "retry"
              ? "Retry job"
              : action.kind === "cancel"
                ? "Cancel job"
                : "Mark stuck job as failed"
          }
          onClose={() => { if (!actionBusy) setAction(null); }}
          footer={(
            <>
              <button type="button" className="btn o sm" onClick={() => setAction(null)} disabled={actionBusy}>
                Keep job
              </button>
              <button
                type="button"
                className={`btn sm ${action.kind === "retry" ? "" : "danger-solid"}`}
                onClick={confirmAction}
                disabled={actionBusy || (action.kind === "mark-failed" && reason.trim().length < 3)}
              >
                {actionBusy
                  ? "Working…"
                  : action.kind === "retry"
                    ? "Retry job"
                    : action.kind === "cancel"
                      ? "Cancel job"
                      : "Mark as failed"}
              </button>
            </>
          )}
        >
          <p className="mut">
            <b>{taskLabel(action.job)}</b> for {action.job.owner_name}
          </p>
          {action.kind === "retry" && (
            <p>
              The previous outputs are removed and the job is queued again. This needs a running
              Celery worker, and the account's storage limit still applies.
            </p>
          )}
          {action.kind === "cancel" && (
            <p className="admin-danger-note">
              <AlertIcon size={20} />
              <span>
                Cancel this {action.job.status} job? The worker is asked to stop and the linked
                resource is marked cancelled. This cannot be undone, but a failed job can be retried.
              </span>
            </p>
          )}
          {action.kind === "mark-failed" && (
            <>
              <p className="admin-danger-note">
                <AlertIcon size={20} />
                <span>
                  Only use this when the job is genuinely stuck. It marks the job and its linked
                  resource as failed so it can be retried safely.
                </span>
              </p>
              <label htmlFor="admin-job-reason">Reason shown to the user</label>
              <input
                id="admin-job-reason"
                value={reason}
                maxLength={500}
                onChange={(event) => { setReason(event.target.value); setActionError(""); }}
                autoFocus
              />
            </>
          )}
          {actionError && <div className="err-box" role="alert">{actionError}</div>}
        </Modal>
      )}
    </div>
  );
}
