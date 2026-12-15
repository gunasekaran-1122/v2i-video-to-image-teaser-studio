import { useEffect, useRef, useState } from "react";
import { api } from "../api";
import Modal from "../components/Modal.jsx";
import { ErrorBox, StatusPill } from "../components/ui.jsx";
import { fmtDate } from "../util";

export default function Videos() {
  const [items, setItems] = useState(null);
  const [projects, setProjects] = useState([]);
  const [error, setError] = useState(null);
  const [player, setPlayer] = useState(null);
  const playerUrl = useRef(null);
  const requestId = useRef(0);

  useEffect(() => { api.videos().then(setItems).catch(setError); }, []);
  useEffect(() => { api.projects().then(setProjects).catch(() => setProjects([])); }, []);
  useEffect(() => () => {
    requestId.current += 1;
    if (playerUrl.current) URL.revokeObjectURL(playerUrl.current);
  }, []);

  const projectById = new Map(projects.map((p) => [p.id, p]));
  const projectName = (id) => projectById.get(id)?.name || "";

  const closePlayer = () => {
    requestId.current += 1;
    if (playerUrl.current) { URL.revokeObjectURL(playerUrl.current); playerUrl.current = null; }
    setPlayer(null);
  };

  const openPlayer = async (video) => {
    const id = ++requestId.current;
    if (playerUrl.current) { URL.revokeObjectURL(playerUrl.current); playerUrl.current = null; }
    setPlayer({ video, loading: true, error: null });
    try {
      const blob = await api.videoBlob(video.id);
      if (requestId.current !== id) return;
      const url = URL.createObjectURL(blob);
      playerUrl.current = url;
      setPlayer({ video, src: url, loading: false, error: null });
    } catch (e) {
      if (requestId.current === id) setPlayer({ video, loading: false, error: e });
    }
  };

  return (
    <>
      <h1>Videos</h1><ErrorBox error={error} />
      {items === null ? <p className="mut">Loading…</p> : items.length === 0 ? <p className="mut">No videos yet. Open a project to upload one.</p> : (
        <div className="card"><table><thead><tr><th>Project Name</th><th>File</th><th>Status</th><th>Uploaded</th></tr></thead><tbody>
          {items.map((v) => {
            const name = projectName(v.project_id);
            return (
              <tr key={v.id}>
                <td>{name ? <button type="button" className="linkbtn" onClick={() => openPlayer(v)}>{name}</button> : <span className="mut">—</span>}</td>
                <td>{v.original_name}</td>
                <td><StatusPill status={v.status} /></td>
                <td>{fmtDate(v.created_at)}</td>
              </tr>
            );
          })}
        </tbody></table></div>
      )}
      {player && (
        <Modal title={projectName(player.video.project_id) || "Video"} onClose={closePlayer} media>
          {player.loading && <p className="mut">Loading video…</p>}
          <ErrorBox error={player.error} />
          {player.src && (
            <div className="modal-media-frame">
              <video controls autoPlay playsInline src={player.src} />
            </div>
          )}
          <p className="mut small modal-media-caption">{player.video.original_name}</p>
        </Modal>
      )}
    </>
  );
}
