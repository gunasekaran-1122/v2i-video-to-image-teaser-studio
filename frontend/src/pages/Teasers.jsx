import { useEffect, useRef, useState } from "react";
import { api } from "../api";
import Modal from "../components/Modal.jsx";
import { ErrorBox, StatusPill } from "../components/ui.jsx";
import { fmtDate, fmtDMY } from "../util";

// The teasers table shows launch dates as DD-MM-YYYY.
const launchDate = fmtDMY;

export default function Teasers() {
  const [items, setItems] = useState(null);
  const [projects, setProjects] = useState([]);
  const [videos, setVideos] = useState([]);
  const [error, setError] = useState(null);
  const [viewer, setViewer] = useState(null);
  const previewUrl = useRef(null);
  const requestId = useRef(0);

  useEffect(() => { api.generations().then(setItems).catch(setError); }, []);
  useEffect(() => {
    api.projects().then(setProjects).catch(() => setProjects([]));
    api.videos().then(setVideos).catch(() => setVideos([]));
  }, []);
  useEffect(() => () => {
    requestId.current += 1;
    if (previewUrl.current) URL.revokeObjectURL(previewUrl.current);
  }, []);

  const projectById = new Map(projects.map((p) => [p.id, p]));
  const videoById = new Map(videos.map((v) => [v.id, v]));
  const projectName = (generation) => {
    const video = videoById.get(generation.video_id);
    return projectById.get(video?.project_id)?.name || "";
  };

  const revokePreview = () => {
    if (previewUrl.current) {
      URL.revokeObjectURL(previewUrl.current);
      previewUrl.current = null;
    }
  };

  const closeViewer = () => {
    requestId.current += 1;
    revokePreview();
    setViewer(null);
  };

  const openTeaser = async (generation) => {
    const id = ++requestId.current;
    revokePreview();
    if (generation.status !== "completed") {
      setViewer({
        generation,
        loading: false,
        error: { message: `The teaser image is not available yet (status: ${generation.status}).` },
      });
      return;
    }
    setViewer({ generation, loading: true, error: null });
    try {
      const images = await api.images(generation.id);
      if (requestId.current !== id) return;
      if (!images.length) throw new Error("No teaser image is available for this generation.");
      const blob = await api.imageBlob(images[0].id);
      if (requestId.current !== id) return;
      const url = URL.createObjectURL(blob);
      previewUrl.current = url;
      setViewer({ generation, src: url, loading: false, error: null });
    } catch (e) {
      if (requestId.current === id) setViewer({ generation, loading: false, error: e });
    }
  };

  return (
    <>
      <h1>Teasers</h1><ErrorBox error={error} />
      {items === null ? <p className="mut">Loading…</p> : items.length === 0 ? <p className="mut">No teasers yet. Process a video, then create one.</p> : (
        <div className="card"><table><thead><tr><th>Project Name</th><th>Launch date</th><th>Contact</th><th>Status</th><th>Created</th></tr></thead><tbody>
          {items.map((g) => {
            const name = projectName(g);
            return (
              <tr key={g.id}>
                <td>{name ? <button type="button" className="linkbtn" onClick={() => openTeaser(g)}>{name}</button> : <span className="mut">—</span>}</td>
                <td>{launchDate(g.launch_date)}</td>
                <td>{g.contact_email}</td>
                <td><StatusPill status={g.status} /></td>
                <td>{fmtDate(g.created_at)}</td>
              </tr>
            );
          })}
        </tbody></table></div>
      )}
      {viewer && (
        <Modal title={projectName(viewer.generation) || "Teaser"} onClose={closeViewer} media>
          {viewer.loading && <p className="mut">Loading teaser…</p>}
          <ErrorBox error={viewer.error} />
          {viewer.src && (
            <div className="modal-media-frame">
              <img
                className="result"
                src={viewer.src}
                alt={`Teaser for ${projectName(viewer.generation) || viewer.generation.launch_date}`}
              />
            </div>
          )}
        </Modal>
      )}
    </>
  );
}
