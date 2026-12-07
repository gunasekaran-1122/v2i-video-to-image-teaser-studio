import { useEffect, useState } from "react";
import { api } from "../api";
import { useAuth } from "../auth.jsx";
import Avatar from "../components/Avatar.jsx";
import Modal from "../components/Modal.jsx";
import PasswordField, { isStrongPassword } from "../components/PasswordField.jsx";
import { AdminNotice, AdminPager } from "../components/admin.jsx";
import { AlertIcon } from "../components/Icons.jsx";
import { ErrorBox } from "../components/ui.jsx";
import { fmtDate } from "../util";

const PAGE_SIZE = 10;

const AUDIT_LABELS = {
  "admin.create": "Created administrator",
  "admin.update": "Updated administrator",
  "admin.activate": "Activated administrator",
  "admin.deactivate": "Deactivated administrator",
  "admin.delete": "Deleted administrator",
  "user.update": "Updated user",
  "user.activate": "Activated user",
  "user.deactivate": "Deactivated user",
  "user.delete": "Deleted user",
  "storage.limit": "Changed upload limit",
  "storage.orphans_cleanup": "Cleaned orphan files",
  "job.retry": "Retried a job",
  "job.cancel": "Cancelled a job",
  "job.mark_failed": "Marked a job as failed",
};

function validateCreate(form) {
  const errors = {};
  const name = form.full_name.trim();
  const email = form.email.trim();
  if (name.length < 2) errors.full_name = "Enter at least 2 characters.";
  else if (name.length > 200) errors.full_name = "Use 200 characters or fewer.";
  if (!email) errors.email = "Email is required.";
  else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email) || email.length > 320) {
    errors.email = "Enter a valid email address.";
  }
  if (!form.password) errors.password = "Choose a password.";
  else if (!isStrongPassword(form.password)) {
    errors.password = "Meet all password requirements below.";
  }
  return errors;
}

function auditTarget(entry) {
  if (entry.target_label) return entry.target_label;
  if (entry.target_id) return entry.target_id.slice(0, 8);
  return entry.target_type;
}

const adminPhotoLoader = (user) => api.adminUserPhoto(user.id);

function validateEdit(form) {
  const errors = {};
  const name = form.full_name.trim();
  const email = form.email.trim();
  if (name.length < 2) errors.full_name = "Enter at least 2 characters.";
  else if (name.length > 200) errors.full_name = "Use 200 characters or fewer.";
  if (!email) errors.email = "Email is required.";
  else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email) || email.length > 320) {
    errors.email = "Enter a valid email address.";
  }
  return errors;
}

