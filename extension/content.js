(function () {
  "use strict";

  const BUTTON_CLASS = "ig-yt-shorts-btn";
  const STYLE_ID = "ig-yt-shorts-styles";

  function injectStyles() {
    if (document.getElementById(STYLE_ID)) return;
    const style = document.createElement("style");
    style.id = STYLE_ID;
    style.textContent = `
      .${BUTTON_CLASS} {
        display: inline-flex;
        align-items: center;
        justify-content: center;
        background: transparent;
        border: none;
        padding: 8px;
        cursor: pointer;
        color: inherit;
        border-radius: 50%;
        transition: transform 0.15s ease, opacity 0.15s ease;
        -webkit-tap-highlight-color: transparent;
      }
      .${BUTTON_CLASS}:active {
        transform: scale(0.9);
      }
      .${BUTTON_CLASS}[data-state="loading"] svg {
        animation: igYtSpin 0.9s linear infinite;
        opacity: 0.8;
      }
      .${BUTTON_CLASS}[data-state="done"] {
        color: #22c55e !important;
      }
      .${BUTTON_CLASS}[data-state="error"] {
        color: #ef4444 !important;
      }
      @keyframes igYtSpin {
        from { transform: rotate(0deg); }
        to { transform: rotate(360deg); }
      }
      #ig-yt-toast {
        position: fixed;
        bottom: 72px;
        left: 50%;
        transform: translateX(-50%);
        z-index: 999999;
        background: rgba(20, 20, 24, 0.95);
        color: #fff;
        padding: 10px 16px;
        border-radius: 12px;
        font-family: system-ui, -apple-system, sans-serif;
        font-size: 13px;
        box-shadow: 0 8px 24px rgba(0, 0, 0, 0.35);
        border: 1px solid rgba(255, 255, 255, 0.12);
        max-width: 90vw;
        text-align: center;
      }
      #ig-yt-toast a {
        color: #60a5fa;
        text-decoration: underline;
        margin-left: 6px;
      }
    `;
    document.head.appendChild(style);
  }

  let toastTimer = null;
  function showToast(message, type = "info", linkUrl = null) {
    let toast = document.getElementById("ig-yt-toast");
    if (!toast) {
      toast = document.createElement("div");
      toast.id = "ig-yt-toast";
      document.body.appendChild(toast);
    }
    toast.style.borderColor =
      type === "success" ? "#22c55e" : type === "error" ? "#ef4444" : "rgba(255,255,255,0.12)";
    toast.textContent = message;
    if (linkUrl) {
      const a = document.createElement("a");
      a.href = linkUrl;
      a.target = "_blank";
      a.rel = "noopener noreferrer";
      a.textContent = "Open Short";
      toast.appendChild(a);
    }
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => {
      toast?.remove();
    }, 5000);
  }

  function getShortsIconSvg(state = "idle") {
    if (state === "loading") {
      return `<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2">
        <circle cx="12" cy="12" r="9" stroke-opacity="0.25"></circle>
        <path d="M21 12a9 9 0 0 0-9-9" stroke-linecap="round"></path>
      </svg>`;
    }
    if (state === "done") {
      return `<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round">
        <polyline points="20 6 9 17 4 12"></polyline>
      </svg>`;
    }
    return `<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">
      <rect x="3" y="4" width="18" height="16" rx="4"></rect>
      <polygon points="10 9 16 12 10 15 10 9" fill="currentColor" stroke="none"></polygon>
    </svg>`;
  }

  function findReelUrlFromButton(btn) {
    if (/instagram\.com\/(reel|reels)\/[A-Za-z0-9_-]+/i.test(window.location.href)) {
      return window.location.href.split("?")[0];
    }

    const container =
      btn.closest("article") ||
      btn.closest('div[role="presentation"]') ||
      btn.closest("section") ||
      document;

    const reelLinks = container.querySelectorAll('a[href*="/reel/"], a[href*="/reels/"]');
    for (const link of reelLinks) {
      const href = link.getAttribute("href");
      if (href) return new URL(href, window.location.origin).href;
    }

    const postLinks = container.querySelectorAll('a[href*="/p/"]');
    for (const link of postLinks) {
      const href = link.getAttribute("href");
      if (href) return new URL(href, window.location.origin).href;
    }

    if (/instagram\.com\/p\/[A-Za-z0-9_-]+/i.test(window.location.href)) {
      return window.location.href.split("?")[0];
    }

    const canonical = document.querySelector('link[rel="canonical"]')?.getAttribute("href");
    if (canonical && /instagram\.com\/(reel|reels|p)\//i.test(canonical)) {
      return canonical;
    }

    return null;
  }

  function injectButtons() {
    injectStyles();
    const likeIcons = document.querySelectorAll('svg[aria-label="Like"], svg[aria-label="Unlike"]');

    likeIcons.forEach((svg) => {
      const likeAction = svg.closest('div[role="button"], button');
      if (!likeAction) return;

      const wrapper = likeAction.parentElement;
      if (!wrapper || !wrapper.parentElement) return;
      const actionBar = wrapper.parentElement;

      if (actionBar.querySelector(`.${BUTTON_CLASS}`)) return;

      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = BUTTON_CLASS;
      btn.title = "Upload to YouTube Shorts";
      btn.setAttribute("aria-label", "Upload to YouTube Shorts");
      btn.dataset.state = "idle";
      btn.innerHTML = getShortsIconSvg("idle");

      btn.addEventListener("click", (e) => {
        e.preventDefault();
        e.stopPropagation();
        if (btn.dataset.state === "loading") return;

        const reelUrl = findReelUrlFromButton(btn);
        if (!reelUrl) {
          showToast("Could not detect Reel URL. Open the Reel directly and try again.", "error");
          return;
        }

        const enteredTitle = prompt(
          "Enter YouTube Shorts title (leave blank to use Reel caption):",
          ""
        );
        if (enteredTitle === null) return;

        btn.dataset.state = "loading";
        btn.innerHTML = getShortsIconSvg("loading");
        showToast("Uploading Reel to YouTube Shorts...");

        chrome.runtime.sendMessage(
          { type: "UPLOAD_REEL", reelUrl, title: enteredTitle.trim() || null },
          (response) => {
          if (chrome.runtime.lastError || !response) {
            btn.dataset.state = "error";
            btn.innerHTML = getShortsIconSvg("idle");
            showToast("Extension background error.", "error");
            return;
          }
          if (response.ok) {
            btn.dataset.state = "done";
            btn.innerHTML = getShortsIconSvg("done");
            showToast("Uploaded to YouTube Shorts!", "success", response.data.youtubeUrl);
          } else {
            btn.dataset.state = "error";
            btn.innerHTML = getShortsIconSvg("idle");
            showToast(response.error || "Upload failed.", "error");
          }
        });
      });

      wrapper.insertAdjacentElement("afterend", btn);
    });
  }

  const observer = new MutationObserver(() => injectButtons());
  observer.observe(document.body, { childList: true, subtree: true });
  injectButtons();
})();
