const DEFAULT_CONFIG = {
  backendUrl: "http://localhost:8000",
  privacyStatus: "private",
  apiKey: "",
};

chrome.runtime.onMessage.addListener((message, _sender, sendResponse) => {
  if (message?.type !== "UPLOAD_REEL") return false;

  chrome.storage.sync.get(DEFAULT_CONFIG, async (cfg) => {
    const backendUrl = (cfg.backendUrl || DEFAULT_CONFIG.backendUrl).replace(/\/+$/, "");
    const headers = { "Content-Type": "application/json" };
    if (cfg.apiKey) headers["X-API-Key"] = cfg.apiKey;

    try {
      const resp = await fetch(`${backendUrl}/api/upload-reel`, {
        method: "POST",
        headers,
        body: JSON.stringify({
          reelUrl: message.reelUrl,
          title: message.title || undefined,
          privacyStatus: cfg.privacyStatus || "private",
        }),
      });
      const data = await resp.json().catch(() => ({}));
      if (!resp.ok || !data.ok) {
        sendResponse({ ok: false, error: data.detail || `HTTP ${resp.status}` });
      } else {
        sendResponse({ ok: true, data });
      }
    } catch (err) {
      sendResponse({ ok: false, error: err?.message || "Network error" });
    }
  });

  return true;
});
