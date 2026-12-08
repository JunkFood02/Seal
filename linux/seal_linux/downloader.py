"""yt-dlp discovery, metadata preview, command builder, and concurrent queue."""

from __future__ import annotations

from dataclasses import dataclass, field
import datetime
import hashlib
import json
import os
from pathlib import Path
import queue
import re
import shlex
import shutil
import subprocess
import tempfile
import threading
import urllib.parse
import urllib.request

from .settings import AppSettings, get_archive_file_path, get_data_dir


SEAL_PROG_PREFIX = "SEAL_PROG|"
YT_DLP_LINUX_URL = (
    "https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp_linux"
)

_DOWNLOAD_RE = re.compile(
    r"^\[download\]\s+(\d+(?:\.\d+)?)%.*?at\s+(\S+).*?ETA\s+(\S+)"
)
_DEST_RE = re.compile(r"^\[(?:download|ExtractAudio)\]\s+Destination:\s+(.+)$")
_MERGER_RE = re.compile(r'^\[Merger\]\s+Merging formats into\s+"(.+)"$')
_ALREADY_RE = re.compile(
    r"^\[download\]\s+(.+?)\s+has already been downloaded$"
)


def get_managed_yt_dlp_path() -> Path:
    """Return user-managed yt-dlp binary path inside Seal Linux data dir."""
    return get_data_dir() / "bin" / "yt-dlp"


def build_subprocess_env() -> dict[str, str]:
    """Build subprocess environment with user local bin directories on PATH."""
    env = os.environ.copy()
    extra_dirs = [
        str(get_managed_yt_dlp_path().parent),
        str(Path.home() / ".local" / "bin"),
        "/usr/local/bin",
    ]
    current_path = env.get("PATH", "")
    parts = [p for p in current_path.split(os.pathsep) if p]
    merged: list[str] = []
    for d in extra_dirs + parts:
        if d not in merged:
            merged.append(d)
    env["PATH"] = os.pathsep.join(merged)
    return env


def find_executable(name: str) -> str | None:
    """Locate an executable, preferring user-updated yt-dlp over system apt."""
    priority_candidates: list[Path] = []
    if name == "yt-dlp":
        priority_candidates.extend(
            [
                get_managed_yt_dlp_path(),
                Path.home() / ".local" / "bin" / "yt-dlp",
            ]
        )

    for candidate in priority_candidates:
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return str(candidate)

    found = shutil.which(name)
    if found:
        return found

    candidates = [
        Path.home() / ".local" / "bin" / name,
        Path("/usr/local/bin") / name,
        Path("/usr/bin") / name,
    ]
    for candidate in candidates:
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return str(candidate)
    return None


