import { useEffect, useState } from "react";
import { api } from "../api";
import { AdminStat } from "../components/admin.jsx";
import { ErrorBox } from "../components/ui.jsx";
import { fmtDay } from "../util";

function labelFor(index, length) {
  const every = length <= 10 ? 1 : 5;
  return index % every === 0 || index === length - 1;
}

function BarChart({ data, valueKey = "value", title, tone = "orange" }) {
  const values = data.map((item) => Number(item[valueKey] || 0));
  const max = Math.max(1, ...values);
  return (
    <div className="admin-chart" role="img" aria-label={title}>
      <div className="admin-chart-scale"><span>{max}</span><span>0</span></div>
      <div className="admin-chart-bars">
        {data.map((item, index) => {
          const value = Number(item[valueKey] || 0);
          return (
            <div
              className="admin-chart-col"
              key={item.date}
              title={`${fmtDay(item.date)}: ${value}`}
            >
              <div className="admin-chart-track">
                <i
                  className={`admin-chart-bar ${tone}`}
                  style={{ height: value ? `${Math.max(4, (value / max) * 100)}%` : 0 }}
                />
              </div>
              <span className="admin-chart-label">
                {labelFor(index, data.length) ? fmtDay(item.date) : ""}
              </span>
            </div>
          );
        })}
      </div>
    </div>
  );
}

function GenerationChart({ data, title }) {
  const max = Math.max(1, ...data.map((item) => item.total));
  return (
    <div className="admin-chart" role="img" aria-label={title}>
      <div className="admin-chart-scale"><span>{max}</span><span>0</span></div>
      <div className="admin-chart-bars">
        {data.map((item, index) => {
          const other = Math.max(0, item.total - item.completed - item.failed);
          return (
            <div
              className="admin-chart-col"
              key={item.date}
              title={`${fmtDay(item.date)} — ${item.total} total, ${item.completed} completed, ${item.failed} failed`}
            >
              <div className="admin-chart-track admin-chart-stack">
                <i
                  className="admin-chart-bar fail"
                  style={{ height: item.failed ? `${Math.max(3, (item.failed / max) * 100)}%` : 0 }}
                />
                <i
                  className="admin-chart-bar ok"
                  style={{ height: item.completed ? `${Math.max(3, (item.completed / max) * 100)}%` : 0 }}
                />
                <i
                  className="admin-chart-bar other"
                  style={{ height: other ? `${Math.max(3, (other / max) * 100)}%` : 0 }}
                />
              </div>
              <span className="admin-chart-label">
                {labelFor(index, data.length) ? fmtDay(item.date) : ""}
              </span>
            </div>
          );
        })}
      </div>
    </div>
  );
}

// Projects are not part of the analytics response. Count the distinct projects
// behind real video-processing jobs using the existing admin job endpoints.
async function loadProjectCount() {
  const projectIds = new Set();
  let page = 1;
  let pages = 1;
  do {
    const result = await api.adminJobs({
      task_type: "video_processing",
      page,
      page_size: 100,
    });
    const jobsByResource = new Map();
    (result.items || []).forEach((job) => {
      if (job.resource_type === "video" && job.resource_id && !jobsByResource.has(job.resource_id)) {
        jobsByResource.set(job.resource_id, job.id);
      }
    });
    const details = await Promise.all(
      [...jobsByResource.values()].map((id) => api.adminJob(id).catch(() => null)),
    );
    details.forEach((detail) => {
      const projectId = detail?.resource_details?.project_id;
      if (projectId) projectIds.add(projectId);
    });
    pages = result.pages || 1;
    page += 1;
  } while (page <= pages);
  return projectIds.size;
}

export default function AdminAnalytics() {
  const [days, setDays] = useState(30);
  const [data, setData] = useState(null);
  const [projectCount, setProjectCount] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    let active = true;
    api.adminAnalytics(days)
      .then((result) => {
        if (!active) return;
        setData(result);
        setError(null);
      })
      .catch((err) => { if (active) setError(err); });
    return () => { active = false; };
  }, [days]);

  useEffect(() => {
    let active = true;
    setProjectCount(null);
    loadProjectCount()
      .then((count) => { if (active) setProjectCount(count); })
      .catch(() => { if (active) setProjectCount("error"); });
    return () => { active = false; };
  }, []);

  const summary = data?.summary;

  return (
    <div className="admin-page">
      <div className="top">
        <div>
          <h1>Analytics</h1>
          <div className="mut">Live activity across accounts, projects, videos, and generations.</div>
        </div>
        <div className="admin-top-actions">
          <select
            value={days}
            onChange={(event) => setDays(Number(event.target.value))}
            aria-label="Analytics period"
          >
            <option value={7}>Last 7 days</option>
            <option value={30}>Last 30 days</option>
            <option value={90}>Last 90 days</option>
          </select>
        </div>
      </div>

      <ErrorBox error={error} />
      {!data && !error && <p className="mut">Loading analytics…</p>}

      {summary && (
        <>
          <div className="admin-stats admin-stats-4">
            <AdminStat
              label="Total users"
              value={summary.total_users}
              hint={`${summary.new_users} new in ${data.period_days} days`}
            />
            <AdminStat
              label="Total projects"
              value={projectCount === null ? "…" : projectCount === "error" ? "—" : projectCount}
              hint={
                projectCount === null
                  ? "Loading projects"
                  : projectCount === "error"
                    ? "Unavailable"
                    : "With uploaded videos"
              }
            />
            <AdminStat
              label="Videos processed"
              value={summary.total_videos}
              hint={`${summary.completed_videos} completed · ${summary.failed_videos} failed`}
            />
            <AdminStat
              label="Successful generations"
              value={summary.completed_generations}
              hint={`${summary.total_generations} generation${summary.total_generations === 1 ? "" : "s"} total`}
              tone={summary.completed_generations ? "good" : ""}
            />
          </div>

          <div className="admin-chart-grid">
            <section className="card admin-chart-card">
              <div className="admin-chart-head">
                <div>
                  <h2>Daily Registrations</h2>
                  <p className="mut small">New accounts created each day.</p>
                </div>
                <span className="pill ok">{summary.new_users} in period</span>
              </div>
              <BarChart data={data.daily_registrations} title="Daily registrations" />
            </section>

            <section className="card admin-chart-card">
              <div className="admin-chart-head">
                <div>
                  <h2>Generation Statistics</h2>
                  <p className="mut small">Generation runs started each day, split by result.</p>
                </div>
                <div className="admin-legend">
                  <span><i className="ok" /> Completed</span>
                  <span><i className="fail" /> Failed</span>
                  <span><i className="other" /> Other</span>
                </div>
              </div>
              <GenerationChart data={data.daily_generations} title="Generation statistics" />
            </section>
          </div>

          <section className="card admin-chart-card admin-chart-wide">
            <div className="admin-chart-head">
              <div>
                <h2>Daily Video Uploads</h2>
                <p className="mut small">Videos added to projects each day.</p>
              </div>
              <span className="pill">
                {data.daily_videos.reduce((sum, item) => sum + item.value, 0)} in period
              </span>
            </div>
            <BarChart data={data.daily_videos} title="Daily video uploads" tone="dark" />
          </section>
        </>
      )}
    </div>
  );
}
