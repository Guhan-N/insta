# Instagram Reels → YouTube Shorts

Adds a **YouTube Shorts** button right next to the **Like** button on every Reel on `instagram.com` (for Android mobile browsers & desktop). Tapping it downloads the Reel on your backend server and uploads it directly to your YouTube channel as a Short.

## Project Structure

- `backend/` — FastAPI server (`main.py`, `reel_downloader.py`, `youtube_uploader.py`) using `yt-dlp` and the YouTube Data API v3.
- `userscript/ig-reels-to-shorts.user.js` — Tampermonkey/Violentmonkey userscript (works on **Firefox for Android**, **Edge Canary**, **Kiwi Browser**, and desktop).
- `extension/` — Manifest V3 Chrome/Chromium extension (works on **Kiwi Browser** on Android and desktop Chrome/Edge).

---

## 1. Google Cloud & YouTube Setup

1. Go to [Google Cloud Console](https://console.cloud.google.com/) and create/select a project.
2. Enable **YouTube Data API v3**.
3. Go to **APIs & Services → OAuth consent screen**:
   - Choose **External** (for personal use).
   - Add your Google account email under **Test users**.
4. Go to **APIs & Services → Credentials → Create Credentials → OAuth client ID**:
   - Application type: **Web application**
   - Authorized redirect URIs:
     - `http://localhost:8000/auth/callback`
     - (Optional) If using a tunnel like ngrok, also add `https://YOUR_TUNNEL_URL/auth/callback`.
5. Download the JSON file and save it as:
   `backend/client_secrets.json`

> **Note:** Unverified Google OAuth apps in Testing mode upload videos as **Private** by default (YouTube API policy). You can switch them to Public in YouTube Studio or publish/verify your Google Cloud app.

---

## 2. Run the Backend Server (on your PC)

```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn main:app --host 0.0.0.0 --port 8000
```

1. Open `http://localhost:8000/auth/login` in your browser and sign in with your YouTube Google account.
2. Verify it worked by opening `http://localhost:8000/health` — you should see `"youtubeAuthenticated": true`.

---

## 3. Install on Android

Because the official Instagram Android app doesn't allow extensions, use `instagram.com` in an Android browser that supports extensions/userscripts:

### Option A: Firefox for Android + Tampermonkey (Recommended)
1. Install **Firefox** from the Play Store.
2. Open Firefox → **Extensions** → install **Tampermonkey**.
3. Import or paste `userscript/ig-reels-to-shorts.user.js` into Tampermonkey.
4. Open `https://www.instagram.com/reels/` in Firefox.
5. Open the Tampermonkey menu → **Set Backend URL**:
   - If your phone and PC are on the same Wi-Fi, enter `http://<YOUR_PC_LOCAL_IP>:8000` (e.g. `http://192.168.1.50:8000`).
   - If you are on mobile data, expose port `8000` with `ngrok http 8000` or Cloudflare Tunnel and use that `https://...` URL.

### Option B: Kiwi Browser / Edge Canary (Unpacked Extension)
1. Open Extensions → enable **Developer mode**.
2. Load the `extension/` folder (or zip it and load from `.zip`).
3. Tap the **Reels to Shorts** extension icon, enter your Backend URL, and tap **Save & Test**.

---

## Optional Environment Variables

- `API_SECRET`: Set a secret string on the backend (and matching API Key in the userscript/extension) to protect your upload endpoint.
- `IG_COOKIES_FILE`: Path to a `cookies.txt` file if you need to download private/age-gated Reels.
