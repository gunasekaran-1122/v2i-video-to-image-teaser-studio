import { useState } from "react";
import { AlertIcon } from "./Icons.jsx";

export function AdminNotice({ notice }) {
  if (!notice) return null;
  return (
    <div
      className={`auth-alert admin-notice ${notice.kind === "success" ? "auth-alert-success" : "auth-alert-error"}`}
      role={notice.kind === "success" ? "status" : "alert"}
    >
      {notice.kind === "error" && <AlertIcon size={18} />}
      <div>{notice.text}</div>
    </div>
  );
}

export function AdminStat({ label, value, hint, tone = "" }) {
  return (
    <div className={`card admin-stat ${tone}`.trim()}>
      <span className="mut">{label}</span>
      <b>{value}</b>
      {hint && <small>{hint}</small>}
    </div>
  );
}

async function writeClipboard(text) {
  if (navigator.clipboard?.writeText) {
    await navigator.clipboard.writeText(text);
    return;
  }
  const area = document.createElement("textarea");
  area.value = text;
  area.setAttribute("readonly", "");
  area.style.position = "fixed";
  area.style.opacity = "0";
  document.body.appendChild(area);
  area.select();
  document.execCommand("copy");
  document.body.removeChild(area);
}

export function CopyButton({ value, label = "Copy" }) {
  const [copied, setCopied] = useState(false);
  const copy = async () => {
    try {
      await writeClipboard(String(value));
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1500);
    } catch {
      /* Clipboard access can be denied; leave the value selectable. */
    }
  };
  return (
    <button
      type="button"
      className="btn o sm admin-copy-btn"
      onClick={copy}
      aria-label={`Copy ${label}`}
    >
      {copied ? "Copied" : "Copy"}
    </button>
  );
}

export function AdminPager({ page, pages, total, pageSize, loading, onPage, noun = "result" }) {
  const start = total === 0 ? 0 : (page - 1) * pageSize + 1;
  const end = Math.min(page * pageSize, total);
  return (
    <div className="admin-pager">
      <span className="mut small">
        {total ? `Showing ${start}–${end} of ${total}` : `No ${noun}s`}
      </span>
      <div className="admin-pager-btns">
        <button
          type="button"
          className="btn o sm"
          disabled={page <= 1 || loading}
          onClick={() => onPage(Math.max(1, page - 1))}
        >
          Previous
        </button>
        <span className="mut small">{pages ? `Page ${page} of ${pages}` : "—"}</span>
        <button
          type="button"
          className="btn o sm"
          disabled={page >= pages || loading}
          onClick={() => onPage(page + 1)}
        >
          Next
        </button>
      </div>
    </div>
  );
}
