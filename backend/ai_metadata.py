"""Auto-generate YouTube Shorts title, description, and hashtags using Gemini."""

from __future__ import annotations

import base64
import json
import os
from pathlib import Path
from typing import Optional

import httpx

GEMINI_MODEL = "gemini-3.5-flash-lite"
MAX_INLINE_VIDEO_BYTES = 8 * 1024 * 1024  # Keep base64 payload small on 512 MB free-tier hosts


def generate_shorts_metadata(
    video_path: str,
    caption: str = "",
) -> Optional[tuple[str, str]]:
    """Return (title, description_with_hashtags) from Gemini, or None if unavailable."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None

    video_file = Path(video_path)
    has_video = video_file.is_file() and video_file.stat().st_size <= MAX_INLINE_VIDEO_BYTES

    prompt = (
        "You are a YouTube Shorts metadata assistant. "
        "Watch and listen to the video carefully and base your response STRICTLY on what actually happens in the video "
        "(characters, action, topic, mood, on-screen text, and audio). "
        "Return ONLY valid JSON with two keys:\n"
        '1. "title": an accurate, catchy YouTube Shorts title describing this exact video, under 85 characters (no < or >).\n'
        '2. "description": 1-2 accurate sentences describing what happens in the video, followed by a blank line and '
        "8-12 relevant, high-reach hashtags for this video's topic including #Shorts (no < or >).\n"
    )
    if not has_video and caption:
        prompt += f"\nInstagram caption context:\n{caption[:1000]}"

    parts: list[dict] = [{"text": prompt}]
    if has_video:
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
    except Exception as exc:
        print(f"[ai_metadata] Gemini generation failed: {exc}")
        return None
