"""FastAPI server for downloading Instagram Reels and uploading them to YouTube Shorts."""

from __future__ import annotations

import os
import shutil
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, RedirectResponse
from pydantic import BaseModel, Field

from ai_metadata import generate_shorts_metadata
from reel_downloader import download_reel, extract_supported_url
from youtube_uploader import (
    create_oauth_flow,
    get_credentials,
    upload_to_youtube_shorts,
)

BASE_DIR = Path(__file__).resolve().parent


def _resolve_client_secrets_path() -> Path:
    env_path = os.getenv("GOOGLE_CLIENT_SECRETS", "").strip()
    if env_path:
        return Path(env_path)
    default_path = BASE_DIR / "client_secrets.json"
    if default_path.is_file():
        return default_path
    matches = sorted(BASE_DIR.glob("client_secret_*.json"))
    return matches[0] if matches else default_path


CLIENT_SECRETS_PATH = _resolve_client_secrets_path()
TOKEN_PATH = Path(os.getenv("YOUTUBE_TOKEN_PATH", BASE_DIR / "token.json"))
COOKIES_PATH = os.getenv("IG_COOKIES_FILE", str(BASE_DIR / "cookies.txt"))
API_SECRET = os.getenv("API_SECRET", "").strip()

# Store pending OAuth PKCE code_verifier / state in memory for single-user local setup
_oauth_states: dict[str, Optional[str]] = {}

app = FastAPI(title="Instagram Reels to YouTube Shorts", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


class UploadReelRequest(BaseModel):
    reelUrl: str = Field(..., description="Full Instagram Reel URL")
    title: Optional[str] = Field(default=None, description="Optional custom YouTube title")
    description: Optional[str] = Field(default=None, description="Optional custom description")
    privacyStatus: str = Field(default="private", description="private | unlisted | public")
    channel: Optional[str] = Field(default=None, description="Optional channel key (e.g. 'second')")


def _verify_api_secret(x_api_key: Optional[str]) -> None:
    if API_SECRET and x_api_key != API_SECRET:
        raise HTTPException(status_code=401, detail="Invalid or missing X-API-Key header.")


@app.get("/health")
def health_check() -> dict:
    """Return service health and YouTube authentication status."""
    creds = get_credentials(TOKEN_PATH)
    return {
        "status": "ok",
        "youtubeAuthenticated": creds is not None,
        "clientSecretsConfigured": CLIENT_SECRETS_PATH.is_file(),
    }


@app.get("/auth/login")
def auth_login(request: Request):
    """Redirect the user to Google's OAuth2 consent page."""
    redirect_uri = str(request.url_for("auth_callback"))
    try:
        flow = create_oauth_flow(CLIENT_SECRETS_PATH, redirect_uri)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    auth_url, state = flow.authorization_url(
        access_type="offline",
        include_granted_scopes="true",
        prompt="consent",
    )
    _oauth_states[state] = getattr(flow, "code_verifier", None)
    return RedirectResponse(url=auth_url)


@app.get("/auth/callback", response_class=HTMLResponse)
def auth_callback(request: Request, code: str, state: Optional[str] = None):
    """Handle Google's OAuth2 callback and persist token.json."""
    redirect_uri = str(request.url_for("auth_callback"))
    flow = create_oauth_flow(CLIENT_SECRETS_PATH, redirect_uri)
    if state and state in _oauth_states:
        code_verifier = _oauth_states.pop(state)
        if code_verifier:
            flow.code_verifier = code_verifier

    flow.fetch_token(code=code)
    TOKEN_PATH.write_text(flow.credentials.to_json(), encoding="utf-8")

    return """
    <html>
      <body style="font-family: system-ui, sans-serif; padding: 2rem; max-width: 520px; margin: auto;">
        <h2>YouTube Connected</h2>
        <p>Your YouTube account is now authorized. You can close this tab and use the Shorts button on Instagram Reels.</p>
      </body>
    </html>
    """


@app.post("/api/upload-reel")
def upload_reel(
    payload: UploadReelRequest,
    x_api_key: Optional[str] = Header(default=None),
) -> dict:
    """Download an Instagram Reel and upload it to YouTube Shorts."""
    _verify_api_secret(x_api_key)

    reel_url = extract_supported_url(payload.reelUrl)
    if not reel_url:
        raise HTTPException(
            status_code=400,
            detail="Invalid Instagram Reel or YouTube URL.",
        )

    creds = get_credentials(TOKEN_PATH, channel=payload.channel)
    if creds is None:
        detail = (
            f"YouTube channel '{payload.channel}' is not configured."
            if payload.channel
            else "YouTube is not authenticated. Open /auth/login on the backend first."
        )
        raise HTTPException(status_code=401, detail=detail)

    downloaded = None
    try:
        downloaded = download_reel(reel_url, cookies_file=COOKIES_PATH)
        final_title = (payload.title or "").strip()
        final_desc = payload.description

        if not final_title:
            ai_meta = generate_shorts_metadata(downloaded.video_path, downloaded.description)
            if ai_meta:
                final_title, ai_desc = ai_meta
                if final_desc is None:
                    final_desc = ai_desc

        result = upload_to_youtube_shorts(
            creds=creds,
            video_path=downloaded.video_path,
            title=final_title or downloaded.title,
            description=final_desc if final_desc is not None else downloaded.description,
            privacy_status=payload.privacyStatus,
        )
        return {"ok": True, **result}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Upload failed: {exc}") from exc
    finally:
        if downloaded and os.path.isdir(downloaded.temp_dir):
            shutil.rmtree(downloaded.temp_dir, ignore_errors=True)
