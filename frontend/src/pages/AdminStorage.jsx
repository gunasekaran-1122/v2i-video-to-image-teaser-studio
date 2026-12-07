import { useEffect, useMemo, useState } from "react";
import { api } from "../api";
import Avatar from "../components/Avatar.jsx";
import Modal from "../components/Modal.jsx";
import { AdminNotice, AdminPager, AdminStat } from "../components/admin.jsx";
import { AlertIcon } from "../components/Icons.jsx";
import { ErrorBox } from "../components/ui.jsx";
import { fmtBytes, fmtDate } from "../util";

const PAGE_SIZE = 10;
const adminPhotoLoader = (user) => api.adminUserPhoto(user.id);

function StorageUsed({ item }) {
  return (
    <div className="admin-storage-used">
      <b>{fmtBytes(item.used_bytes)}</b>
      <small className="mut">
        {item.file_count} file{item.file_count === 1 ? "" : "s"}
      </small>
      {item.over_limit && <span className="pill err">Over limit</span>}
    </div>
  );
}

function UsageBar({ item }) {
  const limitBytes = Math.max(1, item.upload_limit_mb * 1024 * 1024);
  const percent = (item.used_bytes / limitBytes) * 100;
  const breakdown = [
    ["Videos", item.video_bytes],
    ["Frames", item.frame_bytes],
    ["Products", item.product_bytes],
    ["Images", item.image_bytes],
    ["Avatars", item.avatar_bytes],
    ["Other", item.other_bytes],
  ].filter(([, value]) => value > 0);
  return (
    <div className="admin-usage-cell">
      <div
        className="admin-usage-bar"
        title={breakdown.map(([name, value]) => `${name}: ${fmtBytes(value)}`).join(" · ")}
      >
        <i
          className={item.over_limit ? "over" : ""}
          style={{ width: `${item.used_bytes ? Math.max(2, Math.min(100, percent)) : 0}%` }}
        />
      </div>
      <small className="mut">
        {item.used_bytes ? `${percent < 1 ? percent.toFixed(1) : Math.round(percent)}% of limit` : "No files yet"}
      </small>
    </div>
  );
}

