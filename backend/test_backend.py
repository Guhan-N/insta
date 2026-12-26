"""Unit tests for the Instagram Reel to YouTube Shorts backend."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

import main
from reel_downloader import DownloadedReel, extract_instagram_url, is_valid_instagram_url
from youtube_uploader import format_shorts_metadata


class TestReelHelpers(unittest.TestCase):
    def test_valid_instagram_urls(self) -> None:
        self.assertTrue(is_valid_instagram_url("https://www.instagram.com/reel/CxYz12345/"))
        self.assertTrue(is_valid_instagram_url("https://m.instagram.com/reels/AbCdEf_99/"))
        self.assertTrue(is_valid_instagram_url("https://instagram.com/p/XYZ123/"))
        self.assertEqual(
            extract_instagram_url("Check this out https://www.instagram.com/reel/CxYz12345/?igsh=abc"),
            "https://www.instagram.com/reel/CxYz12345",
        )
        self.assertFalse(is_valid_instagram_url("https://youtube.com/shorts/12345"))
        self.assertFalse(is_valid_instagram_url("not-a-url"))

    def test_format_shorts_metadata_adds_hashtag_and_truncates(self) -> None:
        long_title = "A" * 110
        title, desc = format_shorts_metadata(long_title, "Cool clip")
        self.assertLessEqual(len(title), 100)
        self.assertTrue(title.endswith("#Shorts"))
        self.assertIn("#Shorts", desc)


class TestApiEndpoints(unittest.TestCase):
    def setUp(self) -> None:
        self.client = TestClient(main.app)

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


if __name__ == "__main__":
    unittest.main()
