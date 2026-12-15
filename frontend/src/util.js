import { useEffect, useState } from "react";

const HEX = /^#[0-9A-Fa-f]{6}$/;
export const isHex = (v) => HEX.test(v);

// Same rule as the backend: ignore non-digits, drop a leading 0091 / 91, then 10 digits starting 6-9.
export function isIndianMobile(value) {
  let d = (value || "").replace(/\D/g, "");
  if (d.length === 14 && d.startsWith("0091")) d = d.slice(4);
  else if (d.length === 12 && d.startsWith("91")) d = d.slice(2);
  return /^[6-9]\d{9}$/.test(d);
}

export function validateTeaser(f) {
  const e = {};
  if (!isHex(f.primary_color)) e.primary_color = "Use #RRGGBB, for example #153A62";
  if (!isHex(f.secondary_color)) e.secondary_color = "Use #RRGGBB, for example #A9D6E5";
  if (!/^\d{4}-\d{2}-\d{2}$/.test(f.launch_date)) e.launch_date = "Choose a launch date";
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(f.contact_email) || f.contact_email.length > 120) e.contact_email = "Enter a valid email (max 120 characters)";
  if (!isIndianMobile(f.mobile_number)) e.mobile_number = "10-digit Indian mobile starting 6-9 (+91 optional)";
  return e;
}

const MON = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"];
export function badgeDate(iso) {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(iso || "");
  return m ? `${m[3]} ${MON[+m[2] - 1] ?? "---"} ${m[1]}` : "-- --- ----";
}
export const fmtDate = (s) => (s ? new Date(s).toLocaleString() : "");

// Launch dates are shown as DD-MM-YYYY everywhere in the app.
export function fmtDMY(iso) {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(iso || "");
  return match ? `${match[3]}-${match[2]}-${match[1]}` : iso || "";
}

export function fmtBytes(bytes) {
  if (bytes === null || bytes === undefined || Number.isNaN(Number(bytes))) return "—";
  const value = Math.max(0, Number(bytes));
  if (value < 1024) return `${value} B`;
  const units = ["KB", "MB", "GB", "TB"];
  let size = value / 1024;
  let unit = 0;
  while (size >= 1024 && unit < units.length - 1) { size /= 1024; unit += 1; }
  return `${size >= 100 ? size.toFixed(0) : size >= 10 ? size.toFixed(1) : size.toFixed(2)} ${units[unit]}`;
}

export function fmtDuration(seconds) {
  if (seconds === null || seconds === undefined) return "—";
  const total = Math.max(0, Math.round(Number(seconds)));
  if (total < 60) return `${total}s`;
  const minutes = Math.floor(total / 60);
  const rest = total % 60;
  if (minutes < 60) return rest ? `${minutes}m ${rest}s` : `${minutes}m`;
  const hours = Math.floor(minutes / 60);
  const mins = minutes % 60;
  return mins ? `${hours}h ${mins}m` : `${hours}h`;
}

const SHORT_MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
export function fmtDay(iso) {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(iso || "");
  return match ? `${SHORT_MONTHS[+match[2] - 1] ?? "?"} ${+match[3]}` : "";
}

export function mix(hex, amount) {
  if (!isHex(hex)) return "#ffffff";
  const c = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16));
  return "#" + c.map((v) => Math.round(v + (255 - v) * amount).toString(16).padStart(2, "0")).join("");
}

// Poll fn() every `interval` ms until until(data) is true (or a 404 occurs).
export function usePoll(fn, deps, { interval = 3000, until } = {}) {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  useEffect(() => {
    let stop = false, timer;
    const tick = async () => {
      try {
        const d = await fn();
        if (stop) return;
        setData(d); setError(null);
        if (until && until(d)) return;
      } catch (e) {
        if (stop) return;
        setError(e);
        if (e.status === 404 || e.status === 401) return;
      }
      timer = setTimeout(tick, interval);
    };
    tick();
    return () => { stop = true; clearTimeout(timer); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);
  return { data, error };
}

// ---- colour helpers and the fixed brand palette (sampled from the design reference)
export const PRESETS = [
  { name: "Light grey", hex: "#E4E4E4" }, { name: "Brown", hex: "#403734" }, { name: "Orange", hex: "#FE8A01" },
  { name: "Charcoal", hex: "#38322F" }, { name: "Black", hex: "#111111" }, { name: "Navy", hex: "#153A62" },
  { name: "Sky", hex: "#A9D6E5" }, { name: "Forest", hex: "#0B3D2E" }, { name: "Amber", hex: "#FFC107" },
  { name: "Crimson", hex: "#B3261E" }, { name: "Teal", hex: "#0E7C86" },
];

const rgb = (hex) => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16));
const toHex = (c) => "#" + c.map((v) => Math.max(0, Math.min(255, Math.round(v))).toString(16).padStart(2, "0")).join("");
export const shade = (hex, f) => (isHex(hex) ? toHex(rgb(hex).map((v) => v * f)) : "#111111");
export function luminance(hex) {
  if (!isHex(hex)) return 0;
  const c = rgb(hex).map((v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; });
  return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];
}
// readable ink colour (black or white) for text/icons placed on this background
export const inkOn = (hex) => (luminance(hex) > 0.35 ? "#111111" : "#FFFFFF");
