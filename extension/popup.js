const DEFAULT_CONFIG = {
  backendUrl: "http://localhost:8000",
  privacyStatus: "private",
  apiKey: "",
};

const backendInput = document.getElementById("backendUrl");
const privacySelect = document.getElementById("privacyStatus");
const apiKeyInput = document.getElementById("apiKey");
const saveBtn = document.getElementById("saveBtn");
const statusEl = document.getElementById("status");

chrome.storage.sync.get(DEFAULT_CONFIG, (cfg) => {
  backendInput.value = cfg.backendUrl;
  privacySelect.value = cfg.privacyStatus;
  apiKeyInput.value = cfg.apiKey;
});

saveBtn.addEventListener("click", async () => {
  const backendUrl = (backendInput.value || DEFAULT_CONFIG.backendUrl).trim().replace(/\/+$/, "");
  const privacyStatus = privacySelect.value;
  const apiKey = apiKeyInput.value.trim();

  chrome.storage.sync.set({ backendUrl, privacyStatus, apiKey }, async () => {
    statusEl.textContent = "Saved. Checking backend...";
    try {
      const resp = await fetch(`${backendUrl}/health`);
      const data = await resp.json();
      if (data.youtubeAuthenticated) {
        statusEl.textContent = "Connected & YouTube authorized!";
      } else {
        statusEl.textContent = "Backend reachable, but YouTube not authorized (/auth/login).";
      }
    } catch {
      statusEl.textContent = "Saved, but could not reach backend.";
    }
  });
});
