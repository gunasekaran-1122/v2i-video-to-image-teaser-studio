// Thin API client: bearer token, one automatic refresh on 401, readable errors.
import { demoRequest, isDemo } from "./demo.js";

const BASE = import.meta.env.VITE_API_BASE || "/api/v1";
const KEY = "v2i_tokens";

let tokens = null;
let remembered = true;

function readTokens() {
  try {
    const local = localStorage.getItem(KEY);
    if (local) {
      tokens = JSON.parse(local);
      remembered = true;
      return;
    }
  } catch { /* ignore malformed storage */ }
  try {
    const session = sessionStorage.getItem(KEY);
    if (session) {
      tokens = JSON.parse(session);
      remembered = false;
    }
  } catch { /* ignore malformed storage */ }
}
readTokens();

export const hasTokens = () => !!tokens;

export function setTokens(t, remember = remembered) {
  tokens = t;
  remembered = remember;
  try { localStorage.removeItem(KEY); } catch { /* ignore */ }
  try { sessionStorage.removeItem(KEY); } catch { /* ignore */ }
  if (!t) return;
  const store = remember ? localStorage : sessionStorage;
  try { store.setItem(KEY, JSON.stringify(t)); } catch { /* ignore */ }
}

export class ApiError extends Error {
  constructor(status, message, code = null, retryAfter = null) {
    super(message);
    this.status = status;
    this.code = code;
    this.retryAfter = retryAfter;
  }
}

function messageFrom(body, fallback) {
  const d = body && body.detail;
  if (typeof d === "string") return d;
  if (d && typeof d === "object" && !Array.isArray(d) && typeof d.message === "string") return d.message;
  if (Array.isArray(d)) {
    return d.map((x) => {
      const field = (x.loc || []).slice(-1)[0];
      const msg = String(x.msg || "Invalid value").replace(/^Value error,\s*/i, "");
      return field && field !== "body" ? `${field}: ${msg}` : msg;
    }).join("; ");
  }
  return fallback;
}

let refreshing = null;
function refresh() {
  if (!tokens?.refresh_token) return Promise.reject(new Error("no refresh token"));
  if (!refreshing) {
    refreshing = fetch(`${BASE}/auth/refresh`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh_token: tokens.refresh_token }),
    })
      .then(async (r) => {
        if (!r.ok) throw new Error("refresh failed");
        setTokens(await r.json(), remembered);
      })
      .finally(() => { refreshing = null; });
  }
  return refreshing;
}

async function request(path, { method = "GET", json, form, auth = true, blob = false } = {}) {
  // The demo is a self-contained browser backend; never call the real API.
  if (isDemo()) return demoRequest(path, { method, json, form, blob });
  const send = () => {
    const headers = {};
    if (auth && tokens) headers.Authorization = `Bearer ${tokens.access_token}`;
    let body;
    if (json !== undefined) { headers["Content-Type"] = "application/json"; body = JSON.stringify(json); }
    else if (form) body = form;
    return fetch(BASE + path, { method, headers, body });
  };
  let res = await send();
  if (res.status === 401 && auth && tokens) {
    try { await refresh(); res = await send(); }
    catch {
      setTokens(null);
      window.dispatchEvent(new Event("v2i-logout"));
      throw new ApiError(401, "Your session expired. Please sign in again.", "session_expired");
    }
  }
  if (!res.ok) {
    let body = null;
    try { body = await res.json(); } catch { /* not json */ }
    const retryAfter = body?.retry_after ?? (Number(res.headers.get("Retry-After")) || null);
    throw new ApiError(
      res.status,
      messageFrom(body, res.statusText || "Request failed"),
      body?.code || null,
      retryAfter,
    );
  }
  if (res.status === 204) return null;
  return blob ? res.blob() : res.json();
}

