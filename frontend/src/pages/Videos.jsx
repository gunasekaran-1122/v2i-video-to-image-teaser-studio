import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import { ErrorBox, StatusPill } from "../components/ui.jsx";
import { fmtDate } from "../util";

export default function Videos() {
  const [items, setItems] = useState(null);
  const [error, setError] = useState(null);
  useEffect(() => { api.videos().then(setItems).catch(setError); }, []);
  return (
    <>
      <h1>Videos</h1><ErrorBox error={error} />
      {items === null ? <p className="mut">Loading…</p> : items.length === 0 ? <p className="mut">No videos yet. Open a project to upload one.</p> : (
        <div className="card"><table><thead><tr><th>File</th><th>Status</th><th>Uploaded</th></tr></thead><tbody>
          {items.map((v) => <tr key={v.id}><td><Link to={`/videos/${v.id}`}>{v.original_name}</Link></td><td><StatusPill status={v.status} /></td><td>{fmtDate(v.created_at)}</td></tr>)}
        </tbody></table></div>
      )}
    </>
  );
}
