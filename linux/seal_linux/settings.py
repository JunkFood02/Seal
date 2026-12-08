"""Persistent application settings and download history storage."""

from __future__ import annotations

from dataclasses import asdict, dataclass
import json
import os
from pathlib import Path
from typing import Any

from .themes import THEMES


QUALITY_CHOICES: list[tuple[str, str]] = [
    ("best", "Best Quality"),
    ("2160", "4K (2160p)"),
    ("1080", "1080p Full HD"),
    ("720", "720p HD"),
    ("480", "480p"),
    ("360", "360p"),
]

AUDIO_FORMATS: list[str] = ["mp3", "m4a", "opus", "flac"]

COOKIE_BROWSERS: list[tuple[str, str]] = [
    ("none", "None"),
    ("firefox", "Firefox"),
    ("chrome", "Google Chrome"),
    ("chromium", "Chromium"),
    ("brave", "Brave"),
    ("edge", "Microsoft Edge"),
]

FILENAME_TEMPLATES: list[tuple[str, str]] = [
    ("%(title)s.%(ext)s", "Title (Default)"),
    ("%(uploader)s - %(title)s.%(ext)s", "Channel - Title"),
    ("%(upload_date)s - %(title)s.%(ext)s", "Date - Title"),
    ("%(playlist_index)s - %(title)s.%(ext)s", "Playlist Index - Title"),
]

SPONSORBLOCK_MODES: list[tuple[str, str]] = [
    ("none", "Off"),
    ("sponsor", "Skip Sponsors"),
    ("all", "Skip All Segments"),
]


def get_config_dir() -> Path:
    """Return XDG config directory for Seal Linux."""
    base = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    return base / "seal-linux"


def get_data_dir() -> Path:
    """Return XDG data directory for Seal Linux."""
    base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
    return base / "seal-linux"


def get_archive_file_path() -> Path:
    """Return download archive file path."""
    return get_data_dir() / "archive.txt"


def default_download_dir() -> Path:
    """Return default Downloads directory."""
    downloads = Path.home() / "Downloads"
    return downloads if downloads.exists() else Path.home()


@dataclass
class AppSettings:
    """User preferences persisted across sessions."""

    output_dir: str = ""
    quality: str = "best"
    audio_only: bool = False
    audio_format: str = "mp3"
    download_subtitles: bool = False
    subtitle_langs: str = "en"
    embed_metadata: bool = True
    embed_thumbnail: bool = True
    download_playlist: bool = False
    use_aria2c: bool = False
    cookies_browser: str = "none"
    filename_template: str = "%(title)s.%(ext)s"
    use_archive: bool = False
    trim_range: str = ""
    sponsorblock_mode: str = "none"
    max_concurrent: int = 1
    desktop_notifications: bool = True
    theme: str = "system"
    custom_args: str = ""

    def __post_init__(self) -> None:
        if not self.output_dir:
            self.output_dir = str(default_download_dir())
        valid_qualities = {key for key, _ in QUALITY_CHOICES}
        if self.quality not in valid_qualities:
            self.quality = "best"
        if self.audio_format not in AUDIO_FORMATS:
            self.audio_format = "mp3"
        valid_browsers = {key for key, _ in COOKIE_BROWSERS}
        if self.cookies_browser not in valid_browsers:
            self.cookies_browser = "none"
        valid_sb = {key for key, _ in SPONSORBLOCK_MODES}
        if self.sponsorblock_mode not in valid_sb:
            self.sponsorblock_mode = "none"
        if not self.filename_template:
            self.filename_template = "%(title)s.%(ext)s"
        if self.max_concurrent not in (1, 2, 3):
            self.max_concurrent = 1
        if self.theme not in THEMES:
            self.theme = "system"

    @classmethod
    def load(cls, path: Path | None = None) -> "AppSettings":
        """Load settings from disk, falling back to defaults on error."""
        target = path or (get_config_dir() / "settings.json")
        if not target.exists():
            return cls()
        try:
            raw = json.loads(target.read_text(encoding="utf-8"))
            if not isinstance(raw, dict):
                return cls()
            allowed = {k: v for k, v in raw.items() if k in cls.__dataclass_fields__}
            return cls(**allowed)
        except Exception:
            return cls()

    def save(self, path: Path | None = None) -> None:
        """Persist settings to disk."""
        target = path or (get_config_dir() / "settings.json")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(asdict(self), indent=2), encoding="utf-8")


class HistoryStore:
    """Bounded JSON history of finished/failed downloads."""

    MAX_ITEMS = 200

    def __init__(self, path: Path | None = None) -> None:
        self.path = path or (get_data_dir() / "history.json")
        self.entries: list[dict[str, Any]] = self._load()

    def _load(self) -> list[dict[str, Any]]:
        if not self.path.exists():
            return []
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(data, list):
                return [item for item in data if isinstance(item, dict)][-self.MAX_ITEMS :]
        except Exception:
            pass
        return []

    def add(self, entry: dict[str, Any]) -> None:
        """Append a history record and persist."""
        self.entries.append(entry)
        if len(self.entries) > self.MAX_ITEMS:
            self.entries = self.entries[-self.MAX_ITEMS :]
        self._save()

    def clear(self) -> None:
        """Clear all history entries."""
        self.entries = []
        self._save()

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.entries, indent=2), encoding="utf-8")
