// Shared utilities used across all CivicSense AI pages.
const API_BASE = ""; // same origin

function toast(message, type = "info") {
  let wrap = document.querySelector(".toast-wrap");
  if (!wrap) {
    wrap = document.createElement("div");
    wrap.className = "toast-wrap";
    document.body.appendChild(wrap);
  }
  const el = document.createElement("div");
  el.className = `toast ${type}`;
  el.textContent = message;
  wrap.appendChild(el);
  setTimeout(() => el.remove(), 5000);
}

async function api(path, options = {}) {
  const res = await fetch(API_BASE + path, options);
  let data = null;
  try { data = await res.json(); } catch (e) { /* no body */ }
  if (!res.ok) {
    const msg = (data && data.detail) || `Request failed (${res.status})`;
    throw new Error(msg);
  }
  return data;
}

function adminToken() {
  return sessionStorage.getItem("civicsense_admin_token") || "";
}

function requireAdminOrRedirect() {
  if (!adminToken()) window.location.href = "admin.html";
}

function authHeaders() {
  return { Authorization: `Bearer ${adminToken()}` };
}

// Stable per-browser device id, used only to prevent double-upvoting the
// same complaint from the same device (no personal data involved).
function getDeviceId() {
  let id = localStorage.getItem("civicsense_device_id");
  if (!id) {
    id = "dev-" + Math.random().toString(36).slice(2) + Date.now().toString(36);
    localStorage.setItem("civicsense_device_id", id);
  }
  return id;
}

function fmtCountdown(seconds) {
  if (seconds === null || seconds === undefined) return "—";
  const overdue = seconds < 0;
  const abs = Math.abs(seconds);
  const d = Math.floor(abs / 86400);
  const h = Math.floor((abs % 86400) / 3600);
  const m = Math.floor((abs % 3600) / 60);
  let str = "";
  if (d > 0) str = `${d}d ${h}h`;
  else if (h > 0) str = `${h}h ${m}m`;
  else str = `${m}m`;
  return overdue ? `${str} overdue` : `${str} left`;
}

function badge(text, cls) {
  return `<span class="badge badge-${cls}">${text}</span>`;
}

function escapeHtml(str) {
  const div = document.createElement("div");
  div.textContent = str ?? "";
  return div.innerHTML;
}
