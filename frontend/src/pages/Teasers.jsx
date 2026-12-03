import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import { ErrorBox, StatusPill } from "../components/ui.jsx";
import { fmtDate } from "../util";

export default function Teasers() {
  const [items, setItems] = useState(null);
  const [error, setError] = useState(null);
  useEffect(() => { api.generations().then(setItems).catch(setError); }, []);
  return (
    <>
      <h1>Teasers</h1><ErrorBox error={error} />
      {items === null ? <p className="mut">Loading…</p> : items.length === 0 ? <p className="mut">No teasers yet. Process a video, then create one.</p> : (
        <div className="card"><table><thead><tr><th>Launch date</th><th>Contact</th><th>Status</th><th>Created</th></tr></thead><tbody>
          {items.map((g) => <tr key={g.id}><td><Link to={`/teasers/${g.id}`}>{g.launch_date}</Link></td><td>{g.contact_email}</td><td><StatusPill status={g.status} /></td><td>{fmtDate(g.created_at)}</td></tr>)}
        </tbody></table></div>
      )}
    </>
  );
}