export default function AdminStorage() {
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [data, setData] = useState(null);
  const [totalUsers, setTotalUsers] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [reload, setReload] = useState(0);
  const [notice, setNotice] = useState(null);

  const [limitTarget, setLimitTarget] = useState(null);
  const [limitValue, setLimitValue] = useState("");
  const [limitError, setLimitError] = useState("");
  const [limitBusy, setLimitBusy] = useState(false);

  const [orphanOpen, setOrphanOpen] = useState(false);
  const [orphans, setOrphans] = useState(null);
  const [orphanLoading, setOrphanLoading] = useState(false);
  const [orphanError, setOrphanError] = useState(null);
  const [selectedKeys, setSelectedKeys] = useState([]);
  const [cleanupConfirmed, setCleanupConfirmed] = useState(false);
  const [cleanupBusy, setCleanupBusy] = useState(false);

  useEffect(() => {
    if (!notice) return undefined;
    const timer = setTimeout(() => setNotice(null), 5000);
    return () => clearTimeout(timer);
  }, [notice]);

  useEffect(() => {
    let active = true;
    setLoading(true);
    const timer = setTimeout(async () => {
      try {
        const result = await api.adminStorage({
          search: search.trim(),
          page,
          page_size: PAGE_SIZE,
        });
        if (!active) return;
        if (result.pages > 0 && page > result.pages) {
          setPage(result.pages);
          return;
        }
        setData(result);
        setError(null);
      } catch (err) {
        if (active) setError(err);
      } finally {
        if (active) setLoading(false);
      }
    }, search ? 300 : 0);
    return () => { active = false; clearTimeout(timer); };
  }, [search, page, reload]);

  useEffect(() => {
    let active = true;
    api.adminUsers({ page: 1, page_size: 1 })
      .then((result) => { if (active) setTotalUsers(result.total); })
      .catch(() => { if (active) setTotalUsers(null); });
    return () => { active = false; };
  }, [reload]);

  const items = data?.items || [];
  const summary = data?.summary;

  const selectedBytes = useMemo(() => {
    if (!orphans) return 0;
    const selected = new Set(selectedKeys);
    return orphans.items
      .filter((file) => selected.has(file.key))
      .reduce((sum, file) => sum + file.size_bytes, 0);
  }, [orphans, selectedKeys]);

  const openLimit = (item) => {
    setLimitTarget(item);
    setLimitValue(String(item.upload_limit_mb));
    setLimitError("");
  };

  const saveLimit = async (value) => {
    if (!limitTarget) return;
    setLimitError("");
    if (value !== null) {
      const parsed = Number(value);
      if (!Number.isInteger(parsed) || parsed < 1) {
        setLimitError("Enter a whole number of megabytes greater than zero.");
        return;
      }
    }
    setLimitBusy(true);
    try {
      const updated = await api.adminSetUploadLimit(limitTarget.user_id, value);
      setLimitTarget(null);
      setNotice({
        kind: "success",
        text: value === null
          ? `${updated.full_name} now uses the default upload limit.`
          : `${updated.full_name}'s upload limit is now ${value} MB.`,
      });
      setReload((current) => current + 1);
    } catch (err) {
      setLimitError(err.message);
    } finally {
      setLimitBusy(false);
    }
  };

  const loadOrphans = async () => {
    setOrphanLoading(true);
    setOrphanError(null);
    try {
      const result = await api.adminOrphans();
      setOrphans(result);
      setSelectedKeys(result.items.map((file) => file.key));
    } catch (err) {
      setOrphanError(err);
    } finally {
      setOrphanLoading(false);
    }
  };

  const openOrphans = () => {
    setOrphanOpen(true);
    setOrphans(null);
    setSelectedKeys([]);
    setCleanupConfirmed(false);
    loadOrphans();
  };

  const toggleKey = (key) => {
    setCleanupConfirmed(false);
    setSelectedKeys((current) => current.includes(key)
      ? current.filter((item) => item !== key)
      : [...current, key]);
  };

  const allSelected = Boolean(orphans?.items.length) && selectedKeys.length === orphans.items.length;
  const toggleAll = () => {
    if (!orphans) return;
    setCleanupConfirmed(false);
    setSelectedKeys(allSelected ? [] : orphans.items.map((file) => file.key));
  };

  const cleanup = async () => {
    if (!selectedKeys.length) return;
    setCleanupBusy(true);
    try {
      const result = await api.adminCleanupOrphans(selectedKeys);
      setOrphanOpen(false);
      setOrphans(null);
      setNotice({
        kind: "success",
        text: `Deleted ${result.deleted_count} orphan file${result.deleted_count === 1 ? "" : "s"} (${fmtBytes(result.deleted_bytes)}).${result.skipped_count ? ` ${result.skipped_count} file${result.skipped_count === 1 ? "" : "s"} could not be deleted.` : ""}`,
      });
      setReload((current) => current + 1);
    } catch (err) {
      setNotice({ kind: "error", text: err.message });
      setOrphanOpen(false);
      setOrphanLoading(false);
      setOrphanError(null);
    } finally {
      setCleanupBusy(false);
    }
  };

  return (
    <div className="admin-page">
      <div className="top">
        <div>
          <h1>Storage</h1>
          <div className="mut">Disk usage, per-account upload limits, and maintenance.</div>
        </div>
      </div>

      <AdminNotice notice={notice} />
      <ErrorBox error={error} />

      {summary && (
        <div className="admin-stats admin-stats-3">
          <AdminStat
            label="Total storage used"
            value={fmtBytes(summary.used_bytes)}
            hint={`${summary.used_percent}% of ${fmtBytes(summary.capacity_bytes)}`}
            tone={summary.used_percent >= 90 ? "warn" : ""}
          />
          <AdminStat
            label="Total users"
            value={totalUsers ?? data?.total ?? "…"}
            hint="All accounts"
          />
          <AdminStat
            label="Maximum upload limit"
            value={`${summary.default_upload_limit_mb} MB`}
            hint="Default per-account limit"
          />
        </div>
      )}

      <div className="admin-toolbar">
        <div className="admin-search">
          <input
            type="search"
            value={search}
            onChange={(event) => { setSearch(event.target.value); setPage(1); }}
            placeholder="Search by name or email"
            aria-label="Search storage by user"
          />
        </div>
        <span className="mut small">
          {loading ? "Measuring storage…" : `${data?.total || 0} account${data?.total === 1 ? "" : "s"}`}
        </span>
      </div>

      <div className="card admin-table-card">
        <table className="admin-table admin-storage-table admin-responsive">
          <thead>
            <tr>
              <th>User Name</th>
              <th>Email</th>
              <th>Storage Used</th>
              <th>Usage Progress Bar</th>
              <th>Upload Limit</th>
              <th>Change Limit</th>
            </tr>
          </thead>
          <tbody>
            {items.map((item) => (
              <tr key={item.user_id}>
                <td data-label="User Name">
                  <div className="admin-user-cell">
                    <Avatar
                      user={{ id: item.user_id, full_name: item.full_name, profile_photo: item.profile_photo }}
                      size={36}
                      loadPhoto={adminPhotoLoader}
                    />
                    <div className="admin-user-name">
                      <div className="admin-user-line">
                        <b>{item.full_name}</b>
                        {!item.is_active && <span className="pill err">Blocked</span>}
                      </div>
                    </div>
                  </div>
                </td>
                <td data-label="Email">
                  <span className="admin-email-cell" title={item.email}>{item.email}</span>
                </td>
                <td data-label="Storage Used"><StorageUsed item={item} /></td>
                <td data-label="Usage"><UsageBar item={item} /></td>
                <td data-label="Upload Limit">
                  <div className="admin-limit-cell">
                    <b>{item.upload_limit_mb} MB</b>
                    <small className="mut">{item.custom_limit ? "Custom" : "Default"}</small>
                  </div>
                </td>
                <td data-label="Change Limit">
                  <button className="btn o sm" onClick={() => openLimit(item)}>Change Limit</button>
                </td>
              </tr>
            ))}
            {!loading && items.length === 0 && (
              <tr>
                <td colSpan={6}>
                  <div className="admin-empty mut">No accounts match your search.</div>
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      <AdminPager
        page={page}
        pages={data?.pages || 0}
        total={data?.total || 0}
        pageSize={data?.page_size || PAGE_SIZE}
        loading={loading}
        onPage={setPage}
        noun="account"
      />

      {summary && (
        <details className="admin-secondary">
          <summary>
            <span>Storage maintenance</span>
            <span className="mut small">
              {summary.orphan_count
                ? `${summary.orphan_count} orphan file${summary.orphan_count === 1 ? "" : "s"} · ${fmtBytes(summary.orphan_bytes)}`
                : "No orphan files"}
            </span>
          </summary>
          <div className="admin-secondary-body">
            <p className="mut small">
              Files on disk that are not linked to any database record can be reviewed and removed safely.
            </p>
            <button className="btn o sm" onClick={openOrphans}>Review orphan files</button>
          </div>
        </details>
      )}

      {limitTarget && (
        <Modal
          title="Upload limit"
          onClose={() => { if (!limitBusy) setLimitTarget(null); }}
          footer={(
            <>
              <button type="button" className="btn o sm" onClick={() => setLimitTarget(null)} disabled={limitBusy}>
                Cancel
              </button>
              <button type="button" className="btn sm" onClick={() => saveLimit(limitValue)} disabled={limitBusy}>
                {limitBusy ? "Saving…" : "Save Limit"}
              </button>
            </>
          )}
        >
          <p className="admin-modal-help">
            Set the maximum storage allowed for this account. Uploads stop when the limit is reached.
          </p>
          <label htmlFor="admin-upload-limit">Storage Limit</label>
          <div className="admin-input-suffix">
            <input
              id="admin-upload-limit"
              type="number"
              min="1"
              step="1"
              value={limitValue}
              onChange={(event) => { setLimitValue(event.target.value); setLimitError(""); }}
              autoFocus
            />
            <span>MB</span>
          </div>
          <div className="admin-current-usage">
            <span className="mut small">Current Storage Usage</span>
            <b>{fmtBytes(limitTarget.used_bytes)}</b>
            <small className="mut">
              of {limitTarget.upload_limit_mb} MB current limit
            </small>
          </div>
          {limitError && <div className="err-box" role="alert">{limitError}</div>}
        </Modal>
      )}

      {orphanOpen && (
        <Modal
          title="Review orphan files"
          wide
          onClose={() => { if (!cleanupBusy) setOrphanOpen(false); }}
          footer={(
            <>
              <button type="button" className="btn o sm" onClick={() => setOrphanOpen(false)} disabled={cleanupBusy}>
                Cancel
              </button>
              <button
                type="button"
                className="btn sm danger-solid"
                onClick={cleanup}
                disabled={cleanupBusy || !selectedKeys.length || !cleanupConfirmed}
              >
                {cleanupBusy ? "Deleting…" : `Delete selected (${selectedKeys.length})`}
              </button>
            </>
          )}
        >
          {orphanLoading && <p className="mut">Scanning storage…</p>}
          <ErrorBox error={orphanError} />
          {!orphanLoading && orphans && orphans.total === 0 && (
            <div className="admin-empty mut">No orphan files were found. Storage is clean.</div>
          )}
          {!orphanLoading && orphans && orphans.total > 0 && (
            <>
              <p className="admin-danger-note">
                <AlertIcon size={20} />
                <span>
                  These files are not referenced by any database record. Deleting them is permanent.
                  Files modified in the last {orphans.min_age_minutes} minutes are excluded so
                  in-flight uploads and generations are not touched.
                </span>
              </p>
              <div className="admin-orphan-summary">
                <label className="admin-check">
                  <input type="checkbox" checked={allSelected} onChange={toggleAll} />
                  Select all
                </label>
                <span className="mut small">
                  {selectedKeys.length} selected · {fmtBytes(selectedBytes)} of {fmtBytes(orphans.total_bytes)}
                </span>
              </div>
              <div className="admin-orphan-list">
                {orphans.items.map((file) => (
                  <label className="admin-orphan-row" key={file.key}>
                    <input
                      type="checkbox"
                      checked={selectedKeys.includes(file.key)}
                      onChange={() => toggleKey(file.key)}
                    />
                    <span className="admin-orphan-main">
                      <b>{file.category}</b>
                      <code>{file.key}</code>
                      <small className="mut">{fmtDate(file.modified_at)}</small>
                    </span>
                    <span className="admin-orphan-size">{fmtBytes(file.size_bytes)}</span>
                  </label>
                ))}
              </div>
              <label className="admin-check admin-confirm-check">
                <input
                  type="checkbox"
                  checked={cleanupConfirmed}
                  onChange={(event) => setCleanupConfirmed(event.target.checked)}
                />
                I understand these files cannot be recovered.
              </label>
            </>
          )}
        </Modal>
      )}
    </div>
  );
}
