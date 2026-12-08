"""Unit tests for Seal Linux downloader, metadata, themes, and settings."""

from __future__ import annotations

import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from seal_linux.downloader import (
    build_subprocess_env,
    build_yt_dlp_command,
    find_executable,
    format_duration,
    is_yt_dlp_outdated,
    parse_media_info_json,
    parse_urls_from_text,
    parse_yt_dlp_line,
    validate_url,
)
from seal_linux.settings import AppSettings, HistoryStore
from seal_linux.themes import THEME_CHOICES, THEMES, generate_theme_css


class TestValidationAndParsing(unittest.TestCase):
    def test_validate_url(self) -> None:
        self.assertEqual(
            validate_url("  https://example.com/watch?v=1  "),
            (True, "https://example.com/watch?v=1"),
        )
        ok, _ = validate_url("ftp://example.com/file")
        self.assertFalse(ok)
        ok, _ = validate_url("not a url")
        self.assertFalse(ok)
        ok, _ = validate_url("   ")
        self.assertFalse(ok)

    def test_parse_urls_from_text(self) -> None:
        sample = """
        # comment
        https://youtube.com/watch?v=abc

        invalid-url
        http://vimeo.com/123
        """
        urls, invalid = parse_urls_from_text(sample)
        self.assertEqual(
            urls,
            ["https://youtube.com/watch?v=abc", "http://vimeo.com/123"],
        )
        self.assertEqual(invalid, 1)

    def test_parse_seal_progress_template(self) -> None:
        parsed = parse_yt_dlp_line("SEAL_PROG| 45.2%| 2.15MiB/s|00:12|downloading")
        self.assertAlmostEqual(parsed.percent or 0.0, 45.2)
        self.assertEqual(parsed.speed, "2.15MiB/s")
        self.assertEqual(parsed.eta, "00:12")
        self.assertEqual(parsed.phase, "Downloading")

    def test_parse_fallback_and_destinations(self) -> None:
        dl = parse_yt_dlp_line("[download]  75.0% of 10.0MiB at 1.2MiB/s ETA 00:03")
        self.assertAlmostEqual(dl.percent or 0.0, 75.0)
        self.assertEqual(dl.speed, "1.2MiB/s")
        self.assertEqual(dl.eta, "00:03")

        dest = parse_yt_dlp_line("[download] Destination: /tmp/My Video.mp4")
        self.assertEqual(dest.filepath, "/tmp/My Video.mp4")

        merged = parse_yt_dlp_line('[Merger] Merging formats into "/tmp/My Video.mkv"')
        self.assertEqual(merged.filepath, "/tmp/My Video.mkv")
        self.assertEqual(merged.phase, "Merging audio & video…")

    def test_parse_media_info_single_and_playlist(self) -> None:
        single_payload = json.dumps(
            {
                "title": "Sample Video",
                "uploader": "Channel Name",
                "duration": 125,
                "thumbnail": "https://img.example.com/a.jpg",
                "formats": [{"height": 720}, {"height": 1080}, {"height": 720}],
            }
        )
        info = parse_media_info_json("https://example.com/v", single_payload)
        self.assertEqual(info.title, "Sample Video")
        self.assertEqual(info.uploader, "Channel Name")
        self.assertEqual(info.duration, "2:05")
        self.assertFalse(info.is_playlist)
        self.assertEqual(info.resolutions, [1080, 720])

        pl_payload = json.dumps(
            {
                "title": "My Playlist",
                "entries": [
                    {"title": "Ep 1", "url": "https://example.com/1", "duration": 61},
                    {"title": "Ep 2", "url": "https://example.com/2", "duration": 3661},
                ],
            }
        )
        pl_info = parse_media_info_json("https://example.com/pl", pl_payload)
        self.assertTrue(pl_info.is_playlist)
        self.assertEqual(len(pl_info.entries), 2)
        self.assertEqual(pl_info.entries[0].duration, "1:01")
        self.assertEqual(pl_info.entries[1].duration, "1:01:01")
        self.assertEqual(format_duration(None), "—")