export default function AdminUsers() {
  const { user: currentUser } = useAuth();
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");
  const [roleFilter, setRoleFilter] = useState("all");
  const [page, setPage] = useState(1);
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [reload, setReload] = useState(0);
  const [notice, setNotice] = useState(null);

  const [creating, setCreating] = useState(false);
  const [createForm, setCreateForm] = useState({ full_name: "", email: "", password: "" });
  const [createErrors, setCreateErrors] = useState({});
  const [createError, setCreateError] = useState("");
  const [createBusy, setCreateBusy] = useState(false);

  const [auditLogs, setAuditLogs] = useState([]);
  const [auditError, setAuditError] = useState(null);

  const [viewing, setViewing] = useState(null);
  const [editing, setEditing] = useState(null);
  const [editForm, setEditForm] = useState({ full_name: "", email: "" });
  const [editErrors, setEditErrors] = useState({});
  const [editError, setEditError] = useState("");
  const [editBusy, setEditBusy] = useState(false);

  const [statusTarget, setStatusTarget] = useState(null);
  const [statusBusy, setStatusBusy] = useState(false);

  const [deleting, setDeleting] = useState(null);
  const [deleteBusy, setDeleteBusy] = useState(false);

  useEffect(() => {
    if (!notice) return undefined;
    const timer = setTimeout(() => setNotice(null), 4500);
    return () => clearTimeout(timer);
  }, [notice]);

  useEffect(() => {
    let active = true;
    setLoading(true);
    const timer = setTimeout(async () => {
      try {
        const result = await api.adminUsers({
          search: search.trim(),
          status: statusFilter,
          role: roleFilter,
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
  }, [search, statusFilter, roleFilter, page, reload]);

  useEffect(() => {
    let active = true;
    api.adminAuditLogs(12)
      .then((logs) => { if (active) { setAuditLogs(logs); setAuditError(null); } })
      .catch((err) => { if (active) setAuditError(err); });
    return () => { active = false; };
  }, [reload]);

  const items = data?.items || [];
  const total = data?.total || 0;
  const pages = data?.pages || 0;
  const pageSize = data?.page_size || PAGE_SIZE;

  const changeSearch = (value) => { setSearch(value); setPage(1); };
  const changeStatus = (value) => { setStatusFilter(value); setPage(1); };
  const changeRole = (value) => { setRoleFilter(value); setPage(1); };

  const openCreate = () => {
    setCreating(true);
    setCreateForm({ full_name: "", email: "", password: "" });
    setCreateErrors({});
    setCreateError("");
  };

  const saveCreate = async (event) => {
    event.preventDefault();
    const errors = validateCreate(createForm);
    setCreateErrors(errors);
    setCreateError("");
    if (Object.keys(errors).length > 0) return;

    setCreateBusy(true);
    try {
      const created = await api.adminCreateAdmin({
        full_name: createForm.full_name.trim(),
        email: createForm.email.trim(),
        password: createForm.password,
      });
      setCreating(false);
      setNotice({
        kind: "success",
        text: `${created.full_name} now has administrator access and can sign in with the password you set.`,
      });
      setRoleFilter("admin");
      setPage(1);
      setReload((value) => value + 1);
    } catch (err) {
      setCreateError(err.message);
    } finally {
      setCreateBusy(false);
    }
  };

  const openEdit = (user) => {
    setEditing(user);
    setEditForm({ full_name: user.full_name, email: user.email });
    setEditErrors({});
    setEditError("");
  };

  const saveEdit = async (event) => {
    event.preventDefault();
    const errors = validateEdit(editForm);
    setEditErrors(errors);
    setEditError("");
    if (Object.keys(errors).length > 0) return;

    setEditBusy(true);
    try {
      const updated = await api.adminUpdateUser(editing.id, {
        full_name: editForm.full_name.trim(),
        email: editForm.email.trim(),
      });
      setEditing(null);
      setNotice({ kind: "success", text: `${updated.full_name}'s details were updated.` });
      setReload((value) => value + 1);
    } catch (err) {
      setEditError(err.message);
    } finally {
      setEditBusy(false);
    }
  };

  const confirmStatus = async () => {
    if (!statusTarget) return;
    setStatusBusy(true);
    try {
      const updated = await api.adminSetUserActive(statusTarget.user.id, statusTarget.nextActive);
      setStatusTarget(null);
      setNotice({
        kind: "success",
        text: `${updated.full_name} is now ${updated.is_active ? "active" : "blocked"}.`,
      });
      setReload((value) => value + 1);
    } catch (err) {
      setStatusTarget(null);
      setNotice({ kind: "error", text: err.message });
    } finally {
      setStatusBusy(false);
    }
  };

  const confirmDelete = async () => {
    if (!deleting) return;
    setDeleteBusy(true);
    try {
      await api.adminDeleteUser(deleting.id);
      const lastOnPage = items.length === 1 && page > 1;
      setNotice({ kind: "success", text: `${deleting.full_name}'s account was deleted.` });
      setDeleting(null);
      if (lastOnPage) setPage((value) => value - 1);
      else setReload((value) => value + 1);
    } catch (err) {
      setDeleting(null);
      setNotice({ kind: "error", text: err.message });
    } finally {
      setDeleteBusy(false);
    }
  };

  const isSelf = (user) => user.id === currentUser?.id;

  return (
    <div className="admin-page">
      <div className="top">
        <div>
          <h1>Users &amp; administrators</h1>
          <div className="mut">Review accounts, manage access, and follow administrator activity.</div>
        </div>
        <div className="admin-top-actions">
          <button className="btn sm" onClick={openCreate}>New administrator</button>
        </div>
      </div>

      <AdminNotice notice={notice} />
      <ErrorBox error={error} />

      <div className="admin-toolbar">
        <div className="admin-search">
          <input
            type="search"
            value={search}
            onChange={(event) => changeSearch(event.target.value)}
            placeholder="Search by name or email"
            aria-label="Search users"
          />
        </div>
        <select
          value={statusFilter}
          onChange={(event) => changeStatus(event.target.value)}
          aria-label="Filter users by status"
        >
          <option value="all">All statuses</option>
          <option value="active">Active</option>
          <option value="inactive">Blocked</option>
        </select>
        <select
          value={roleFilter}
          onChange={(event) => changeRole(event.target.value)}
          aria-label="Filter users by role"
        >
          <option value="all">All roles</option>
          <option value="admin">Administrators</option>
          <option value="user">Members</option>
        </select>
        <span className="mut small">
          {loading ? "Loading…" : `${total} ${roleFilter === "admin" ? "administrator" : "user"}${total === 1 ? "" : "s"}`}
        </span>
      </div>

      <div className="card admin-table-card">
        <table className="admin-table admin-users-table admin-responsive">
          <thead>
            <tr>
              <th>User Name</th>
              <th>Email</th>
              <th>Role</th>
              <th>Registered Date</th>
              <th>Last Login</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            {items.map((user) => {
              const isAdmin = user.role?.name === "admin";
              return (
                <tr key={user.id}>
                  <td data-label="User Name">
                    <div className="admin-user-cell">
                      <Avatar user={user} size={36} loadPhoto={adminPhotoLoader} />
                      <div className="admin-user-name">
                        <div className="admin-user-line">
                          <b>{user.full_name}</b>
                          {!user.is_active && <span className="pill err">Blocked</span>}
                        </div>
                      </div>
                    </div>
                  </td>
                  <td data-label="Email">
                    <span className="admin-email-cell" title={user.email}>{user.email}</span>
                  </td>
                  <td data-label="Role">
                    <span className={`pill ${isAdmin ? "go" : ""}`}>
                      {isAdmin ? "Administrator" : "Member"}
                    </span>
                  </td>
                  <td data-label="Registered" className="mut small">{fmtDate(user.created_at)}</td>
                  <td data-label="Last Login" className="mut small">{user.last_login_at ? fmtDate(user.last_login_at) : "Never"}</td>
                  <td data-label="Actions">
                    <div className="admin-actions">
                      <button className="btn o sm" onClick={() => setViewing(user)}>View</button>
                      <button className="btn o sm" onClick={() => openEdit(user)}>Edit</button>
                      <button
                        className="btn o sm"
                        onClick={() => setStatusTarget({ user, nextActive: !user.is_active })}
                        disabled={isSelf(user)}
                        title={isSelf(user) ? "You cannot change your own account status" : undefined}
                      >
                        {user.is_active ? "Block" : "Unblock"}
                      </button>
                      <button
                        className="btn o sm danger"
                        onClick={() => setDeleting(user)}
                        disabled={isSelf(user)}
                        title={isSelf(user) ? "You cannot delete your own account" : undefined}
                      >
                        Delete
                      </button>
                    </div>
                  </td>
                </tr>
              );
            })}
            {!loading && items.length === 0 && (
              <tr>
                <td colSpan={6}>
                  <div className="admin-empty mut">No users match your search.</div>
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      <AdminPager
        page={page}
        pages={pages}
        total={total}
        pageSize={pageSize}
        loading={loading}
        onPage={setPage}
        noun="user"
      />

      <details className="admin-secondary admin-audit">
        <summary>
          <span>Recent admin activity</span>
          <span className="mut small">{auditLogs.length} events</span>
        </summary>
        <div className="admin-secondary-body">
          <ErrorBox error={auditError} />
          {!auditError && auditLogs.length === 0 && (
            <div className="admin-empty mut">No administrator activity has been recorded yet.</div>
          )}
          {auditLogs.length > 0 && (
            <ul className="admin-audit-list">
              {auditLogs.map((entry) => (
                <li key={entry.id}>
                  <span className={`admin-audit-dot ${entry.action.startsWith("admin.") ? "admin" : ""}`} />
                  <div className="admin-audit-main">
                    <b>{AUDIT_LABELS[entry.action] || entry.action}</b>
                    <span className="mut"> · {auditTarget(entry)}</span>
                    <small className="mut">
                      {entry.actor_name}
                      {entry.actor_email ? ` (${entry.actor_email})` : ""} · {fmtDate(entry.created_at)}
                    </small>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </div>
      </details>

      {creating && (
        <Modal
          title="Create administrator"
          onClose={() => { if (!createBusy) setCreating(false); }}
          footer={(
            <>
              <button type="button" className="btn o sm" onClick={() => setCreating(false)} disabled={createBusy}>
                Cancel
              </button>
              <button type="submit" form="admin-create-form" className="btn sm" disabled={createBusy}>
                {createBusy ? "Creating…" : "Create administrator"}
              </button>
            </>
          )}
        >
          <p className="mut">
            The new administrator gets the same permissions as you and can sign in immediately with
            the credentials you set here. Share the password securely.
          </p>
          <form id="admin-create-form" onSubmit={saveCreate} noValidate>
            <label htmlFor="admin-create-name">Full name</label>
            <input
              id="admin-create-name"
              value={createForm.full_name}
              onChange={(event) => {
                setCreateForm({ ...createForm, full_name: event.target.value });
                setCreateErrors((prev) => ({ ...prev, full_name: undefined }));
              }}
              autoComplete="name"
              aria-invalid={Boolean(createErrors.full_name)}
            />
            {createErrors.full_name && <p className="field-err">{createErrors.full_name}</p>}

            <label htmlFor="admin-create-email">Email address</label>
            <input
              id="admin-create-email"
              type="email"
              value={createForm.email}
              onChange={(event) => {
                setCreateForm({ ...createForm, email: event.target.value });
                setCreateErrors((prev) => ({ ...prev, email: undefined }));
              }}
              autoComplete="email"
              aria-invalid={Boolean(createErrors.email)}
            />
            {createErrors.email && <p className="field-err">{createErrors.email}</p>}

            <PasswordField
              id="admin-create-password"
              label="Temporary password"
              value={createForm.password}
              onChange={(event) => {
                setCreateForm({ ...createForm, password: event.target.value });
                setCreateErrors((prev) => ({ ...prev, password: undefined }));
              }}
              autoComplete="new-password"
              placeholder="Create a strong password"
              error={createErrors.password}
              strength
            />

            {createError && <div className="err-box" role="alert">{createError}</div>}
          </form>
        </Modal>
      )}

      {viewing && (
        <Modal title="User details" onClose={() => setViewing(null)}>
          <div className="admin-detail-head">
            <Avatar user={viewing} size={58} loadPhoto={adminPhotoLoader} />
            <div>
              <b>{viewing.full_name}</b>
              <span className="mut small">{viewing.email}</span>
            </div>
          </div>
          <dl className="admin-detail">
            <dt>Role</dt>
            <dd>{viewing.role?.name === "admin" ? "Administrator" : "Member"}</dd>
            <dt>Status</dt>
            <dd>
              <span className={`pill ${viewing.is_active ? "ok" : "err"}`}>
                {viewing.is_active ? "Active" : "Blocked"}
              </span>
            </dd>
            <dt>Email verified</dt>
            <dd>{viewing.is_email_verified ? "Yes" : "No"}</dd>
            <dt>Registered</dt>
            <dd>{fmtDate(viewing.created_at)}</dd>
            <dt>Last login</dt>
            <dd>{viewing.last_login_at ? fmtDate(viewing.last_login_at) : "Never"}</dd>
          </dl>
        </Modal>
      )}

      {editing && (
        <Modal
          title="Edit user"
          onClose={() => { if (!editBusy) setEditing(null); }}
          footer={(
            <>
              <button type="button" className="btn o sm" onClick={() => setEditing(null)} disabled={editBusy}>
                Cancel
              </button>
              <button type="submit" form="admin-edit-form" className="btn sm" disabled={editBusy}>
                {editBusy ? "Saving…" : "Save changes"}
              </button>
            </>
          )}
        >
          <form id="admin-edit-form" onSubmit={saveEdit} noValidate>
            <label htmlFor="admin-edit-name">Full name</label>
            <input
              id="admin-edit-name"
              value={editForm.full_name}
              onChange={(event) => {
                setEditForm({ ...editForm, full_name: event.target.value });
                setEditErrors((prev) => ({ ...prev, full_name: undefined }));
              }}
              autoComplete="name"
              aria-invalid={Boolean(editErrors.full_name)}
            />
            {editErrors.full_name && <p className="field-err">{editErrors.full_name}</p>}

            <label htmlFor="admin-edit-email">Email address</label>
            <input
              id="admin-edit-email"
              type="email"
              value={editForm.email}
              onChange={(event) => {
                setEditForm({ ...editForm, email: event.target.value });
                setEditErrors((prev) => ({ ...prev, email: undefined }));
              }}
              autoComplete="email"
              aria-invalid={Boolean(editErrors.email)}
            />
            {editErrors.email && <p className="field-err">{editErrors.email}</p>}

            {editError && <div className="err-box" role="alert">{editError}</div>}
          </form>
        </Modal>
      )}

      {statusTarget && (
        <Modal
          title={statusTarget.nextActive ? "Unblock user" : "Block user"}
          onClose={() => { if (!statusBusy) setStatusTarget(null); }}
          footer={(
            <>
              <button type="button" className="btn o sm" onClick={() => setStatusTarget(null)} disabled={statusBusy}>
                Cancel
              </button>
              <button type="button" className="btn sm" onClick={confirmStatus} disabled={statusBusy}>
                {statusBusy ? "Updating…" : statusTarget.nextActive ? "Unblock" : "Block"}
              </button>
            </>
          )}
        >
          {statusTarget.nextActive ? (
            <p className="mut">
              Unblock <b>{statusTarget.user.full_name}</b>? They will be able to sign in and use the
              application again.
            </p>
          ) : (
            <p className="admin-danger-note">
              <AlertIcon size={20} />
              <span>
                Block <b>{statusTarget.user.full_name}</b>? Their active sessions will be revoked
                immediately and they will not be able to sign in until you unblock the account.
              </span>
            </p>
          )}
        </Modal>
      )}

      {deleting && (
        <Modal
          title="Delete user"
          onClose={() => { if (!deleteBusy) setDeleting(null); }}
          footer={(
            <>
              <button type="button" className="btn o sm" onClick={() => setDeleting(null)} disabled={deleteBusy}>
                Cancel
              </button>
              <button type="button" className="btn sm danger-solid" onClick={confirmDelete} disabled={deleteBusy}>
                {deleteBusy ? "Deleting…" : "Delete permanently"}
              </button>
            </>
          )}
        >
          <p className="admin-danger-note">
            <AlertIcon size={20} />
            <span>
              This permanently deletes <b>{deleting.full_name}</b> ({deleting.email}) along with their
              projects, videos, teasers, and uploaded files. This action cannot be undone.
            </span>
          </p>
        </Modal>
      )}
    </div>
  );
}
