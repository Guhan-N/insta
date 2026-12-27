"""Unit tests for the Instagram Reel to YouTube Shorts backend."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

import main
from ai_metadata import generate_shorts_metadata
from reel_downloader import (
    DownloadedReel,
    ensure_vertical_short,
    extract_instagram_url,
    extract_supported_url,
    is_valid_instagram_url,
    is_valid_supported_url,
)
from youtube_uploader import format_shorts_metadata


class TestReelHelpers(unittest.TestCase):
    def test_valid_instagram_urls(self) -> None:
        self.assertTrue(is_valid_instagram_url("https://www.instagram.com/reel/CxYz12345/"))
        self.assertTrue(is_valid_instagram_url("https://m.instagram.com/reels/AbCdEf_99/"))
        self.assertTrue(is_valid_instagram_url("https://instagram.com/p/XYZ123/"))
        self.assertTrue(is_valid_instagram_url("https://www.instagram.com/share/BAKxYz123"))
        self.assertEqual(
            extract_instagram_url("Check this out https://www.instagram.com/reel/CxYz12345/?igsh=abc"),
            "https://www.instagram.com/reel/CxYz12345",
        )
        self.assertFalse(is_valid_instagram_url("https://youtube.com/shorts/12345"))
        self.assertFalse(is_valid_instagram_url("not-a-url"))

    def test_valid_youtube_urls_in_supported_extractor(self) -> None:
        self.assertTrue(is_valid_supported_url("https://www.youtube.com/watch?v=dQw4w9WgXcQ"))
        self.assertTrue(is_valid_supported_url("https://youtube.com/shorts/abcDEF123_-"))
        self.assertEqual(
            extract_supported_url("Watch this https://youtu.be/abc123XYZ?si=foo"),
            "https://youtu.be/abc123XYZ",
        )
        self.assertFalse(is_valid_supported_url("https://example.com/video.mp4"))

    def test_format_shorts_metadata_adds_hashtag_and_truncates(self) -> None:
        long_title = "A" * 110
        long_desc = "Cool <clip> " + ("B" * 5100)
        title, desc = format_shorts_metadata(long_title, long_desc)
        self.assertLessEqual(len(title), 100)
        self.assertTrue(title.endswith("#Shorts"))
        self.assertLessEqual(len(desc), 5000)
        self.assertNotIn("<", desc)
        self.assertNotIn(">", desc)
        self.assertIn("#Shorts", desc)

    def test_ensure_vertical_short_skips_vertical_video(self) -> None:
        probe_out = '{"streams": [{"width": 1080, "height": 1920}]}'
        with (
            patch("reel_downloader.shutil.which", return_value="/usr/bin/ff"),
            patch("reel_downloader.subprocess.run") as mock_run,
        ):
            mock_run.return_value = MagicMock(returncode=0, stdout=probe_out)
            result = ensure_vertical_short("clip.mp4")
        self.assertEqual(result, "clip.mp4")
        self.assertEqual(mock_run.call_count, 1)

    def test_ensure_vertical_short_converts_horizontal_video(self) -> None:
        temp_dir = tempfile.mkdtemp()
        src_path = Path(temp_dir) / "clip.mp4"
        out_path = Path(temp_dir) / "clip_short.mp4"
        src_path.write_bytes(b"src")

        probe_out = '{"streams": [{"width": 1920, "height": 1080}]}'

        def fake_run(cmd, **_kwargs):
            if "ffprobe" in cmd[0] or "-show_entries" in cmd:
                return MagicMock(returncode=0, stdout=probe_out)
            out_path.write_bytes(b"converted")
            return MagicMock(returncode=0, stdout="")

        with (
            patch("reel_downloader.shutil.which", side_effect=lambda name: f"/usr/bin/{name}"),
            patch("reel_downloader.subprocess.run", side_effect=fake_run),
        ):
            result = ensure_vertical_short(str(src_path))

        self.assertEqual(result, str(out_path))


class TestApiEndpoints(unittest.TestCase):
    def setUp(self) -> None:
        self.client = TestClient(main.app)

    def test_home_page_renders_uploader(self) -> None:
        resp = self.client.get("/")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("Upload to YouTube Shorts", resp.text)

    def test_health_endpoint(self) -> None:
        with patch.object(main, "get_credentials", return_value=None):
            resp = self.client.get("/health")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["status"], "ok")
        self.assertIn("youtubeAuthenticated", data)

    def test_upload_reel_rejects_invalid_url(self) -> None:
        resp = self.client.post(
            "/api/upload-reel",
            json={"reelUrl": "https://example.com/video.mp4"},
        )
        self.assertEqual(resp.status_code, 400)

    def test_upload_reel_requires_youtube_auth(self) -> None:
        with patch.object(main, "get_credentials", return_value=None):
            resp = self.client.post(
                "/api/upload-reel",
                json={"reelUrl": "https://www.instagram.com/reel/CxYz12345/"},
            )
        self.assertEqual(resp.status_code, 401)

    def test_upload_reel_success(self) -> None:
        temp_dir = tempfile.mkdtemp()
        fake_video = Path(temp_dir) / "test.mp4"
        fake_video.write_bytes(b"fake-mp4")

        fake_downloaded = DownloadedReel(
            temp_dir=temp_dir,
            video_path=str(fake_video),
            title="Test Reel",
            description="Test desc",
        )
        fake_upload_result = {
            "videoId": "abc123",
            "youtubeUrl": "https://youtube.com/shorts/abc123",
            "title": "Test Reel #Shorts",
            "privacyStatus": "private",
        }

        with (
            patch.object(main, "get_credentials", return_value=MagicMock()),
            patch.object(main, "download_reel", return_value=fake_downloaded),
            patch.object(main, "upload_to_youtube_shorts", return_value=fake_upload_result),
        ):
            resp = self.client.post(
                "/api/upload-reel",
                json={
                    "reelUrl": "https://www.instagram.com/reel/CxYz12345/",
                    "privacyStatus": "private",
                },
            )

        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertTrue(body["ok"])
        self.assertEqual(body["videoId"], "abc123")
        self.assertEqual(body["youtubeUrl"], "https://youtube.com/shorts/abc123")
        self.assertFalse(Path(temp_dir).exists())

    def test_upload_reel_passes_channel_to_get_credentials(self) -> None:
        with patch.object(main, "get_credentials", return_value=None) as mock_creds:
            resp = self.client.post(
                "/api/upload-reel",
                json={
                    "reelUrl": "https://www.instagram.com/reel/CxYz12345/",
                    "channel": "second",
                },
            )
        self.assertEqual(resp.status_code, 401)
        mock_creds.assert_called_once_with(main.TOKEN_PATH, channel="second")

    def test_generate_shorts_metadata_parses_gemini_json(self) -> None:
        temp_dir = tempfile.mkdtemp()
        fake_video = Path(temp_dir) / "clip.mp4"
        fake_video.write_bytes(b"mp4bytes")

        mock_resp = MagicMock()
        mock_resp.json.return_value = {
            "candidates": [
                {
                    "content": {
                        "parts": [
                            {
                                "text": '{"title": "Epic Anime Fight!", "description": "Watch till the end!\\n\\n#anime #shorts"}'
                            }
                        ]
                    }
                }
            ]
        }

        with (
            patch.dict("os.environ", {"GEMINI_API_KEY": "test-key"}),
            patch("ai_metadata.httpx.post", return_value=mock_resp),
        ):
            res = generate_shorts_metadata(str(fake_video), "original caption")

        self.assertEqual(
            res,
            ("Epic Anime Fight!", "Watch till the end!\n\n#anime #shorts"),
        )


if __name__ == "__main__":
    unittest.main()