export const api = {
  // Authentication
  register: (formData) => request("/auth/register", { method: "POST", form: formData, auth: false }),
  login: (p) => request("/auth/login", { method: "POST", json: p, auth: false }),
  logout: () => tokens?.refresh_token
    ? request("/auth/logout", { method: "POST", json: { refresh_token: tokens.refresh_token }, auth: false }).catch(() => null)
    : Promise.resolve(null),
  me: () => request("/users/me"),
  verifyOtp: (email, code) => request("/auth/verify-otp", { method: "POST", json: { email, code }, auth: false }),
  resendOtp: (email) => request("/auth/verify-otp/resend", { method: "POST", json: { email }, auth: false }),
  forgotPassword: (email) => request("/auth/forgot-password", { method: "POST", json: { email }, auth: false }),
  resetPassword: (token, newPassword) => request("/auth/reset-password", {
    method: "POST",
    json: { token, new_password: newPassword },
    auth: false,
  }),

  resetPasswordByOtp: (email, code, newPassword) =>
    request("/auth/reset-password-by-otp", {
      method: "POST",
      json: { email, code, new_password: newPassword },
      auth: false,
    }),
  verifyPasswordResetOtp: (email, code) =>
    request("/auth/verify-password-reset-otp", {
      method: "POST",
      json: { email, code },
      auth: false,
    }),

  // Profile
  updateProfile: (p) => request("/users/me", { method: "PUT", json: p }),
  uploadPhoto: (file) => {
    const form = new FormData();
    form.append("photo", file);
    return request("/users/me/photo", { method: "POST", form });
  },
  deletePhoto: () => request("/users/me/photo", { method: "DELETE" }),
  avatarBlob: () => request("/users/me/photo", { blob: true }),

  // Admin — user management
  adminUsers: (params = {}) => {
    const query = new URLSearchParams();
    Object.entries(params).forEach(([key, value]) => {
      if (value !== undefined && value !== null && value !== "") query.set(key, value);
    });
    const qs = query.toString();
    return request(`/admin/users${qs ? `?${qs}` : ""}`);
  },
  adminUpdateUser: (id, p) => request(`/admin/users/${id}`, { method: "PATCH", json: p }),
  adminSetUserActive: (id, isActive) => request(`/admin/users/${id}/status`, {
    method: "PATCH",
    json: { is_active: isActive },
  }),
  adminDeleteUser: (id) => request(`/admin/users/${id}`, { method: "DELETE" }),
  adminUserPhoto: (id) => request(`/admin/users/${id}/photo`, { blob: true }),
  adminCreateAdmin: (p) => request("/admin/users", { method: "POST", json: p }),

  // Admin — storage
  adminStorage: (params = {}) => {
    const query = new URLSearchParams();
    Object.entries(params).forEach(([key, value]) => {
      if (value !== undefined && value !== null && value !== "") query.set(key, value);
    });
    const qs = query.toString();
    return request(`/admin/storage${qs ? `?${qs}` : ""}`);
  },
  adminSetUploadLimit: (id, uploadLimitMb) => request(`/admin/storage/users/${id}`, {
    method: "PATCH",
    json: { upload_limit_mb: uploadLimitMb },
  }),
  adminOrphans: () => request("/admin/storage/orphans"),
  adminCleanupOrphans: (keys) => request("/admin/storage/orphans/cleanup", {
    method: "POST",
    json: { keys },
  }),

  // Admin — job monitoring
  adminJobs: (params = {}) => {
    const query = new URLSearchParams();
    Object.entries(params).forEach(([key, value]) => {
      if (value !== undefined && value !== null && value !== "") query.set(key, value);
    });
    const qs = query.toString();
    return request(`/admin/jobs${qs ? `?${qs}` : ""}`);
  },
  adminJob: (id) => request(`/admin/jobs/${id}`),
  adminRetryJob: (id) => request(`/admin/jobs/${id}/retry`, { method: "POST" }),
  adminCancelJob: (id) => request(`/admin/jobs/${id}/cancel`, { method: "POST" }),
  adminMarkJobFailed: (id, reason) => request(`/admin/jobs/${id}/mark-failed`, {
    method: "POST",
    json: { reason },
  }),

  // Admin — analytics and audit
  adminAnalytics: (days = 30) => request(`/admin/analytics?days=${days}`),
  adminAuditLogs: (limit = 20) => request(`/admin/audit-logs?limit=${limit}`),

  // Application
  projects: () => request("/projects"),
  project: (id) => request(`/projects/${id}`),
  createProject: (p) => request("/projects", { method: "POST", json: p }),
  deleteProject: (id) => request(`/projects/${id}`, { method: "DELETE" }),
  videos: () => request("/videos"),
  video: (id) => request(`/videos/${id}`),
  videoBlob: (id) => request(`/videos/${id}/file`, { blob: true }),
  uploadVideo: (projectId, file) => {
    const form = new FormData();
    form.append("project_id", projectId);
    form.append("file", file);
    return request("/videos/upload", { method: "POST", form });
  },
  deleteVideo: (id) => request(`/videos/${id}`, { method: "DELETE" }),
  frames: (id) => request(`/videos/${id}/frames`),
  product: (id) => request(`/videos/${id}/product`),
  createGeneration: (videoId, p) => request(`/videos/${videoId}/generations`, { method: "POST", json: p }),
  generations: () => request("/generations"),
  generation: (id) => request(`/generations/${id}`),
  deleteGeneration: (id) => request(`/generations/${id}`, { method: "DELETE" }),
  images: (genId) => request(`/generations/${genId}/images`),
  imageBlob: (imageId) => request(`/images/${imageId}/download`, { blob: true }),
  jobs: () => request("/jobs"),
};
