/**
 * api.js – Centralized API client for Qanoon Agahi frontend.
 *
 * Wraps fetch() with automatic JWT token injection and refresh logic.
 * All backend communication goes through this module.
 */

const API_BASE = 'http://localhost:8000';

// ── Token Storage ───────────────────────────────────────────────────────────
export function getAccessToken() {
  return localStorage.getItem('qa_access_token');
}

export function getRefreshToken() {
  return localStorage.getItem('qa_refresh_token');
}

export function setTokens(accessToken, refreshToken) {
  localStorage.setItem('qa_access_token', accessToken);
  localStorage.setItem('qa_refresh_token', refreshToken);
}

export function clearTokens() {
  localStorage.removeItem('qa_access_token');
  localStorage.removeItem('qa_refresh_token');
  localStorage.removeItem('qa_user');
}

export function getStoredUser() {
  const raw = localStorage.getItem('qa_user');
  if (!raw) return null;
  try {
    return JSON.parse(raw);
  } catch {
    return null;
  }
}

export function setStoredUser(user) {
  localStorage.setItem('qa_user', JSON.stringify(user));
}


// ── Core Fetch Wrapper ──────────────────────────────────────────────────────
/**
 * Make an authenticated API request. Automatically attaches JWT Bearer token.
 * If the request fails with 401, attempts a token refresh and retries once.
 */
async function apiFetch(endpoint, options = {}) {
  const url = `${API_BASE}${endpoint}`;
  const token = getAccessToken();

  const headers = { ...options.headers };

  // Don't set Content-Type for FormData (browser sets multipart boundary)
  if (!(options.body instanceof FormData)) {
    headers['Content-Type'] = headers['Content-Type'] || 'application/json';
  }

  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }

  let response = await fetch(url, { ...options, headers });

  // If 401 and we have a refresh token, try refreshing
  if (response.status === 401 && getRefreshToken()) {
    const refreshed = await refreshAccessToken();
    if (refreshed) {
      headers['Authorization'] = `Bearer ${getAccessToken()}`;
      response = await fetch(url, { ...options, headers });
    }
  }

  return response;
}

async function refreshAccessToken() {
  const refreshToken = getRefreshToken();
  if (!refreshToken) return false;

  try {
    const res = await fetch(`${API_BASE}/api/auth/refresh`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ refresh_token: refreshToken }),
    });

    if (!res.ok) {
      clearTokens();
      return false;
    }

    const data = await res.json();
    localStorage.setItem('qa_access_token', data.access_token);
    return true;
  } catch {
    clearTokens();
    return false;
  }
}


function formatErrorDetail(detail, fallback) {
  if (!detail) return fallback;
  if (typeof detail === 'string') return detail;
  if (Array.isArray(detail)) {
    return detail.map(d => d.msg || JSON.stringify(d)).join('; ');
  }
  if (typeof detail === 'object') {
    return detail.message || detail.msg || JSON.stringify(detail);
  }
  return String(detail);
}

// ── Auth API ────────────────────────────────────────────────────────────────
export async function apiRegister(email, fullName, password, city, dob) {
  const res = await fetch(`${API_BASE}/api/auth/register`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email, full_name: fullName, password, city, dob }),
  });
  const data = await res.json();
  if (!res.ok) throw new Error(formatErrorDetail(data.detail, 'Registration failed'));
  return data;
}

