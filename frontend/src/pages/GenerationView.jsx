import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api } from "../api";
import { Crumbs, ErrorBox, Progress, StatusPill } from "../components/ui.jsx";
import { badgeDate, fmtDMY, usePoll } from "../util";

const done = (g) => g.status === "completed" || g.status === "failed";

export default function GenerationView() {
  const { id } = useParams();
  const nav = useNavigate();
  const { data: g, error } = usePoll(() => api.generation(id), [id], { interval: 2000, until: done });
  const [image, setImage] = useState(null);
  const [src, setSrc] = useState(null);
  const [dlError, setDlError] = useState(null);
  const completed = g?.status === "completed";

  useEffect(() => {
    if (!completed) return;
    let url;
    (async () => {
      try {
        const list = await api.images(id);
        if (!list.length) return;
        setImage(list[0]);
        url = URL.createObjectURL(await api.imageBlob(list[0].id)); // authenticated fetch, shown via object URL
        setSrc(url);
      } catch (e) { setDlError(e); }
    })();
    return () => url && URL.revokeObjectURL(url);
  }, [completed, id]);

  const download = () => {
    const a = document.createElement("a");
    a.href = src; a.download = `teaser-${id}.png`; a.click();
  };
  const remove = async () => {
    if (!window.confirm("Delete this teaser?")) return;
    try { await api.deleteGeneration(id); nav("/teasers"); } catch (e) { setDlError(e); }
  };

  if (!g) return <><ErrorBox error={error} />{!error && <p className="mut">Loading…</p>}</>;
  return (
    <>
      <Crumbs items={[["Teasers", "/teasers"], [fmtDMY(g.launch_date)]]} />
      <div className="top"><h1>{completed ? "Your teaser is ready" : g.status === "failed" ? "Teaser failed" : "Generating your teaser…"}</h1><StatusPill status={g.status} /></div>
      {!done(g) && <div className="card"><Progress value={g.progress_percentage} /><p className="mut">{g.progress_percentage}% · {g.metadata_json?.stage || g.status}</p></div>}
      {g.error_message && <ErrorBox error={new Error(g.error_message)} />}
      <ErrorBox error={dlError} />
      {completed && (
        <div className="row wrap">
          <div>{src ? <img className="result" src={src} alt="Generated teaser" width="324" height="405" /> : <div className="tz skel" />}</div>
          <div className="grow">
            <div className="card">
              <h2>Details</h2>
              <p className="mut">{image ? `${image.width} x ${image.height} px, ${image.mime_type}` : "Loading image…"}</p>
              <p className="mut">Launch date {badgeDate(g.launch_date)}</p>
              <p className="mut">Colours {g.primary_color} / {g.secondary_color}</p>
              <p className="mut">The isolated product from the video was reused.</p>
              <div className="row wrap">
                <button className="btn" disabled={!src} onClick={download}>Download PNG</button>
                <button className="btn o" onClick={() => nav(`/videos/${g.video_id}`, { state: { prefill: g } })}>Create another variation</button>
                <button className="btn o" onClick={remove}>Delete</button>
              </div>
            </div>
            <p className="mut small">Back to the <Link to={`/videos/${g.video_id}`}>video</Link>.</p>
          </div>
        </div>
      )}
    </>
  );
}
