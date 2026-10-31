/**
 * content.js – Content script for Qanoon Agahi browser extension.
 *
 * Injects a floating ⚖️ chat bubble on every webpage.
 * Clicking the bubble opens a mini chat panel (iframe overlay).
 * Also listens for context menu messages from the background service worker.
 */

(function () {
  'use strict';

  // Prevent double-injection
  if (document.getElementById('qanoon-agahi-root')) return;

  // ── Create Root Container ───────────────────────────────────────────────

  const root = document.createElement('div');
  root.id = 'qanoon-agahi-root';
  document.body.appendChild(root);

  // ── Create Shadow DOM (isolate styles from host page) ─────────────────

  const shadow = root.attachShadow({ mode: 'closed' });

  // Inject styles into shadow DOM
  const style = document.createElement('style');
  style.textContent = `
    /* ── Floating Bubble ────────────────────────────────────────────── */
    .qa-bubble {
      position: fixed;
      bottom: 24px;
      right: 24px;
      width: 56px;
      height: 56px;
      border-radius: 50%;
      background: linear-gradient(135deg, #93C572 0%, #6B9B4E 100%);
      border: none;
      cursor: pointer;
      display: flex;
      align-items: center;
      justify-content: center;
      box-shadow: 0 4px 20px rgba(147, 197, 114, 0.4), 0 2px 8px rgba(0,0,0,0.15);
      transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
      z-index: 2147483647;
      font-size: 24px;
      line-height: 1;
      animation: qa-pulse 2s ease-in-out infinite;
    }

    .qa-bubble:hover {
      transform: scale(1.1);
      box-shadow: 0 6px 28px rgba(147, 197, 114, 0.6), 0 4px 12px rgba(0,0,0,0.2);
    }

    .qa-bubble:active {
      transform: scale(0.95);
    }

    .qa-bubble.qa-open {
      animation: none;
      background: linear-gradient(135deg, #ef4444 0%, #dc2626 100%);
      box-shadow: 0 4px 20px rgba(239, 68, 68, 0.4);
    }

    .qa-bubble.qa-open:hover {
      box-shadow: 0 6px 28px rgba(239, 68, 68, 0.6);
    }

    @keyframes qa-pulse {
      0%, 100% { box-shadow: 0 4px 20px rgba(147, 197, 114, 0.4), 0 2px 8px rgba(0,0,0,0.15); }
      50% { box-shadow: 0 4px 24px rgba(147, 197, 114, 0.6), 0 2px 10px rgba(0,0,0,0.2); }
    }

    /* ── Chat Panel ─────────────────────────────────────────────────── */
    .qa-panel {
      position: fixed;
      bottom: 92px;
      right: 24px;
      width: 380px;
      height: 540px;
      border-radius: 16px;
      overflow: hidden;
      background: #fafdf6;
      border: 1px solid #e2e8f0;
      box-shadow: 0 20px 60px rgba(0,0,0,0.15), 0 4px 16px rgba(0,0,0,0.1);
      z-index: 2147483646;
      display: none;
      flex-direction: column;
      font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', system-ui, sans-serif;
      animation: qa-slide-up 0.3s cubic-bezier(0.4, 0, 0.2, 1);
    }

    .qa-panel.qa-visible {
      display: flex;
    }

    @keyframes qa-slide-up {
      from { opacity: 0; transform: translateY(16px) scale(0.96); }
      to { opacity: 1; transform: translateY(0) scale(1); }
    }

    /* ── Panel Header ───────────────────────────────────────────────── */
    .qa-header {
      display: flex;
      align-items: center;
      gap: 10px;
      padding: 12px 16px;
      background: linear-gradient(135deg, #93C572 0%, #6B9B4E 100%);
      color: white;
      flex-shrink: 0;
    }

    .qa-header-logo { font-size: 20px; }

    .qa-header-title {
      font-size: 14px;
      font-weight: 700;
      letter-spacing: 0.3px;
      flex: 1;
    }

    .qa-header-sub {
      font-size: 10px;
      opacity: 0.85;
      font-weight: 500;
    }

    /* ── Auth Banner ─────────────────────────────────────────────────── */
    .qa-auth-banner {
      padding: 16px;
      text-align: center;
      background: #fef3cd;
      border-bottom: 1px solid #fde68a;
      font-size: 12px;
      color: #92400e;
    }

    .qa-auth-banner a {
      color: #3A5F0B;
      font-weight: 700;
      cursor: pointer;
      text-decoration: underline;
    }

    /* ── Messages Area ───────────────────────────────────────────────── */
    .qa-messages {
      flex: 1;
      overflow-y: auto;
      padding: 12px;
      display: flex;
      flex-direction: column;
      gap: 10px;
    }

    .qa-messages::-webkit-scrollbar { width: 4px; }
    .qa-messages::-webkit-scrollbar-thumb { background: #cbd5e1; border-radius: 4px; }

    .qa-welcome {
      text-align: center;
      padding: 32px 16px;
      color: #64748b;
      font-size: 12px;
      line-height: 1.6;
    }

    .qa-welcome-icon {
      font-size: 40px;
      margin-bottom: 8px;
    }

    .qa-welcome h3 {
      font-size: 15px;
      font-weight: 700;
      color: #3A5F0B;
      margin: 4px 0 8px;
    }

    /* ── User Message ────────────────────────────────────────────────── */
    .qa-msg-user {
      align-self: flex-end;
      max-width: 85%;
      padding: 10px 14px;
      background: linear-gradient(135deg, #93C572, #7AB55A);
      color: white;
      border-radius: 16px 16px 4px 16px;
      font-size: 13px;
      line-height: 1.5;
      word-wrap: break-word;
    }

    /* ── Assistant Message ────────────────────────────────────────────── */
    .qa-msg-assistant {
      align-self: flex-start;
      max-width: 92%;
      width: 100%;
    }

    .qa-response-card {
      background: white;
      border: 1px solid #e2e8f0;
      border-radius: 12px;
      overflow: hidden;
    }

    .qa-response-summary {
      padding: 12px 14px;
      font-size: 12.5px;
      line-height: 1.7;
      color: #334155;
      border-bottom: 1px solid #f1f5f9;
    }

    .qa-response-meta {
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
      padding: 8px 14px;
      background: #f8fafc;
    }

    .qa-tag {
      display: inline-flex;
      align-items: center;
      gap: 4px;
      padding: 3px 8px;
      border-radius: 6px;
      font-size: 10px;
      font-weight: 600;
    }

    .qa-tag-doc { background: #fef3c7; color: #92400e; }
    .qa-tag-lawyer { background: #dbeafe; color: #1e40af; }
    .qa-tag-court { background: #fce7f3; color: #9d174d; }

    .qa-response-steps {
      padding: 10px 14px;
    }

    .qa-response-steps h4 {
      font-size: 11px;
      font-weight: 700;
      color: #64748b;
      text-transform: uppercase;
      letter-spacing: 0.5px;
      margin: 0 0 8px;
    }

    .qa-step {
      display: flex;
      gap: 8px;
      padding: 6px 0;
      font-size: 12px;
      color: #475569;
      line-height: 1.5;
    }

    .qa-step-num {
      flex-shrink: 0;
      width: 20px;
      height: 20px;
      border-radius: 50%;
      background: #93C572;
      color: white;
      font-size: 10px;
      font-weight: 700;
      display: flex;
      align-items: center;
      justify-content: center;
      margin-top: 1px;
    }

    /* ── Loading Indicator ───────────────────────────────────────────── */
    .qa-loading {
      align-self: flex-start;
      display: flex;
      align-items: center;
      gap: 8px;
      padding: 10px 14px;
      background: white;
      border: 1px solid #e2e8f0;
      border-radius: 12px;
      font-size: 12px;
      color: #64748b;
    }

    .qa-dots { display: flex; gap: 3px; }
    .qa-dot {
      width: 6px; height: 6px;
      border-radius: 50%;
      background: #93C572;
      animation: qa-bounce 1.2s ease-in-out infinite;
    }
    .qa-dot:nth-child(2) { animation-delay: 0.15s; }
    .qa-dot:nth-child(3) { animation-delay: 0.3s; }

    @keyframes qa-bounce {
      0%, 100% { opacity: 0.3; transform: translateY(0); }
      50% { opacity: 1; transform: translateY(-4px); }
    }

    /* ── Error Message ───────────────────────────────────────────────── */
    .qa-error {
      padding: 10px 14px;
      background: #fef2f2;
      border: 1px solid #fecaca;
      border-radius: 10px;
      font-size: 12px;
      color: #dc2626;
      text-align: center;
    }

    /* ── Input Area ──────────────────────────────────────────────────── */
    .qa-input-area {
      display: flex;
      align-items: center;
      gap: 8px;
      padding: 10px 12px;
      border-top: 1px solid #e2e8f0;
      background: white;
      flex-shrink: 0;
    }

    .qa-input {
      flex: 1;
      border: 1px solid #e2e8f0;
      border-radius: 10px;
      padding: 8px 12px;
      font-size: 13px;
      outline: none;
      background: #f8fafc;
      color: #1e293b;
      transition: border-color 0.2s;
      font-family: inherit;
    }

    .qa-input:focus {
      border-color: #93C572;
      background: white;
    }

    .qa-input::placeholder { color: #94a3b8; }

    .qa-send-btn {
      width: 36px;
      height: 36px;
      border-radius: 10px;
      border: none;
      background: linear-gradient(135deg, #93C572, #6B9B4E);
      color: white;
      cursor: pointer;
      display: flex;
      align-items: center;
      justify-content: center;
      transition: all 0.2s;
      flex-shrink: 0;
    }

    .qa-send-btn:hover { transform: scale(1.05); }
    .qa-send-btn:disabled { opacity: 0.5; cursor: not-allowed; transform: none; }

    .qa-send-btn svg {
      width: 16px;
      height: 16px;
    }

    /* ── Disclaimer ──────────────────────────────────────────────────── */
    .qa-disclaimer {
      padding: 6px 12px;
      font-size: 9px;
      color: #94a3b8;
      text-align: center;
      background: #f8fafc;
      border-top: 1px solid #f1f5f9;
      flex-shrink: 0;
    }
  `;
  shadow.appendChild(style);

  // ── Create Floating Bubble ──────────────────────────────────────────────

  const bubble = document.createElement('button');
  bubble.className = 'qa-bubble';
  bubble.innerHTML = '⚖️';
  bubble.title = 'Qanoon Agahi — Legal Rights Advisor';
  shadow.appendChild(bubble);

  // ── Create Chat Panel ───────────────────────────────────────────────────

  const panel = document.createElement('div');
  panel.className = 'qa-panel';
  panel.innerHTML = `
    <div class="qa-header">
      <span class="qa-header-logo">⚖️</span>
      <div>
        <div class="qa-header-title">Qanoon Agahi</div>
        <div class="qa-header-sub">AI Legal Rights Advisor · Pakistan</div>
      </div>
    </div>
    <div id="qa-auth-banner" class="qa-auth-banner" style="display:none">
      Please <a id="qa-login-link">log in</a> via the extension popup to ask questions.
    </div>
    <div class="qa-messages" id="qa-messages">
      <div class="qa-welcome">
        <div class="qa-welcome-icon">⚖️</div>
        <h3>Qanoon Agahi</h3>
        <p>Ask any legal question about Pakistani law.<br>
        Highlight text on any page and right-click → "Ask Qanoon Agahi".</p>
      </div>
    </div>
    <div class="qa-input-area">
      <input class="qa-input" id="qa-input" type="text" placeholder="Ask a legal question…" autocomplete="off" />
      <button class="qa-send-btn" id="qa-send" title="Send">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
          <line x1="22" y1="2" x2="11" y2="13"></line>
          <polygon points="22 2 15 22 11 13 2 9 22 2"></polygon>
        </svg>
      </button>
    </div>
    <div class="qa-disclaimer">
      ⚠️ Educational summary only — not legal advice. Consult a qualified lawyer.
    </div>
  `;
  shadow.appendChild(panel);

  // ── State ───────────────────────────────────────────────────────────────

  let isOpen = false;
  let isLoggedIn = false;
  let isSending = false;

  const messagesEl = shadow.getElementById('qa-messages');
  const inputEl = shadow.getElementById('qa-input');
  const sendBtn = shadow.getElementById('qa-send');
  const authBanner = shadow.getElementById('qa-auth-banner');
  const loginLink = shadow.getElementById('qa-login-link');

  // ── Toggle Panel ────────────────────────────────────────────────────────

  bubble.addEventListener('click', () => {
    isOpen = !isOpen;
    panel.classList.toggle('qa-visible', isOpen);
    bubble.classList.toggle('qa-open', isOpen);
    bubble.innerHTML = isOpen ? '✕' : '⚖️';

    if (isOpen) {
      inputEl.focus();
      checkAuth();
    }
  });

  // Login link opens popup
  loginLink.addEventListener('click', () => {
    chrome.runtime.sendMessage({ type: 'QANOON_OPEN_POPUP' });
  });

  // ── Check Auth State ────────────────────────────────────────────────────

  async function checkAuth() {
    try {
      const data = await chrome.storage.local.get(['qa_access_token', 'qa_user']);
      isLoggedIn = !!data.qa_access_token;
      authBanner.style.display = isLoggedIn ? 'none' : 'block';
      inputEl.disabled = !isLoggedIn;
      inputEl.placeholder = isLoggedIn
        ? 'Ask a legal question…'
        : 'Please log in first…';
    } catch {
      isLoggedIn = false;
    }
  }

  // ── Send Query ──────────────────────────────────────────────────────────

  async function sendQuery(query) {
    if (!query || !query.trim() || isSending) return;

    // Verify authentication from storage dynamically
    let token = null;
    try {
      const data = await chrome.storage.local.get(['qa_access_token']);
      token = data ? data.qa_access_token : null;
    } catch (e) {
      console.warn('[QA] Storage read error:', e);
    }

    if (!token) {
      isLoggedIn = false;
      authBanner.style.display = 'block';
      inputEl.placeholder = 'Please log in first…';
      addError('Please log in first by clicking the ⚖️ Qanoon Agahi extension icon in your browser toolbar.');
      return;
    }

    isLoggedIn = true;
    authBanner.style.display = 'none';
    isSending = true;
    sendBtn.disabled = true;

    // Clear the input box now that sending is confirmed
    inputEl.value = '';

    // Clear welcome message on first query
    const welcome = messagesEl.querySelector('.qa-welcome');
    if (welcome) welcome.remove();

    // Add user message to UI immediately
    addUserMessage(query);

    // Show loading indicator
    const loadingEl = addLoading();

    try {
      // Send query to background service worker with a timeout guard
      const responsePromise = chrome.runtime.sendMessage({
        type: 'QANOON_QUERY',
        query: query,
      });

      const timeoutPromise = new Promise((_, reject) =>
        setTimeout(() => reject(new Error('Request timed out while waiting for local LLM response.')), 120000)
      );

      const result = await Promise.race([responsePromise, timeoutPromise]);

      if (loadingEl && loadingEl.parentNode) loadingEl.remove();

      if (!result || result.error) {
        if (result && result.status === 401) {
          isLoggedIn = false;
          authBanner.style.display = 'block';
          addError('Session expired. Please log in again via the extension popup.');
        } else {
          addError((result && result.error) || 'Failed to communicate with extension service worker.');
        }
        return;
      }

      addAssistantMessage(result.data);
    } catch (err) {
      if (loadingEl && loadingEl.parentNode) loadingEl.remove();

      const msg = err.message || '';
      if (msg.includes('Extension context invalidated')) {
        addError('Extension was reloaded. Please refresh this webpage to reconnect.');
      } else {
        addError(msg || 'Failed to get response. Is the backend running on localhost:8000?');
      }
    } finally {
      isSending = false;
      sendBtn.disabled = false;
      inputEl.focus();
    }
  }

  // ── Input Handlers ──────────────────────────────────────────────────────

  async function handleSend() {
    const query = inputEl.value.trim();
    if (!query) return;
    if (isSending) return;

    await sendQuery(query);
  }

  inputEl.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  });

  sendBtn.addEventListener('click', (e) => {
    e.preventDefault();
    handleSend();
  });

  // ── Message Rendering ─────────────────────────────────────────────────

  function addUserMessage(text) {
    const el = document.createElement('div');
    el.className = 'qa-msg-user';
    el.textContent = text;
    messagesEl.appendChild(el);
    scrollToBottom();
  }

  function addAssistantMessage(data) {
    const el = document.createElement('div');
    el.className = 'qa-msg-assistant';

    const summary = data.summary || 'No summary available.';
    const docs = data.docs || [];
    const lawyer = data.lawyer || '';
    const court = data.court || '';
    const steps = data.steps || [];

    let metaHtml = '';
    docs.forEach(d => {
      if (d && d !== '') metaHtml += `<span class="qa-tag qa-tag-doc">📄 ${escapeHtml(d)}</span>`;
    });
    if (lawyer && lawyer !== 'N/A' && lawyer !== 'None') {
      metaHtml += `<span class="qa-tag qa-tag-lawyer">👨‍⚖️ ${escapeHtml(lawyer)}</span>`;
    }
    if (court && court !== 'N/A' && court !== 'None') {
      metaHtml += `<span class="qa-tag qa-tag-court">🏛️ ${escapeHtml(court)}</span>`;
    }

    let stepsHtml = '';
    if (steps.length > 0) {
      stepsHtml = `
        <div class="qa-response-steps">
          <h4>📋 Next Steps</h4>
          ${steps.map((s, i) => `
            <div class="qa-step">
              <div class="qa-step-num">${i + 1}</div>
              <div>${escapeHtml(s)}</div>
            </div>
          `).join('')}
        </div>
      `;
    }

    el.innerHTML = `
      <div class="qa-response-card">
        <div class="qa-response-summary">${escapeHtml(summary)}</div>
        ${metaHtml ? `<div class="qa-response-meta">${metaHtml}</div>` : ''}
        ${stepsHtml}
      </div>
    `;

    messagesEl.appendChild(el);
    scrollToBottom();
  }

  function addLoading() {
    const el = document.createElement('div');
    el.className = 'qa-loading';
    el.innerHTML = `
      <div class="qa-dots">
        <div class="qa-dot"></div>
        <div class="qa-dot"></div>
        <div class="qa-dot"></div>
      </div>
      <span>Analyzing legal documents…</span>
    `;
    messagesEl.appendChild(el);
    scrollToBottom();
    return el;
  }

  function addError(message) {
    const el = document.createElement('div');
    el.className = 'qa-error';
    let text = message;
    if (typeof text === 'object' && text !== null) {
      text = text.message || text.msg || text.detail || JSON.stringify(text);
    }
    el.textContent = '⚠️ ' + text;
    messagesEl.appendChild(el);
    scrollToBottom();
  }

  function scrollToBottom() {
    messagesEl.scrollTop = messagesEl.scrollHeight;
  }

  function escapeHtml(str) {
    const div = document.createElement('div');
    div.textContent = str;
    return div.innerHTML;
  }

  // ── Listen for Messages from Background ─────────────────────────────────

  chrome.runtime.onMessage.addListener((message) => {
    if (message.type === 'QANOON_OPEN_PANEL') {
      // Open panel with pre-filled query from context menu
      if (!isOpen) {
        isOpen = true;
        panel.classList.add('qa-visible');
        bubble.classList.add('qa-open');
        bubble.innerHTML = '✕';
      }
      checkAuth().then(() => {
        if (isLoggedIn && message.query) {
          sendQuery(message.query);
        } else if (!isLoggedIn) {
          inputEl.value = message.query || '';
        }
      });
    }

    if (message.type === 'QANOON_AUTH_STATE') {
      isLoggedIn = message.isLoggedIn;
      authBanner.style.display = isLoggedIn ? 'none' : 'block';
      inputEl.disabled = !isLoggedIn;
      inputEl.placeholder = isLoggedIn
        ? 'Ask a legal question…'
        : 'Please log in first…';
    }
  });

  // ── Initial Auth Check ──────────────────────────────────────────────────
  checkAuth();

})();
