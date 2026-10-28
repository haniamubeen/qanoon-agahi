/**
 * popup.js – Login/auth logic for the Qanoon Agahi extension popup.
 *
 * Handles sign-in via the backend JWT API and stores tokens in chrome.storage.local.
 * Broadcasts auth state changes to content scripts via the background service worker.
 */

const API_BASE = 'http://localhost:8000';

// ── DOM Elements ────────────────────────────────────────────────────────────

const loginForm = document.getElementById('login-form');
const userInfo = document.getElementById('user-info');
const emailInput = document.getElementById('email');
const passwordInput = document.getElementById('password');
const loginBtn = document.getElementById('login-btn');
const logoutBtn = document.getElementById('logout-btn');
const errorMsg = document.getElementById('error-msg');
const userName = document.getElementById('user-name');
const userEmail = document.getElementById('user-email');
const userAvatar = document.getElementById('user-avatar');


// ── Init: Check stored auth state ───────────────────────────────────────────

document.addEventListener('DOMContentLoaded', async () => {
  const data = await chrome.storage.local.get(['qa_access_token', 'qa_user']);

  if (data.qa_access_token && data.qa_user) {
    showLoggedIn(data.qa_user);
  } else {
    showLoginForm();
  }
});


// ── Login Handler ───────────────────────────────────────────────────────────

loginBtn.addEventListener('click', handleLogin);

emailInput.addEventListener('keydown', (e) => {
  if (e.key === 'Enter') passwordInput.focus();
});

passwordInput.addEventListener('keydown', (e) => {
  if (e.key === 'Enter') handleLogin();
});

async function handleLogin() {
  const email = emailInput.value.trim();
  const password = passwordInput.value;

  if (!email || !password) {
    showError('Please enter both email and password.');
    return;
  }

  loginBtn.disabled = true;
  loginBtn.textContent = 'Signing in…';
  hideError();

  try {
    const res = await fetch(`${API_BASE}/api/auth/login`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email, password }),
    });

    if (!res.ok) {
      const errData = await res.json().catch(() => ({}));
      throw new Error(errData.detail || `Login failed (${res.status})`);
    }

    const data = await res.json();

    // Store tokens and user info
    await chrome.storage.local.set({
      qa_access_token: data.access_token,
      qa_refresh_token: data.refresh_token,
      qa_user: data.user,
    });

    // Broadcast auth change to all content scripts
    chrome.runtime.sendMessage({
      type: 'QANOON_AUTH_CHANGED',
      isLoggedIn: true,
      user: data.user,
    });

    showLoggedIn(data.user);
  } catch (err) {
    showError(err.message || 'Could not connect to backend. Is it running on localhost:8000?');
  } finally {
    loginBtn.disabled = false;
    loginBtn.textContent = 'Sign In';
  }
}


// ── Logout Handler ──────────────────────────────────────────────────────────

logoutBtn.addEventListener('click', async () => {
  await chrome.storage.local.remove([
    'qa_access_token',
    'qa_refresh_token',
    'qa_user',
  ]);

  // Broadcast auth change
  chrome.runtime.sendMessage({
    type: 'QANOON_AUTH_CHANGED',
    isLoggedIn: false,
    user: null,
  });

  showLoginForm();
});


// ── UI State Helpers ────────────────────────────────────────────────────────

function showLoggedIn(user) {
  loginForm.style.display = 'none';
  userInfo.classList.add('visible');

  const name = user.full_name || user.email || 'User';
  userName.textContent = name;
  userEmail.textContent = user.email || '';
  userAvatar.textContent = name.charAt(0).toUpperCase();
}

function showLoginForm() {
  loginForm.style.display = 'flex';
  userInfo.classList.remove('visible');
  emailInput.value = '';
  passwordInput.value = '';
  emailInput.focus();
}

function showError(msg) {
  errorMsg.textContent = msg;
  errorMsg.classList.add('visible');
}

function hideError() {
  errorMsg.classList.remove('visible');
}
