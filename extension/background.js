/**
 * background.js – Service worker for Qanoon Agahi browser extension.
 *
 * Handles:
 * - Context menu "Ask Qanoon Agahi about this" on text selection
 * - Message routing between popup, content script, and panel
 * - Extension install/update lifecycle
 */

importScripts('api.js');

// ── Context Menu Setup ──────────────────────────────────────────────────────

chrome.runtime.onInstalled.addListener(() => {
  chrome.contextMenus.create({
    id: 'qanoon-agahi-ask',
    title: '⚖️ Ask Qanoon Agahi about "%s"',
    contexts: ['selection'],
  });

  console.log('[QA Extension] Context menu registered.');
});


// ── Context Menu Click Handler ──────────────────────────────────────────────

chrome.contextMenus.onClicked.addListener(async (info, tab) => {
  if (info.menuItemId !== 'qanoon-agahi-ask') return;

  const selectedText = info.selectionText?.trim();
  if (!selectedText) return;

  console.log('[QA Extension] Context menu query:', selectedText);

  // Send the selected text to the content script to open the chat panel
  try {
    await chrome.tabs.sendMessage(tab.id, {
      type: 'QANOON_OPEN_PANEL',
      query: selectedText,
    });
  } catch (err) {
    console.error('[QA Extension] Failed to send message to content script:', err);
  }
});


// ── Message Handler (from popup / content script) ───────────────────────────

chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  if (message.type === 'QANOON_CHECK_AUTH') {
    // Check if user has stored tokens
    chrome.storage.local.get(['qa_access_token', 'qa_user'], (data) => {
      sendResponse({
        isLoggedIn: !!data.qa_access_token,
        user: data.qa_user || null,
      });
    });
    return true; // async response
  }

  if (message.type === 'QANOON_AUTH_CHANGED') {
    // Broadcast auth state change to all tabs (content scripts)
    chrome.tabs.query({}, (tabs) => {
      tabs.forEach((tab) => {
        chrome.tabs.sendMessage(tab.id, {
          type: 'QANOON_AUTH_STATE',
          isLoggedIn: message.isLoggedIn,
          user: message.user,
        }).catch(() => {}); // Ignore tabs where content script isn't loaded
      });
    });
    sendResponse({ ok: true });
    return false;
  }

  if (message.type === 'QANOON_QUERY') {
    // Execute query via background service worker to bypass page CORS & mixed-content rules
    (async () => {
      try {
        const res = await apiQueryText(message.query);
        sendResponse({ data: res.data });
      } catch (err) {
        console.error('[QA Extension] Query error:', err);
        sendResponse({
          error: err.message || 'Failed to get response',
          status: err.status || 500,
        });
      }
    })();
    return true; // Keep message channel open for async response
  }

  if (message.type === 'QANOON_OPEN_POPUP') {
    if (chrome.action && chrome.action.openPopup) {
      chrome.action.openPopup().catch(() => {});
    }
    sendResponse({ ok: true });
    return false;
  }
});
