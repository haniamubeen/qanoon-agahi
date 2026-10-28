# Qanoon Agahi — Browser Extension

AI-powered Pakistani legal rights advisor as a Chrome/Edge browser extension.

## Features

- **Floating Chat Bubble (⚖️)** — Appears on every webpage. Click to ask legal questions.
- **Context Menu** — Highlight text on any page, right-click → *"Ask Qanoon Agahi about this"*.
- **JWT Authentication** — Log in via the extension popup. Tokens stored securely in `chrome.storage.local`.
- **Structured Legal Responses** — Summary, relevant laws, lawyer type, court, and step-by-step guidance.
- **100% Local** — Connects to your local FastAPI backend on `localhost:8000`.

## Installation

### Prerequisites
- Backend running: `cd backend && .\venv\Scripts\activate && fastapi run api/server.py --port 8000`
- A registered user account (register via the web frontend first)

### Load in Chrome
1. Open `chrome://extensions/`
2. Enable **Developer mode** (toggle in top-right)
3. Click **Load unpacked**
4. Select the `extension/` folder
5. The ⚖️ icon appears in your toolbar

### Load in Edge
1. Open `edge://extensions/`
2. Enable **Developer mode** (toggle in bottom-left)
3. Click **Load unpacked**
4. Select the `extension/` folder

## Usage

1. Click the ⚖️ extension icon in the toolbar → Sign in with your email/password
2. Visit any webpage → click the floating ⚖️ bubble to open the chat panel
3. **Or:** Highlight text → right-click → *"Ask Qanoon Agahi about this"*
4. Get instant structured legal guidance

## File Structure

```
extension/
├── manifest.json          # Manifest V3 config
├── background.js          # Service worker (context menu, message routing)
├── content.js             # Content script (floating bubble + chat panel)
├── api.js                 # Shared API client (chrome.storage JWT tokens)
├── popup/
│   ├── popup.html         # Extension popup (login UI)
│   └── popup.js           # Login/logout logic
├── icons/
│   ├── icon16.png         # Toolbar icon
│   ├── icon48.png         # Extensions page icon
│   └── icon128.png        # Chrome Web Store icon
├── styles/
│   └── bubble.css         # Minimal host-page CSS reset
└── README.md              # This file
```