class TestCommandBuilder(unittest.TestCase):
    def test_video_1080_with_ffmpeg_and_subs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            settings = AppSettings(
                output_dir=tmp,
                quality="1080",
                audio_only=False,
                download_subtitles=True,
                subtitle_langs="en,bn",
                embed_metadata=True,
                embed_thumbnail=True,
            )
            cmd = build_yt_dlp_command(
                "https://youtu.be/test",
                settings,
                yt_dlp_path="/usr/bin/yt-dlp",
                ffmpeg_path="/home/user/.local/bin/ffmpeg",
            )
            self.assertEqual(cmd[0], "/usr/bin/yt-dlp")
            self.assertIn("--newline", cmd)
            self.assertIn("--ffmpeg-location", cmd)
            self.assertIn("/home/user/.local/bin", cmd)
            self.assertIn("bv*[height<=1080]+ba/b[height<=1080]/best", cmd)
            self.assertIn("--write-auto-subs", cmd)
            self.assertIn("--embed-subs", cmd)
            self.assertIn("--embed-metadata", cmd)
            self.assertIn("--embed-thumbnail", cmd)
            self.assertIn("--no-playlist", cmd)
            self.assertEqual(cmd[-1], "https://youtu.be/test")

    def test_audio_only_overrides_video_quality(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            settings = AppSettings(
                output_dir=tmp,
                quality="1080",
                audio_only=True,
                audio_format="opus",
                download_playlist=True,
            )
            cmd = build_yt_dlp_command("https://youtu.be/test", settings)
            self.assertIn("bestaudio/best", cmd)
            self.assertIn("-x", cmd)
            self.assertIn("opus", cmd)
            self.assertIn("--yes-playlist", cmd)
            self.assertNotIn("bv*[height<=1080]+ba/b[height<=1080]/best", cmd)

    def test_advanced_flags_trim_sponsorblock_archive_playlist_items(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            settings = AppSettings(
                output_dir=tmp,
                cookies_browser="firefox",
                trim_range="00:10-00:45",
                sponsorblock_mode="sponsor",
                use_archive=True,
                filename_template="%(uploader)s - %(title)s.%(ext)s",
            )
            with mock.patch(
                "seal_linux.downloader.get_archive_file_path",
                return_value=Path(tmp) / "archive.txt",
            ):
                cmd = build_yt_dlp_command(
                    "https://youtube.com/playlist?list=123",
                    settings,
                    ffmpeg_path="/usr/bin/ffmpeg",
                    playlist_items="1,3,5",
                )
            self.assertIn("--cookies-from-browser", cmd)
            self.assertIn("firefox", cmd)
            self.assertIn("--download-sections", cmd)
            self.assertIn("*00:10-00:45", cmd)
            self.assertIn("--force-keyframes-at-cuts", cmd)
            self.assertIn("--sponsorblock-remove", cmd)
            self.assertIn("sponsor", cmd)
            self.assertIn("--download-archive", cmd)
            self.assertIn("--playlist-items", cmd)
            self.assertIn("1,3,5", cmd)
            self.assertIn("--yes-playlist", cmd)
            self.assertIn(f"{tmp}/%(uploader)s - %(title)s.%(ext)s", cmd)

    def test_managed_yt_dlp_priority_and_env(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            managed = Path(tmp) / "bin" / "yt-dlp"
            managed.parent.mkdir(parents=True)
            managed.write_text("#!/bin/sh\n", encoding="utf-8")
            managed.chmod(0o755)
            with mock.patch(
                "seal_linux.downloader.get_managed_yt_dlp_path",
                return_value=managed,
            ):
                self.assertEqual(find_executable("yt-dlp"), str(managed))

            env = build_subprocess_env()
            self.assertIn(
                str(Path.home() / ".local" / "bin"),
                env["PATH"].split(os.pathsep),
            )
            self.assertTrue(is_yt_dlp_outdated("2024.04.09"))
            self.assertFalse(is_yt_dlp_outdated("2026.01.15"))


class TestThemesAndSettings(unittest.TestCase):
    def test_ten_trending_themes_and_css(self) -> None:
        trending_keys = [k for k in THEMES if k != "system"]
        self.assertEqual(len(trending_keys), 10)
        self.assertEqual(len(THEME_CHOICES), 11)
        for key, _name in THEME_CHOICES:
            css = generate_theme_css(key)
            self.assertIn(".seal-card", css)
            if key != "system":
                self.assertIn("window.seal-themed", css)

    def test_settings_roundtrip_and_bounds(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = Path(tmp) / "settings.json"
            s = AppSettings(
                output_dir=tmp,
                quality="720",
                audio_only=True,
                audio_format="flac",
                theme="catppuccin-mocha",
                max_concurrent=3,
                sponsorblock_mode="all",
                use_archive=True,
            )
            s.save(cfg)
            loaded = AppSettings.load(cfg)
            self.assertEqual(loaded.quality, "720")
            self.assertTrue(loaded.audio_only)
            self.assertEqual(loaded.audio_format, "flac")
            self.assertEqual(loaded.theme, "catppuccin-mocha")
            self.assertEqual(loaded.max_concurrent, 3)
            self.assertEqual(loaded.sponsorblock_mode, "all")
            self.assertTrue(loaded.use_archive)

            bad = AppSettings(output_dir=tmp, theme="unknown", max_concurrent=99)
            self.assertEqual(bad.theme, "system")
            self.assertEqual(bad.max_concurrent, 1)

    def test_history_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            hist_path = Path(tmp) / "history.json"
            store = HistoryStore(hist_path)
            store.add({"url": "https://example.com", "status": "completed"})
            reloaded = HistoryStore(hist_path)
            self.assertEqual(len(reloaded.entries), 1)
            reloaded.clear()
            self.assertEqual(HistoryStore(hist_path).entries, [])


if __name__ == "__main__":
    unittest.main()