def get_yt_dlp_version(yt_dlp_path: str | None = None) -> str | None:
    """Return yt-dlp version string, or None if unavailable."""
    binary = yt_dlp_path or find_executable("yt-dlp")
    if not binary:
        return None
    try:
        res = subprocess.run(
            [binary, "--version"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        if res.returncode == 0:
            return res.stdout.strip()
    except Exception:
        pass
    return None


def is_yt_dlp_outdated(version: str | None) -> bool:
    """Return True if yt-dlp version is from an older year (< 2025)."""
    if not version:
        return False
    year_part = version.split(".", 1)[0]
    return year_part.isdigit() and int(year_part) < 2025


def update_yt_dlp(timeout: int = 60) -> tuple[bool, str]:
    """Download the latest standalone yt-dlp_linux binary into user data dir."""
    target = get_managed_yt_dlp_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp_path: Path | None = None
    try:
        req = urllib.request.Request(
            YT_DLP_LINUX_URL,
            headers={"User-Agent": "Seal-Linux/1.1"},
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            with tempfile.NamedTemporaryFile(
                dir=target.parent,
                prefix="yt-dlp-",
                suffix=".tmp",
                delete=False,
            ) as tmp:
                tmp_path = Path(tmp.name)
                shutil.copyfileobj(resp, tmp)

        os.chmod(tmp_path, 0o755)
        res = subprocess.run(
            [str(tmp_path), "--version"],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        if res.returncode != 0:
            raise RuntimeError(res.stderr.strip() or "Downloaded binary failed check")
        os.replace(tmp_path, target)
        return True, res.stdout.strip()
    except Exception as exc:
        if tmp_path is not None and tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass
        return False, str(exc)


def validate_url(url: str) -> tuple[bool, str]:
    """Validate that url is an http/https URL with a network location."""
    cleaned = url.strip()
    if not cleaned:
        return False, "Please enter a URL."
    try:
        parsed = urllib.parse.urlparse(cleaned)
    except Exception:
        return False, "Invalid URL format."
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return False, "Please enter a valid http:// or https:// URL."
    return True, cleaned


def parse_urls_from_text(text: str) -> tuple[list[str], int]:
    """Extract valid URLs from multi-line text, ignoring comments/blanks."""
    valid: list[str] = []
    invalid_count = 0
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        ok, cleaned = validate_url(line)
        if ok:
            valid.append(cleaned)
        else:
            invalid_count += 1
    return valid, invalid_count


def format_duration(seconds: float | int | None) -> str:
    """Format seconds as M:SS or H:MM:SS."""
    if seconds is None:
        return "—"
    total = max(0, int(seconds))
    hours, rem = divmod(total, 3600)
    minutes, secs = divmod(rem, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes}:{secs:02d}"


@dataclass
class PlaylistEntry:
    """Single item inside a playlist metadata response."""

    index: int
    title: str
    url: str
    duration: str = "—"


@dataclass
class MediaInfo:
    """Metadata preview fetched for a video or playlist URL."""

    url: str
    title: str
    uploader: str = ""
    duration: str = "—"
    thumbnail_url: str = ""
    is_playlist: bool = False
    entries: list[PlaylistEntry] = field(default_factory=list)
    resolutions: list[int] = field(default_factory=list)


def parse_media_info_json(url: str, raw_json: str) -> MediaInfo:
    """Parse yt-dlp --dump-single-json output into MediaInfo."""
    data = json.loads(raw_json)
    title = str(data.get("title") or url)
    uploader = str(data.get("uploader") or data.get("channel") or "")
    duration = format_duration(data.get("duration"))
    thumbnail_url = str(data.get("thumbnail") or "")

    entries_raw = data.get("entries")
    is_playlist = isinstance(entries_raw, list) and len(entries_raw) > 0
    entries: list[PlaylistEntry] = []
    if is_playlist:
        for idx, item in enumerate(entries_raw, start=1):
            if not isinstance(item, dict):
                continue
            item_url = str(
                item.get("webpage_url") or item.get("url") or ""
            )
            item_title = str(item.get("title") or item_url or f"Item {idx}")
            item_dur = format_duration(item.get("duration"))
            entries.append(
                PlaylistEntry(
                    index=idx,
                    title=item_title,
                    url=item_url,
                    duration=item_dur,
                )
            )
        if not thumbnail_url:
            for item in entries_raw:
                if isinstance(item, dict) and item.get("thumbnail"):
                    thumbnail_url = str(item["thumbnail"])
                    break

    heights: set[int] = set()
    for fmt in data.get("formats") or []:
        if isinstance(fmt, dict):
            h = fmt.get("height")
            if isinstance(h, int) and h > 0:
                heights.add(h)

    return MediaInfo(
        url=url,
        title=title,
        uploader=uploader,
        duration=duration,
        thumbnail_url=thumbnail_url,
        is_playlist=is_playlist,
        entries=entries,
        resolutions=sorted(heights, reverse=True),
    )


def fetch_media_info(
    url: str,
    cookies_browser: str = "none",
    timeout: int = 30,
) -> tuple[MediaInfo | None, str]:
    """Fetch video/playlist metadata without downloading media."""
    yt_dlp_path = find_executable("yt-dlp")
    if not yt_dlp_path:
        return None, "yt-dlp executable was not found."

    cmd = [
        yt_dlp_path,
        "--dump-single-json",
        "--flat-playlist",
        "--no-warnings",
        "--socket-timeout",
        "20",
    ]
    if cookies_browser and cookies_browser != "none":
        cmd.extend(["--cookies-from-browser", cookies_browser])
    cmd.append(url)

    try:
        res = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            env=build_subprocess_env(),
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return None, "Timed out while fetching media info."
    except Exception as exc:
        return None, str(exc)

    if res.returncode != 0:
        err = (res.stderr or res.stdout or "").strip()
        tail = "\n".join(err.splitlines()[-5:]) if err else "Failed to fetch metadata."
        return None, tail

    try:
        return parse_media_info_json(url, res.stdout), ""
    except Exception as exc:
        return None, f"Failed to parse metadata JSON: {exc}"


def download_thumbnail_to_cache(thumbnail_url: str, timeout: int = 12) -> Path | None:
    """Download a thumbnail image to XDG cache directory."""
    if not thumbnail_url or not thumbnail_url.startswith(("http://", "https://")):
        return None
    cache_base = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache"))
    thumb_dir = cache_base / "seal-linux" / "thumbs"
    thumb_dir.mkdir(parents=True, exist_ok=True)

    digest = hashlib.sha256(thumbnail_url.encode("utf-8")).hexdigest()[:16]
    target = thumb_dir / f"{digest}.img"
    if target.is_file() and target.stat().st_size > 0:
        return target

    try:
        req = urllib.request.Request(
            thumbnail_url,
            headers={"User-Agent": "Seal-Linux/1.1"},
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = resp.read(5 * 1024 * 1024)
        if data:
            target.write_bytes(data)
            return target
    except Exception:
        pass
    return None


def build_yt_dlp_command(
    url: str,
    settings: AppSettings,
    yt_dlp_path: str = "yt-dlp",
    ffmpeg_path: str | None = None,
    aria2c_path: str | None = None,
    playlist_items: str | None = None,
) -> list[str]:
    """Build a safe, non-interactive yt-dlp CLI invocation."""
    cmd: list[str] = [
        yt_dlp_path,
        "--newline",
        "--progress",
        "--progress-template",
        (
            "download:SEAL_PROG|%(progress._percent_str)s|"
            "%(progress._speed_str)s|%(progress._eta_str)s|%(progress.status)s"
        ),
        "--no-mtime",
        "--socket-timeout",
        "30",
    ]

    if ffmpeg_path:
        cmd.extend(["--ffmpeg-location", str(Path(ffmpeg_path).parent)])

    if settings.audio_only:
        cmd.extend(
            [
                "-f",
                "bestaudio/best",
                "-x",
                "--audio-format",
                settings.audio_format,
            ]
        )
    elif settings.quality != "best":
        height = settings.quality
        cmd.extend(
            [
                "-f",
                f"bv*[height<={height}]+ba/b[height<={height}]/best",
            ]
        )
    else:
        cmd.extend(["-f", "bv*+ba/b"])

    if settings.download_subtitles:
        langs = settings.subtitle_langs.strip() or "en"
        cmd.extend(
            [
                "--write-subs",
                "--write-auto-subs",
                "--sub-langs",
                langs,
            ]
        )
        if ffmpeg_path:
            cmd.append("--embed-subs")

    if settings.embed_metadata and ffmpeg_path:
        cmd.append("--embed-metadata")

    if settings.embed_thumbnail and ffmpeg_path:
        cmd.append("--embed-thumbnail")

    if playlist_items:
        cmd.extend(["--yes-playlist", "--playlist-items", playlist_items])
    elif settings.download_playlist:
        cmd.append("--yes-playlist")
    else:
        cmd.append("--no-playlist")

    if settings.use_aria2c and aria2c_path:
        cmd.extend(["--downloader", "aria2c"])

    if settings.cookies_browser and settings.cookies_browser != "none":
        cmd.extend(["--cookies-from-browser", settings.cookies_browser])

    trim = settings.trim_range.strip()
    if trim:
        section_expr = trim if trim.startswith("*") else f"*{trim}"
        cmd.extend(["--download-sections", section_expr])
        if ffmpeg_path:
            cmd.append("--force-keyframes-at-cuts")

    if settings.sponsorblock_mode in ("sponsor", "all"):
        cmd.extend(["--sponsorblock-remove", settings.sponsorblock_mode])

    if settings.use_archive:
        archive_path = get_archive_file_path()
        archive_path.parent.mkdir(parents=True, exist_ok=True)
        cmd.extend(["--download-archive", str(archive_path)])

    out_dir = Path(settings.output_dir or Path.home() / "Downloads")
    out_dir.mkdir(parents=True, exist_ok=True)
    tmpl = settings.filename_template.strip() or "%(title)s.%(ext)s"
    cmd.extend(["-o", str(out_dir / tmpl)])

    if settings.custom_args.strip():
        cmd.extend(shlex.split(settings.custom_args.strip()))

    cmd.append(url)
    return cmd


@dataclass
class ParsedLine:
    """Structured information parsed from a single yt-dlp output line."""

    percent: float | None = None
    speed: str | None = None
    eta: str | None = None
    phase: str | None = None
    filepath: str | None = None
    raw_line: str = ""


def parse_yt_dlp_line(line: str) -> ParsedLine:
    """Parse progress, phase, or destination filepath from a yt-dlp output line."""
    text = line.strip()
    result = ParsedLine(raw_line=text)
    if not text:
        return result

    if text.startswith(SEAL_PROG_PREFIX):
        parts = text.split("|", 4)
        if len(parts) == 5:
            _, pct_str, speed_str, eta_str, status_str = parts
            pct_clean = pct_str.strip().rstrip("%")
            try:
                result.percent = max(0.0, min(100.0, float(pct_clean)))
            except ValueError:
                pass
            result.speed = speed_str.strip() or "—"
            result.eta = eta_str.strip() or "—"
            result.phase = (
                "Finishing…" if status_str.strip() == "finished" else "Downloading"
            )
            return result

    match = _DOWNLOAD_RE.match(text)
    if match:
        try:
            result.percent = max(0.0, min(100.0, float(match.group(1))))
        except ValueError:
            pass
        result.speed = match.group(2)
        result.eta = match.group(3)
        result.phase = "Downloading"
        return result

    dest_match = _DEST_RE.match(text)
    if dest_match:
        result.filepath = dest_match.group(1).strip()
        result.phase = "Downloading"
        return result

    merger_match = _MERGER_RE.match(text)
    if merger_match:
        result.filepath = merger_match.group(1).strip()
        result.phase = "Merging audio & video…"
        return result

    already_match = _ALREADY_RE.match(text)
    if already_match:
        result.filepath = already_match.group(1).strip()
        result.percent = 100.0
        result.phase = "Already downloaded"
        return result

    if text.startswith("[ExtractAudio]"):
        result.phase = "Extracting audio…"
    elif text.startswith("[EmbedThumbnail]"):
        result.phase = "Embedding thumbnail…"
    elif text.startswith("[Metadata]"):
        result.phase = "Writing metadata…"
    elif text.startswith("[SponsorBlock]"):
        result.phase = "Removing sponsor segments…"

    return result


@dataclass
class DownloadEvent:
    """Event emitted from download workers to the UI main thread."""

    kind: str  # "started" | "progress" | "log" | "finished" | "error" | "cancelled" | "idle"
    job_id: int = 0
    url: str = ""
    percent: float = 0.0
    speed: str = "—"
    eta: str = "—"
    phase: str = ""
    line: str = ""
    filepath: str = ""
    title: str = ""
    error: str = ""
    timestamp: str = field(
        default_factory=lambda: datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    )


@dataclass
class _QueuedJob:
    job_id: int
    url: str
    settings: AppSettings
    playlist_items: str | None = None


@dataclass
class _ActiveJob:
    job_id: int
    url: str
    proc: subprocess.Popen[str] | None = None
    cancelled: bool = False


class DownloadManager:
    """Configurable concurrent download queue (1-3 workers) with safe cancellation."""

    def __init__(self) -> None:
        self.ui_queue: queue.Queue[DownloadEvent] = queue.Queue()
        self._lock = threading.Lock()
        self._next_job_id = 1
        self._pending: list[_QueuedJob] = []
        self._active: dict[int, _ActiveJob] = {}
        self._workers: list[threading.Thread] = []
        self._max_concurrent = 1
        self._stop_all = False

    def pending_urls(self) -> list[str]:
        """Return a snapshot of queued URLs."""
        with self._lock:
            return [job.url for job in self._pending]

    def active_jobs(self) -> dict[int, str]:
        """Return a snapshot of active job_id -> url."""
        with self._lock:
            return {jid: job.url for jid, job in self._active.items()}

    def active_url(self) -> str | None:
        """Return first active URL, if any."""
        with self._lock:
            for job in self._active.values():
                return job.url
            return None

    def set_max_concurrent(self, count: int) -> None:
        """Update concurrency limit (1..3)."""
        with self._lock:
            self._max_concurrent = max(1, min(3, int(count)))

    def enqueue(
        self,
        url: str,
        settings: AppSettings,
        playlist_items: str | None = None,
    ) -> int:
        """Queue a URL and ensure enough worker threads are active."""
        snapshot = AppSettings(**vars(settings))
        with self._lock:
            self._max_concurrent = max(1, min(3, int(snapshot.max_concurrent)))
            job_id = self._next_job_id
            self._next_job_id += 1
            self._pending.append(
                _QueuedJob(
                    job_id=job_id,
                    url=url,
                    settings=snapshot,
                    playlist_items=playlist_items,
                )
            )
            self._stop_all = False
            self._workers = [w for w in self._workers if w.is_alive()]
            needed = min(self._max_concurrent, len(self._pending) + len(self._active))
            while len(self._workers) < needed:
                t = threading.Thread(target=self._worker_loop, daemon=True)
                self._workers.append(t)
                t.start()
            return len(self._pending)

    def remove_pending(self, index: int) -> bool:
        """Remove a queued item by index."""
        with self._lock:
            if 0 <= index < len(self._pending):
                self._pending.pop(index)
                return True
        return False

    def cancel_current(self) -> None:
        """Terminate all currently active download jobs."""
        procs: list[subprocess.Popen[str] | None] = []
        with self._lock:
            for job in self._active.values():
                job.cancelled = True
                procs.append(job.proc)
        for proc in procs:
            self._terminate_process(proc)

    def cancel_job(self, job_id: int) -> None:
        """Terminate a specific active download job."""
        proc: subprocess.Popen[str] | None = None
        with self._lock:
            job = self._active.get(job_id)
            if job is not None:
                job.cancelled = True
                proc = job.proc
        self._terminate_process(proc)

    def clear_queue(self) -> None:
        """Remove all pending items and cancel active downloads."""
        procs: list[subprocess.Popen[str] | None] = []
        with self._lock:
            self._pending.clear()
            for job in self._active.values():
                job.cancelled = True
                procs.append(job.proc)
        for proc in procs:
            self._terminate_process(proc)

    def shutdown(self) -> None:
        """Stop all downloads cleanly on app exit."""
        procs: list[subprocess.Popen[str] | None] = []
        with self._lock:
            self._stop_all = True
            self._pending.clear()
            for job in self._active.values():
                job.cancelled = True
                procs.append(job.proc)
        for proc in procs:
            self._terminate_process(proc)

    @staticmethod
    def _terminate_process(proc: subprocess.Popen[str] | None) -> None:
        if proc is None or proc.poll() is not None:
            return
        try:
            proc.terminate()
            proc.wait(timeout=2)
        except Exception:
            try:
                proc.kill()
            except Exception:
                pass

    def _worker_loop(self) -> None:
        while True:
            with self._lock:
                if self._stop_all or not self._pending:
                    break
                if len(self._active) >= self._max_concurrent:
                    break
                queued = self._pending.pop(0)
                self._active[queued.job_id] = _ActiveJob(
                    job_id=queued.job_id, url=queued.url
                )

            self._run_single(queued)

            with self._lock:
                self._active.pop(queued.job_id, None)
                no_more = not self._pending and not self._active

            if no_more:
                self.ui_queue.put(DownloadEvent(kind="idle"))

    def _run_single(self, queued: _QueuedJob) -> None:
        url = queued.url
        job_id = queued.job_id
        settings = queued.settings

        yt_dlp_path = find_executable("yt-dlp")
        if not yt_dlp_path:
            self.ui_queue.put(
                DownloadEvent(
                    kind="error",
                    job_id=job_id,
                    url=url,
                    error="yt-dlp executable was not found.",
                )
            )
            return

        ffmpeg_path = find_executable("ffmpeg")
        aria2c_path = find_executable("aria2c")

        try:
            cmd = build_yt_dlp_command(
                url=url,
                settings=settings,
                yt_dlp_path=yt_dlp_path,
                ffmpeg_path=ffmpeg_path,
                aria2c_path=aria2c_path,
                playlist_items=queued.playlist_items,
            )
        except ValueError as exc:
            self.ui_queue.put(
                DownloadEvent(
                    kind="error",
                    job_id=job_id,
                    url=url,
                    error=f"Invalid custom yt-dlp options: {exc}",
                )
            )
            return

        self.ui_queue.put(
            DownloadEvent(
                kind="started",
                job_id=job_id,
                url=url,
                phase="Starting yt-dlp…",
            )
        )
        self.ui_queue.put(
            DownloadEvent(
                kind="log",
                job_id=job_id,
                url=url,
                line=f"[#{job_id}] $ {' '.join(cmd)}",
            )
        )

        last_filepath = ""
        last_lines: list[str] = []
        last_pct = 0.0
        last_speed = "—"
        last_eta = "—"

        try:
            proc = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                env=build_subprocess_env(),
                text=True,
                encoding="utf-8",
                errors="replace",
                bufsize=1,
            )
        except Exception as exc:
            self.ui_queue.put(
                DownloadEvent(
                    kind="error", job_id=job_id, url=url, error=str(exc)
                )
            )
            return

        with self._lock:
            active_job = self._active.get(job_id)
            if active_job is not None:
                active_job.proc = proc

        assert proc.stdout is not None
        for raw_line in proc.stdout:
            with self._lock:
                active_job = self._active.get(job_id)
                cancelled = self._stop_all or (
                    active_job is not None and active_job.cancelled
                )
            if cancelled:
                break

            parsed = parse_yt_dlp_line(raw_line)
            if parsed.filepath:
                last_filepath = parsed.filepath

            if parsed.raw_line and not parsed.raw_line.startswith(SEAL_PROG_PREFIX):
                last_lines.append(parsed.raw_line)
                if len(last_lines) > 25:
                    last_lines = last_lines[-25:]
                self.ui_queue.put(
                    DownloadEvent(
                        kind="log",
                        job_id=job_id,
                        url=url,
                        line=f"[#{job_id}] {parsed.raw_line}",
                    )
                )

            if (
                parsed.percent is not None
                or parsed.phase is not None
                or parsed.speed is not None
            ):
                if parsed.percent is not None:
                    last_pct = parsed.percent
                if parsed.speed is not None:
                    last_speed = parsed.speed
                if parsed.eta is not None:
                    last_eta = parsed.eta
                self.ui_queue.put(
                    DownloadEvent(
                        kind="progress",
                        job_id=job_id,
                        url=url,
                        percent=last_pct,
                        speed=last_speed,
                        eta=last_eta,
                        phase=parsed.phase or "Downloading",
                    )
                )

        rc = proc.wait()
        with self._lock:
            active_job = self._active.get(job_id)
            cancelled = self._stop_all or (
                active_job is not None and active_job.cancelled
            )

        if cancelled:
            self.ui_queue.put(
                DownloadEvent(kind="cancelled", job_id=job_id, url=url)
            )
            return

        title = Path(last_filepath).stem if last_filepath else url
        if rc == 0:
            self.ui_queue.put(
                DownloadEvent(
                    kind="finished",
                    job_id=job_id,
                    url=url,
                    percent=100.0,
                    filepath=last_filepath,
                    title=title,
                )
            )
        else:
            err_tail = "\n".join(last_lines[-6:]) or f"yt-dlp exited with code {rc}"
            self.ui_queue.put(
                DownloadEvent(
                    kind="error",
                    job_id=job_id,
                    url=url,
                    title=title,
                    error=err_tail,
                )
            )
