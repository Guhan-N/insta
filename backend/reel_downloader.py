"""Download Instagram Reels to a temporary directory using yt-dlp."""

from __future__ import annotations

import os
import re
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import yt_dlp

INSTAGRAM_URL_PATTERN = re.compile(
    r"https?://(www\.|m\.)?instagram\.com/(reel|reels|p|tv)/[A-Za-z0-9_-]+",
    re.IGNORECASE,
)


@dataclass
class DownloadedReel:
    """Metadata and local file path for a downloaded Instagram Reel."""

    temp_dir: str
    video_path: str
    title: str
    description: str


def extract_instagram_url(text: str) -> Optional[str]:
    """Extract the first Instagram Reel/post URL from arbitrary shared text."""
    match = INSTAGRAM_URL_PATTERN.search((text or "").strip())
    return match.group(0) if match else None


def is_valid_instagram_url(url: str) -> bool:
    """Return True if the text contains an Instagram Reel/post URL."""
    return extract_instagram_url(url) is not None


def download_reel(
    reel_url: str,
    cookies_file: Optional[str] = None,
) -> DownloadedReel:
    """Download an Instagram Reel to a temporary directory and return its info."""
    if not is_valid_instagram_url(reel_url):
        raise ValueError("Invalid Instagram Reel URL.")

    temp_dir = tempfile.mkdtemp(prefix="ig_reel_")
    output_template = os.path.join(temp_dir, "%(id)s.%(ext)s")

    ydl_opts: dict = {
        "outtmpl": output_template,
        "format": "mp4/bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best",
        "merge_output_format": "mp4",
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "no_color": True,
    }

    if cookies_file and Path(cookies_file).is_file():
        ydl_opts["cookiefile"] = cookies_file
    else:
        cookies_browser = os.getenv("IG_COOKIES_BROWSER", "").strip()
        if cookies_browser:
            ydl_opts["cookiesfrombrowser"] = (cookies_browser,)

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(reel_url, download=True)
        if not info:
            raise RuntimeError("yt-dlp did not return video metadata.")

        downloaded_path = ydl.prepare_filename(info)
        if not os.path.exists(downloaded_path):
            # Fallback: find the first video file in temp_dir
            files = list(Path(temp_dir).glob("*"))
            if not files:
                raise FileNotFoundError("Downloaded Reel video file not found.")
            downloaded_path = str(files[0])

    raw_title = (info.get("title") or info.get("description") or "Instagram Reel").strip()
    first_line = raw_title.splitlines()[0].strip() if raw_title else "Instagram Reel"
    title = first_line[:90] if len(first_line) > 90 else first_line

    raw_desc = (info.get("description") or "").strip()
    return DownloadedReel(
        temp_dir=temp_dir,
        video_path=downloaded_path,
        title=title or "Instagram Reel",
        description=raw_desc,
    )
