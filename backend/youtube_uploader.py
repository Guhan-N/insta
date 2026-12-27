"""Google OAuth2 and YouTube Shorts upload helpers."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Optional

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import Flow
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]
VALID_PRIVACY_STATUSES = {"private", "unlisted", "public"}


def get_credentials(token_path: Path, channel: Optional[str] = None) -> Optional[Credentials]:
    """Load saved OAuth2 credentials from file or env var (optionally per-channel)."""
    creds: Optional[Credentials] = None

    if channel:
        safe_channel = "".join(c for c in channel.strip() if c.isalnum() or c in ("-", "_"))
        if not safe_channel:
            return None

        channel_file = token_path.parent / f"token_{safe_channel}.json"
        env_key = f"YOUTUBE_TOKEN_{safe_channel.upper()}_JSON"
        raw_channel_token = os.getenv(env_key, "").strip()

        if channel_file.is_file():
            creds = Credentials.from_authorized_user_file(str(channel_file), SCOPES)
            token_path = channel_file
        elif raw_channel_token:
            creds = Credentials.from_authorized_user_info(json.loads(raw_channel_token), SCOPES)
        else:
            raw_map = os.getenv("YOUTUBE_TOKENS_JSON", "").strip()
            if raw_map:
                tokens_map = json.loads(raw_map)
                if safe_channel in tokens_map:
                    creds = Credentials.from_authorized_user_info(tokens_map[safe_channel], SCOPES)
    else:
        if token_path.is_file():
            creds = Credentials.from_authorized_user_file(str(token_path), SCOPES)
        else:
            raw_token = os.getenv("YOUTUBE_TOKEN_JSON", "").strip()
            if raw_token:
                creds = Credentials.from_authorized_user_info(json.loads(raw_token), SCOPES)

    if not creds:
        return None

    if creds.expired and creds.refresh_token:
        creds.refresh(Request())
        if token_path.parent.is_dir() and (not channel or token_path.is_file()):
            token_path.write_text(creds.to_json(), encoding="utf-8")

    if not creds.valid:
        return None
    return creds


def create_oauth_flow(client_secrets_path: Path, redirect_uri: str) -> Flow:
    """Create a Google OAuth2 Flow from file or GOOGLE_CLIENT_SECRETS_JSON env var."""
    if client_secrets_path.is_file():
        return Flow.from_client_secrets_file(
            str(client_secrets_path),
            scopes=SCOPES,
            redirect_uri=redirect_uri,
        )

    raw_secrets = os.getenv("GOOGLE_CLIENT_SECRETS_JSON", "").strip()
    if raw_secrets:
        return Flow.from_client_config(
            json.loads(raw_secrets),
            scopes=SCOPES,
            redirect_uri=redirect_uri,
        )

    raise FileNotFoundError(
        f"Missing {client_secrets_path} and GOOGLE_CLIENT_SECRETS_JSON is not set."
    )


def _sanitize_youtube_text(text: str) -> str:
    """Remove characters YouTube's Data API rejects (such as < and >)."""
    return (text or "").replace("<", "").replace(">", "").strip()


def format_shorts_metadata(title: str, description: str) -> tuple[str, str]:
    """Ensure #Shorts is present and title/description fit YouTube's API limits."""
    clean_title = _sanitize_youtube_text(title) or "Instagram Reel"
    if "#shorts" not in clean_title.lower():
        suffix = " #Shorts"
        max_base = 100 - len(suffix)
        clean_title = f"{clean_title[:max_base].rstrip()}{suffix}"
    else:
        clean_title = clean_title[:100]

    clean_desc = _sanitize_youtube_text(description)
    if "#shorts" not in clean_desc.lower():
        suffix = "\n\n#Shorts"
        max_desc = 5000 - len(suffix)
        clean_desc = f"{clean_desc[:max_desc].rstrip()}{suffix}".strip()
    else:
        clean_desc = clean_desc[:5000]

    return clean_title, clean_desc


def upload_to_youtube_shorts(
    creds: Credentials,
    video_path: str,
    title: str,
    description: str = "",
    privacy_status: str = "private",
) -> dict:
    """Upload a local MP4 file to YouTube Shorts and return video metadata."""
    privacy = privacy_status.lower().strip()
    if privacy not in VALID_PRIVACY_STATUSES:
        raise ValueError(f"privacy_status must be one of {sorted(VALID_PRIVACY_STATUSES)}")

    if not os.path.isfile(video_path):
        raise FileNotFoundError(f"Video file not found: {video_path}")

    final_title, final_desc = format_shorts_metadata(title, description)

    youtube = build("youtube", "v3", credentials=creds)
    body = {
        "snippet": {
            "title": final_title,
            "description": final_desc,
            "categoryId": "22",  # People & Blogs
        },
        "status": {
            "privacyStatus": privacy,
            "selfDeclaredMadeForKids": False,
        },
    }

    media = MediaFileUpload(
        video_path,
        mimetype="video/mp4",
        chunksize=1024 * 1024 * 4,
        resumable=True,
    )

    request = youtube.videos().insert(
        part="snippet,status",
        body=body,
        media_body=media,
    )

    response = None
    while response is None:
        _, response = request.next_chunk()

    video_id = response["id"]
    return {
        "videoId": video_id,
        "youtubeUrl": f"https://youtube.com/shorts/{video_id}",
        "title": final_title,
        "privacyStatus": privacy,
    }
