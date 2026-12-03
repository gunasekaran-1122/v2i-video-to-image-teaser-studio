import { api } from "../api";
import { ErrorBox, Progress, StatusPill } from "../components/ui.jsx";
import { fmtDate, usePoll } from "../util";

export default function Jobs() {
  const { data, error } = usePoll(() => api.jobs(), [], { interval: 4000 });
  return (
    <>
      <h1>Jobs</h1><ErrorBox error={error} />
      {!data ? <p className="mut">Loading…</p> : data.length === 0 ? <p className="mut">No jobs yet.</p> : (
        <div className="card"><table><thead><tr><th>Type</th><th>Status</th><th>Progress</th><th>Created</th><th>Error</th></tr></thead><tbody>
          {data.map((j) => <tr key={j.id}><td>{j.task_type}</td><td><StatusPill status={j.status} /></td><td style={{ minWidth: 120 }}><Progress value={j.progress_percentage} /></td><td>{fmtDate(j.created_at)}</td><td>{j.error_message || ""}</td></tr>)}
        </tbody></table></div>
      )}
    </>
  );
}
