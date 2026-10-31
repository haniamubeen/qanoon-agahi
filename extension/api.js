/**
 * api.js – Shared API client for the Qanoon Agahi browser extension.
 *
 * Uses chrome.storage.local for JWT tokens (not localStorage).
 * Mirrors the frontend api.js logic for auth & query endpoints.
 */

const API_BASE = 'http://localhost:8000';

// ── Token Storage (chrome.storage.local) ────────────────────────────────────

async function getAccessToken() {
  const data = await chrome.storage.local.get('qa_access_token');
  return data.qa_access_token || null;
}

async function getRefreshToken() {
  const data = await chrome.storage.local.get('qa_refresh_token');
  return data.qa_refresh_token || null;
}

async function setTokens(accessToken, refreshToken) {
  await chrome.storage.local.set({
    qa_access_token: accessToken,
    qa_refresh_token: refreshToken,
  });
}

async function clearTokens() {
  await chrome.storage.local.remove([
    'qa_access_token',
    'qa_refresh_token',
    'qa_user',
  ]);
}

async function getStoredUser() {
  const data = await chrome.storage.local.get('qa_user');
  return data.qa_user || null;
}

async function setStoredUser(user) {
  await chrome.storage.local.set({ qa_user: user });
}


// ── Core Fetch Wrapper ──────────────────────────────────────────────────────

async function apiFetch(endpoint, options = {}) {
  const url = `${API_BASE}${endpoint}`;
  const token = await getAccessToken();

  const headers = { ...options.headers };

  if (!(options.body instanceof FormData)) {
    headers['Content-Type'] = headers['Content-Type'] || 'application/json';
  }

  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }

  let response = await fetch(url, { ...options, headers });

  // If 401 and we have a refresh token, try refreshing
  if (response.status === 401) {
    const refreshed = await refreshAccessToken();
    if (refreshed) {
      const newToken = await getAccessToken();
      headers['Authorization'] = `Bearer ${newToken}`;
      response = await fetch(url, { ...options, headers });
    }
  }

  return response;
}

async function refreshAccessToken() {
  const refreshToken = await getRefreshToken();
  if (!refreshToken) return false;

  try {
    const res = await fetch(`${API_BASE}/api/auth/refresh`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ refresh_token: refreshToken }),
    });

    if (!res.ok) {
      await clearTokens();
      return false;
    }

    const data = await res.json();
    await chrome.storage.local.set({ qa_access_token: data.access_token });
    return true;
  } catch {
    await clearTokens();
    return false;
  }
}


// ── Error Format Helper ─────────────────────────────────────────────────────

function formatErrorDetail(detail, fallback) {
  if (!detail) return fallback;
  if (typeof detail === 'string') return detail;
  if (Array.isArray(detail)) {
    return detail.map(d => d.msg || (d.loc ? `${d.loc.join('.')}: ${d.type}` : JSON.stringify(d))).join('; ');
  }
  if (typeof detail === 'object') {
    return detail.message || detail.msg || JSON.stringify(detail);
  }
  return String(detail);
}

// ── Auth API ────────────────────────────────────────────────────────────────

async function apiLogin(email, password) {
  const res = await fetch(`${API_BASE}/api/auth/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email, password }),
  });

  if (!res.ok) {
    const errData = await res.json().catch(() => ({}));
    throw new Error(formatErrorDetail(errData.detail, 'Login failed'));
  }

  const data = await res.json();
  await setTokens(data.access_token, data.refresh_token);
  await setStoredUser(data.user);
  return data;
}

async function apiLogout() {
  await clearTokens();
}

async function apiCheckAuth() {
  const token = await getAccessToken();
  if (!token) return null;

  try {
    const res = await apiFetch('/api/auth/me');
    if (!res.ok) return null;
    const user = await res.json();
    await setStoredUser(user);
    return user;
  } catch {
    return null;
  }
}


// ── Query API ───────────────────────────────────────────────────────────────

async function apiQueryText(query) {
  const res = await apiFetch('/api/query/text', {
    method: 'POST',
    body: JSON.stringify({ query }),
  });

  if (!res.ok) {
    const errData = await res.json().catch(() => ({}));
    const err = new Error(formatErrorDetail(errData.detail, `Query failed (${res.status})`));
    err.status = res.status;
    throw err;
  }

  return res.json();
}
