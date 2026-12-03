import { useEffect, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api } from "../api";
import { Crumbs, ErrorBox, StatusPill } from "../components/ui.jsx";

const TYPES = ".mp4,.mov,.avi,.mkv,.webm";
const MAX_MB = 500;

export default function ProjectDetail() {
  const { id } = useParams();
  const nav = useNavigate();
  const [project, setProject] = useState(null);
  const [videos, setVideos] = useState(null);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  const input = useRef(null);

  const load = () => {
    api.project(id).then(setProject).catch(setError);
    api.videos().then((all) => setVideos(all.filter((v) => v.project_id === id))).catch(setError);
  };
  useEffect(load, [id]);

  const upload = async (file) => {
    if (!file) return;
    setError(null);
    if (file.size > MAX_MB * 1024 * 1024) return setError(new Error(`File is larger than ${MAX_MB} MB.`));
    setBusy(true);
    try { const v = await api.uploadVideo(id, file); nav(`/videos/${v.id}`); }
    catch (err) { setError(err); setBusy(false); }
  };
  const remove = async (v) => {
    if (!window.confirm(`Delete "${v.original_name}" and its teasers?`)) return;
    try { await api.deleteVideo(v.id); load(); } catch (err) { setError(err); }
  };

  return (
    <>
      <Crumbs items={[["Projects", "/projects"], [project?.name || "…"]]} />
      <h1>{project?.name || "Project"}</h1>
      <ErrorBox error={error} />
      <div className="card dropzone"
        onDragOver={(e) => e.preventDefault()}
        onDrop={(e) => { e.preventDefault(); upload(e.dataTransfer.files[0]); }}>
        <h2>{busy ? "Uploading… this can take a moment" : "Drop a video here, or choose a file"}</h2>
        <div className="mut">.mp4 .mov .avi .mkv .webm, up to {MAX_MB} MB</div>
        <input ref={input} type="file" accept={TYPES} hidden onChange={(e) => upload(e.target.files[0])} />
        <p><button className="btn o" disabled={busy} onClick={() => input.current.click()}>Choose file</button></p>
      </div>
      <h2 style={{ marginTop: 24 }}>Videos in this project</h2>
      {videos === null ? <p className="mut">Loading…</p> : videos.length === 0 ? <p className="mut">No videos yet.</p> : (
        <div className="card"><table><thead><tr><th>File</th><th>Status</th><th>Progress</th><th /></tr></thead><tbody>
          {videos.map((v) => (
            <tr key={v.id}><td><Link to={`/videos/${v.id}`}>{v.original_name}</Link></td><td><StatusPill status={v.status} /></td><td>{v.progress_percentage}%</td>
              <td><button className="btn o sm" onClick={() => remove(v)}>Delete</button></td></tr>
          ))}</tbody></table></div>
      )}
    </>
  );
}
