import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import { useAuth } from "../auth.jsx";
import { ErrorBox, Progress, StatusPill } from "../components/ui.jsx";
import { fmtDate, fmtDMY, usePoll } from "../util";

const isDone = (x) => x.status === "completed" || x.status === "failed";
const newest = (a, b) => new Date(b.created_at) - new Date(a.created_at);

// Loads the real teaser image (authenticated) for completed teasers.
function Thumb({ g }) {
  const [src, setSrc] = useState(null);
  useEffect(() => {
    if (g.status !== "completed") return;
    let url, stop = false;
    (async () => {
      try {
        const list = await api.images(g.id);
        if (!list.length || stop) return;
        const u = URL.createObjectURL(await api.imageBlob(list[0].id));
        if (stop) return URL.revokeObjectURL(u);
        url = u; setSrc(u);
      } catch { /* placeholder stays */ }
    })();
    return () => { stop = true; if (url) URL.revokeObjectURL(url); };
  }, [g.id, g.status]);
  return src ? <img className="thumb" src={src} alt={`Teaser for ${g.launch_date}`} /> : <div className="thumb ph">{g.status}</div>;
}

export default function Dashboard() {
  const { user } = useAuth();
  const { data, error } = usePoll(async () => {
    const [projects, videos, generations] = await Promise.all([api.projects(), api.videos(), api.generations()]);
    return { projects, videos, generations };
  }, [], { interval: 5000 });

  const first = user.full_name.split(" ")[0];
  if (!data) return <><h1>Dashboard</h1><ErrorBox error={error} />{!error && <p className="mut">Loading…</p>}</>;

  const { projects, videos, generations } = data;
  const activeVideos = videos.filter((v) => !isDone(v));
  const activeGens = generations.filter((g) => !isDone(g));
  const failed = [...videos, ...generations].filter((x) => x.status === "failed");
  const doneTeasers = generations.filter((g) => g.status === "completed");
  const active = activeVideos.length + activeGens.length;
  const projectName = (id) => projects.find((p) => p.id === id)?.name || "Project";

  return (
    <>
      <div className="top">
        <div><h1>Welcome back, {first}</h1><div className="mut">Here is what is happening with your launches.</div></div>
        <Link className="btn" to="/projects" state={{ openNew: true }}>New project</Link>
      </div>
      <ErrorBox error={error} />

      <div className="stats">
        <Link to="/projects" className="card stat"><span className="mut">Projects</span><b>{projects.length}</b></Link>
        <Link to="/videos" className="card stat"><span className="mut">Videos</span><b>{videos.length}</b></Link>
        <Link to="/teasers" className="card stat"><span className="mut">Teasers ready</span><b>{doneTeasers.length}</b></Link>
        <Link to="/jobs" className={`card stat ${active ? "hl" : ""}`}><span>{active ? "In progress" : "Nothing running"}</span><b>{active}</b></Link>
      </div>

      {projects.length === 0 && (
        <div className="card empty">
          <h2>Start your first launch teaser</h2>
          <div className="mut">1. Create a project &nbsp;·&nbsp; 2. Upload a product video &nbsp;·&nbsp; 3. Pick colours and generate</div>
          <p><Link className="btn" to="/projects" state={{ openNew: true }}>Create a project</Link></p>
        </div>
      )}

      {(active > 0 || failed.length > 0) && (
        <>
          <h2 className="sect">Needs attention</h2>
          <div className="card">
            <table><tbody>
              {activeVideos.map((v) => (
                <tr key={v.id}><td><Link to={`/videos/${v.id}`}>{v.original_name}</Link><div className="mut small">Video processing · {projectName(v.project_id)}</div></td>
                  <td style={{ minWidth: 140 }}><Progress value={v.progress_percentage} /></td><td>{v.progress_percentage}%</td><td><StatusPill status={v.status} /></td></tr>
              ))}
              {activeGens.map((g) => (
                <tr key={g.id}><td><Link to={`/teasers/${g.id}`}>Teaser · {fmtDMY(g.launch_date)}</Link><div className="mut small">Generating</div></td>
                  <td style={{ minWidth: 140 }}><Progress value={g.progress_percentage} /></td><td>{g.progress_percentage}%</td><td><StatusPill status={g.status} /></td></tr>
              ))}
              {failed.map((x) => (
                <tr key={x.id}><td><Link to={x.original_name ? `/videos/${x.id}` : `/teasers/${x.id}`}>{x.original_name || `Teaser · ${fmtDMY(x.launch_date)}`}</Link><div className="mut small">{x.error_message || "Failed"}</div></td>
                  <td /><td /><td><StatusPill status="failed" /></td></tr>
              ))}
            </tbody></table>
          </div>
        </>
      )}

      {generations.length > 0 && (
        <>
          <div className="top tight sect"><h2 style={{ margin: 0 }}>Recent teasers</h2><Link to="/teasers">View all</Link></div>
          <div className="thumbs">
            {[...generations].sort(newest).slice(0, 5).map((g) => (
              <Link key={g.id} to={`/teasers/${g.id}`} className="card thumbcard">
                <Thumb g={g} />
                <div className="thumbmeta"><b>{fmtDMY(g.launch_date)}</b><StatusPill status={g.status} /></div>
              </Link>
            ))}
          </div>
        </>
      )}

      {videos.length > 0 && (
        <>
          <div className="top tight sect"><h2 style={{ margin: 0 }}>Recent videos</h2><Link to="/videos">View all</Link></div>
          <div className="card"><table><thead><tr><th>File</th><th>Project</th><th>Status</th><th>Uploaded</th></tr></thead><tbody>
            {[...videos].sort(newest).slice(0, 5).map((v) => (
              <tr key={v.id}><td><Link to={`/videos/${v.id}`}>{v.original_name}</Link></td><td>{projectName(v.project_id)}</td><td><StatusPill status={v.status} /></td><td>{fmtDate(v.created_at)}</td></tr>
            ))}
          </tbody></table></div>
        </>
      )}
    </>
  );
}
