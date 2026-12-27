"""Auto-generate YouTube Shorts title, description, and hashtags using Gemini."""

from __future__ import annotations

import base64
import json
import os
from pathlib import Path
from typing import Optional

import httpx

GEMINI_MODEL = "gemini-2.5-flash"
MAX_INLINE_VIDEO_BYTES = 18 * 1024 * 1024  # Stay safely under Gemini's 20 MB inline limit


def generate_shorts_metadata(
    video_path: str,
    caption: str = "",
) -> Optional[tuple[str, str]]:
    """Return (title, description_with_hashtags) from Gemini, or None if unavailable."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None

    prompt = (
        "You are a YouTube Shorts growth assistant. "
        "Analyze this short video and its Instagram caption, then return ONLY valid JSON with two keys:\n"
        '1. "title": a catchy, scroll-stopping YouTube Shorts title under 85 characters (no < or > characters).\n'
        '2. "description": 1-2 engaging sentences about the video followed by a blank line and 5-8 relevant hashtags '
        "including #Shorts (no < or > characters).\n"
    )
    if caption:
        prompt += f"\nInstagram caption context:\n{caption[:1000]}"

    parts: list[dict] = [{"text": prompt}]
    video_file = Path(video_path)
    if video_file.is_file() and video_file.stat().st_size <= MAX_INLINE_VIDEO_BYTES:
        encoded = base64.b64encode(video_file.read_bytes()).decode("ascii")
        parts.append(
            {
                "inlineData": {
                    "mimeType": "video/mp4",
                    "data": encoded,
                }
            }
        )

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent"
    body = {
        "contents": [{"parts": parts}],
        "generationConfig": {"responseMimeType": "application/json"},
    }

    try:
        resp = httpx.post(
            url,
            params={"key": api_key},
            json=body,
            timeout=45.0,
        )
        resp.raise_for_status()
        data = resp.json()
        raw_text = data["candidates"][0]["content"]["parts"][0]["text"]
        parsed = json.loads(raw_text)
        ai_title = str(parsed.get("title") or "").strip()
        ai_desc = str(parsed.get("description") or "").strip()
        if not ai_title:
            return None
        return ai_title, ai_desc
    except Exception:
        return None
