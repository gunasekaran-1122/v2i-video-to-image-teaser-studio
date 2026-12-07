import { Link } from "react-router-dom";

const CLS = {
  completed: "ok",
  failed: "err",
  processing: "go",
  running: "go",
  extracted: "go",
  cancelled: "warn",
  queued: "queue",
};
export const StatusPill = ({ status }) => <span className={`pill ${CLS[status] || ""}`}>{status}</span>;

export const ErrorBox = ({ error }) => (error ? <div className="err-box" role="alert">{error.message || String(error)}</div> : null);

export const Progress = ({ value = 0 }) => (
  <div className="bar" role="progressbar" aria-valuenow={value} aria-valuemin={0} aria-valuemax={100}><i style={{ width: `${value}%` }} /></div>
);

export const Crumbs = ({ items }) => (
  <div className="mut crumbs">
    {items.map(([label, to], i) => (
      <span key={label}>{i > 0 && " / "}{to ? <Link to={to}>{label}</Link> : label}</span>
    ))}
  </div>
);
