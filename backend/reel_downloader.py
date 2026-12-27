"""Download Instagram Reels to a temporary directory using yt-dlp."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import yt_dlp

INSTAGRAM_URL_PATTERN = re.compile(
    r"https?://(www\.|m\.)?instagram\.com/(reel|reels|p|tv|share)/[A-Za-z0-9_-]+",
    re.IGNORECASE,
)
YOUTUBE_URL_PATTERN = re.compile(
    r"https?://(?:(?:www\.|m\.)?youtube\.com/(?:watch\?[^\s]*v=[A-Za-z0-9_-]+|shorts/[A-Za-z0-9_-]+)|youtu\.be/[A-Za-z0-9_-]+)",
    re.IGNORECASE,
)


@dataclass
class DownloadedReel:
    """Metadata and local file path for a downloaded Instagram Reel or YouTube video."""

    temp_dir: str
    video_path: str
    title: str
    description: str


def extract_instagram_url(text: str) -> Optional[str]:
    """Extract the first Instagram Reel/post URL from arbitrary shared text."""
    match = INSTAGRAM_URL_PATTERN.search((text or "").strip())
    return match.group(0) if match else None


def extract_supported_url(text: str) -> Optional[str]:
    """Extract the first supported Instagram or YouTube URL from shared text."""
    cleaned = (text or "").strip()
    ig_match = INSTAGRAM_URL_PATTERN.search(cleaned)
    if ig_match:
        return ig_match.group(0)
    yt_match = YOUTUBE_URL_PATTERN.search(cleaned)
    if yt_match:
        return yt_match.group(0)
    return None


def is_valid_instagram_url(url: str) -> bool:
    """Return True if the text contains an Instagram Reel/post URL."""
    return extract_instagram_url(url) is not None


def is_valid_supported_url(url: str) -> bool:
    """Return True if the text contains a supported Instagram or YouTube URL."""
    return extract_supported_url(url) is not None


def download_reel(
    reel_url: str,
    cookies_file: Optional[str] = None,
) -> DownloadedReel:
    """Download an Instagram Reel or YouTube video to a temporary directory."""
    if not is_valid_supported_url(reel_url):
        raise ValueError("Invalid Instagram Reel or YouTube URL.")

    temp_dir = tempfile.mkdtemp(prefix="ig_reel_")
    output_template = os.path.join(temp_dir, "%(id)s.%(ext)s")

    ydl_opts: dict = {
        "outtmpl": output_template,
        "format": "bestvideo[height<=1080][ext=mp4]+bestaudio[ext=m4a]/bestvideo[height<=1080]+bestaudio/best[ext=mp4]/best",
        "merge_output_format": "mp4",
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "no_color": True,
        "extractor_args": {
            "youtube": {
                "player_client": ["android_vr", "android", "tv"],
            }
        },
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

    downloaded_path = ensure_vertical_short(downloaded_path)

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


def ensure_vertical_short(video_path: str) -> str:
    """Convert horizontal videos to 1080x1920 (9:16) so YouTube classifies them as Shorts."""
    ffprobe_bin = shutil.which("ffprobe")
    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffprobe_bin or not ffmpeg_bin:
        return video_path

    probe = subprocess.run(
        [
            ffprobe_bin,
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=width,height",
            "-of",
            "json",
            video_path,
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if probe.returncode != 0:
        return video_path

    try:
        streams = json.loads(probe.stdout).get("streams", [])
        if not streams:
            return video_path
        width = int(streams[0]["width"])
        height = int(streams[0]["height"])
    except (ValueError, KeyError, TypeError, json.JSONDecodeError):
        return video_path

    if height >= width:
        return video_path

    src = Path(video_path)
    out_path = str(src.with_name(f"{src.stem}_short.mp4"))
    vf = "scale=720:1280:force_original_aspect_ratio=decrease,pad=720:1280:(ow-iw)/2:(oh-ih)/2:black,setsar=1"
    conv = subprocess.run(
        [
            ffmpeg_bin,
            "-y",
            "-threads",
            "1",
            "-i",
            video_path,
            "-vf",
            vf,
            "-c:v",
            "libx264",
            "-preset",
            "ultrafast",
            "-threads",
            "1",
            "-crf",
            "24",
            "-c:a",
            "aac",
            "-b:a",
            "128k",
            "-movflags",
            "+faststart",
            out_path,
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if conv.returncode == 0 and os.path.isfile(out_path):
        try:
            src.unlink(missing_ok=True)
        except OSError:
            pass
        return out_path
    return video_path
