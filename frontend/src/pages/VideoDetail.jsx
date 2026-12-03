import { useEffect, useState } from "react";
import { Link, useLocation, useNavigate, useParams } from "react-router-dom";
import { api } from "../api";
import { Crumbs, ErrorBox, Progress, StatusPill } from "../components/ui.jsx";
import TeaserForm from "../components/TeaserForm.jsx";
import { usePoll } from "../util";

const done = (v) => v.status === "completed" || v.status === "failed";

function Stages({ v }) {
  const ok = v.status === "completed";
  const items = [
    ["Uploaded", true],
    ["12 frames scored", ok || v.progress_percentage >= 55],
    ["Product cut out", ok],
    ["Ready", ok],
  ];
  return <div className="row wrap">{items.map(([l, d]) => <span key={l} className={`pill ${d ? "ok" : ""}`}>{d ? "✓ " : ""}{l}</span>)}</div>;
}

export default function VideoDetail() {
  const { id } = useParams();
  const nav = useNavigate();
  const { state } = useLocation();
  const { data: video, error } = usePoll(() => api.video(id), [id], { until: done });
  const [frames, setFrames] = useState(null);
  const [product, setProduct] = useState(null);
  const [gens, setGens] = useState(null);
  const ready = video?.status === "completed";

  useEffect(() => {
    api.generations().then((all) => setGens(all.filter((g) => g.video_id === id))).catch(() => setGens([]));
  }, [id]);
  useEffect(() => {
    if (!ready) return;
    api.frames(id).then(setFrames).catch(() => setFrames([]));
    api.product(id).then(setProduct).catch(() => {});
  }, [ready, id]);

  if (!video) return <><ErrorBox error={error} />{!error && <p className="mut">Loading…</p>}</>;
  const sel = frames?.find((f) => f.selected);

  return (
    <>
      <Crumbs items={[["Projects", "/projects"], ["Project", `/projects/${video.project_id}`], [video.original_name]]} />
      <h1>Product video</h1>
      <div className="card">
        <div className="top tight"><h2 style={{ margin: 0 }}>{video.original_name}</h2><StatusPill status={video.status} /></div>
        <Progress value={video.progress_percentage} />
        <p className="mut">
          {video.status === "failed" ? "Processing failed." : ready ? "Processing complete." : `${video.progress_percentage}% complete. The first run can take a few minutes while the model loads.`}
        </p>
        {video.error_message && <ErrorBox error={new Error(video.error_message)} />}
        <Stages v={video} />
      </div>

      {ready && (
        <>
          <div className="card" style={{ marginTop: 16 }}>
            <h2>Automatically selected frame</h2>
            {frames === null ? <p className="mut">Loading frame details…</p> : !sel ? <p className="mut">Frame details are not available.</p> : <p className="mut">Frame {sel.frame_index} at {sel.timestamp_seconds.toFixed(2)} s was chosen (quality {sel.quality_score.toFixed(3)}, product margin {sel.product_visibility_score.toFixed(3)}).</p>}
            {product && <p className="mut">Isolated product: {product.width} x {product.height} px ({product.isolation_method}). It is reused for every teaser of this video.</p>}
          </div>
          <h2 style={{ marginTop: 24 }}>Create a teaser</h2>
          <TeaserForm videoId={id} prefill={state?.prefill} onCreated={(g) => nav(`/teasers/${g.id}`)} />
        </>
      )}

      {gens && gens.length > 0 && (
        <>
          <h2 style={{ marginTop: 24 }}>Teasers from this video</h2>
          <div className="card"><table><thead><tr><th>Launch date</th><th>Status</th><th>Created</th></tr></thead><tbody>
            {gens.map((g) => <tr key={g.id}><td><Link to={`/teasers/${g.id}`}>{g.launch_date}</Link></td><td><StatusPill status={g.status} /></td><td>{new Date(g.created_at).toLocaleString()}</td></tr>)}
          </tbody></table></div>
        </>
      )}
    </>
  );
}
