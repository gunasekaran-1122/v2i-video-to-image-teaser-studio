import { useEffect, useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { api } from "../api";
import { ErrorBox } from "../components/ui.jsx";

export default function Projects() {
  const [items, setItems] = useState(null);
  const [error, setError] = useState(null);
  const [name, setName] = useState("");
  const [desc, setDesc] = useState("");
  const location = useLocation();
  const [open, setOpen] = useState(!!location.state?.openNew);
  const load = () => api.projects().then(setItems).catch(setError);
  useEffect(() => { load(); }, []);

  const create = async (e) => {
    e.preventDefault(); setError(null);
    try { await api.createProject({ name: name.trim(), description: desc.trim() || null }); setName(""); setDesc(""); setOpen(false); load(); }
    catch (err) { setError(err); }
  };
  const remove = async (p) => {
    if (!window.confirm(`Delete project "${p.name}" and its videos and teasers?`)) return;
    try { await api.deleteProject(p.id); load(); } catch (err) { setError(err); }
  };

  return (
    <>
      <div className="top"><div><h1>Projects</h1><div className="mut">Each project holds the videos for one product launch.</div></div>
        <button className="btn" onClick={() => setOpen(!open)}>New project</button></div>
      <ErrorBox error={error} />
      {open && (
        <form className="card" onSubmit={create} style={{ marginBottom: 16, maxWidth: 480 }}>
          <label htmlFor="pn">Name</label><input id="pn" value={name} onChange={(e) => setName(e.target.value)} required maxLength={200} />
          <label htmlFor="pd">Description (optional)</label><input id="pd" value={desc} onChange={(e) => setDesc(e.target.value)} />
          <p><button className="btn">Create project</button></p>
        </form>
      )}
      {items === null ? <p className="mut">Loading…</p> : items.length === 0 ? <div className="card empty"><h2>No projects yet</h2><div className="mut">Create one, then upload a product video.</div></div> : (
        <div className="grid">
          {items.map((p) => (
            <div className="card" key={p.id}>
              <h2>{p.name}</h2><div className="mut">{p.description || "No description"}</div>
              <p className="mut small">Created {new Date(p.created_at).toLocaleDateString()}</p>
              <div className="row"><Link className="btn o" to={`/projects/${p.id}`}>Open</Link><button className="btn o" onClick={() => remove(p)}>Delete</button></div>
            </div>
          ))}
        </div>
      )}
    </>
  );
}