export async function apiLogin(email, password) {
  const res = await fetch(`${API_BASE}/api/auth/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email, password }),
  });
  const data = await res.json();
  if (!res.ok) throw new Error(formatErrorDetail(data.detail, 'Login failed'));

  setTokens(data.access_token, data.refresh_token);
  setStoredUser(data.user);
  return data;
}

export async function apiLogout() {
  try {
    await apiFetch('/api/auth/logout', { method: 'POST' });
  } catch { /* ignore */ }
  clearTokens();
}

export async function apiGetMe() {
  const res = await apiFetch('/api/auth/me');
  if (!res.ok) throw new Error('Failed to fetch profile');
  return res.json();
}

export async function apiUpdateProfile(data) {
  const res = await apiFetch('/api/auth/me', {
    method: 'PUT',
    body: JSON.stringify(data),
  });
  if (!res.ok) throw new Error('Failed to update profile');
  return res.json();
}


// ── Query API (Protected) ──────────────────────────────────────────────────
export async function apiQueryText(query, sessionId = null) {
  const body = { query };
  if (sessionId) body.session_id = sessionId;

  const res = await apiFetch('/api/query/text', {
    method: 'POST',
    body: JSON.stringify(body),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(formatErrorDetail(err.detail, 'Query failed'));
  }
  return res.json();
}

export async function apiQueryVoice(audioFile) {
  const formData = new FormData();
  formData.append('file', audioFile);

  const res = await apiFetch('/api/query/voice', {
    method: 'POST',
    body: formData,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || 'Voice query failed');
  }
  return res.json();
}


// ── Admin API (Protected + Admin Role) ──────────────────────────────────────
export async function apiAdminStats() {
  const res = await apiFetch('/api/admin/stats');
  if (!res.ok) throw new Error('Failed to fetch admin stats');
  return res.json();
}

export async function apiAdminUsers(params = {}) {
  const query = new URLSearchParams();
  if (params.search) query.set('search', params.search);
  if (params.status && params.status !== 'all') query.set('status', params.status);
  if (params.page) query.set('page', params.page);
  if (params.per_page) query.set('per_page', params.per_page);
  if (params.sort_by) query.set('sort_by', params.sort_by);
  if (params.sort_dir) query.set('sort_dir', params.sort_dir);

  const res = await apiFetch(`/api/admin/users?${query.toString()}`);
  if (!res.ok) throw new Error('Failed to fetch users');
  return res.json();
}

export async function apiAdminToggleUser(userId, isActive) {
  const res = await apiFetch(`/api/admin/users/${userId}/status`, {
    method: 'PUT',
    body: JSON.stringify({ is_active: isActive }),
  });
  if (!res.ok) throw new Error('Failed to update user status');
  return res.json();
}

export async function apiAdminDeleteUser(userId) {
  const res = await apiFetch(`/api/admin/users/${userId}`, {
    method: 'DELETE',
  });
  if (!res.ok) throw new Error('Failed to delete user');
  return res.json();
}


// ── Chat History API (Protected) ────────────────────────────────────────────

export async function apiCreateChatSession(title) {
  const res = await apiFetch('/api/chat/sessions', {
    method: 'POST',
    body: JSON.stringify({ title }),
  });
  if (!res.ok) throw new Error('Failed to create chat session');
  return res.json();
}

export async function apiListChatSessions() {
  const res = await apiFetch('/api/chat/sessions');
  if (!res.ok) throw new Error('Failed to load chat history');
  return res.json();
}

export async function apiGetChatSession(sessionId) {
  const res = await apiFetch(`/api/chat/sessions/${sessionId}`);
  if (!res.ok) throw new Error('Failed to load chat session');
  return res.json();
}

export async function apiAddChatMessage(sessionId, role, content, structuredData = null) {
  const res = await apiFetch(`/api/chat/sessions/${sessionId}/messages`, {
    method: 'POST',
    body: JSON.stringify({ role, content, structured_data: structuredData }),
  });
  if (!res.ok) throw new Error('Failed to save message');
  return res.json();
}

export async function apiRenameChatSession(sessionId, title) {
  const res = await apiFetch(`/api/chat/sessions/${sessionId}`, {
    method: 'PUT',
    body: JSON.stringify({ title }),
  });
  if (!res.ok) throw new Error('Failed to rename session');
  return res.json();
}

export async function apiDeleteChatSession(sessionId) {
  const res = await apiFetch(`/api/chat/sessions/${sessionId}`, {
    method: 'DELETE',
  });
  if (!res.ok) throw new Error('Failed to delete session');
  return res.json();
}


// ── TTS API (Protected) ─────────────────────────────────────────────────────

async function _extractTTSError(res, fallback) {
  try {
    const data = await res.json();
    if (data && data.detail) return typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail);
  } catch {
    // Ignore non-JSON error bodies
  }
  return fallback;
}

export async function apiTTSPrepare(text, language = 'english', voice = null, signal = undefined) {
  const body = { text, language };
  if (voice) body.voice = voice;

  const res = await apiFetch('/api/tts/prepare', {
    method: 'POST',
    body: JSON.stringify(body),
    signal,
  });
  if (!res.ok) throw new Error(await _extractTTSError(res, 'TTS prepare failed'));
  return res.json();
}

export async function apiTTSCancel() {
  try {
    await apiFetch('/api/tts/cancel', { method: 'POST' });
  } catch {
    // Best-effort cancellation
  }
}

export async function apiTTSSpeak(text, language = 'english', voice = null, rate = '+0%', options = {}) {
  const body = { text, language, rate };
  if (voice) body.voice = voice;
  if (options.skipTranslit) body.skip_translit = true;

  const res = await apiFetch('/api/tts/speak', {
    method: 'POST',
    body: JSON.stringify(body),
    signal: options.signal,
  });
  if (!res.ok) throw new Error(await _extractTTSError(res, 'TTS generation failed'));
  return res.blob(); // Returns audio/wav or audio/mpeg blob
}

export async function apiTTSVoices() {
  const res = await apiFetch('/api/tts/voices');
  if (!res.ok) throw new Error('Failed to fetch voices');
  return res.json();
}
