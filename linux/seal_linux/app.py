"""Native GTK 4 GUI for Seal Linux with 10 trending themes & rich features."""

from __future__ import annotations

from pathlib import Path
import queue
import subprocess
import sys
import threading

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, Gio, GLib, GObject, Gtk  # noqa: E402

from . import APP_ID, APP_NAME, APP_URL, __version__  # noqa: E402
from .downloader import (  # noqa: E402
    DownloadEvent,
    DownloadManager,
    MediaInfo,
    download_thumbnail_to_cache,
    fetch_media_info,
    find_executable,
    get_yt_dlp_version,
    is_yt_dlp_outdated,
    parse_urls_from_text,
    update_yt_dlp,
    validate_url,
)
from .settings import (  # noqa: E402
    AUDIO_FORMATS,
    COOKIE_BROWSERS,
    FILENAME_TEMPLATES,
    QUALITY_CHOICES,
    SPONSORBLOCK_MODES,
    AppSettings,
    HistoryStore,
)
from .themes import THEME_CHOICES, generate_theme_css, get_theme  # noqa: E402


class HistoryWindow(Gtk.Window):
    """Window showing completed and failed download history."""

    def __init__(self, parent: "SealMainWindow", history: HistoryStore) -> None:
        super().__init__(
            title="Download History",
            transient_for=parent,
            default_width=680,
            default_height=480,
        )
        self.history = history
        self.parent_window = parent

        root_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        root_box.set_margin_top(14)
        root_box.set_margin_bottom(14)
        root_box.set_margin_start(14)
        root_box.set_margin_end(14)
        self.set_child(root_box)

        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        title = Gtk.Label(label="Recent Downloads", xalign=0)
        title.add_css_class("seal-section-title")
        title.set_hexpand(True)
        header.append(title)

        clear_btn = Gtk.Button(label="Clear History")
        clear_btn.connect("clicked", self._on_clear)
        header.append(clear_btn)
        root_box.append(header)

        scrolled = Gtk.ScrolledWindow()
        scrolled.set_vexpand(True)
        scrolled.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        root_box.append(scrolled)

        self.listbox = Gtk.ListBox()
        self.listbox.set_selection_mode(Gtk.SelectionMode.NONE)
        self.listbox.add_css_class("seal-card")
        scrolled.set_child(self.listbox)

        self._populate()

    def _populate(self) -> None:
        while (child := self.listbox.get_first_child()) is not None:
            self.listbox.remove(child)

        if not self.history.entries:
            empty = Gtk.Label(label="No downloads recorded yet.")
            empty.set_margin_top(24)
            empty.set_margin_bottom(24)
            empty.add_css_class("seal-subtitle")
            self.listbox.append(empty)
            return

        for entry in reversed(self.history.entries):
            row_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            row_box.set_margin_top(6)
            row_box.set_margin_bottom(6)
            row_box.set_margin_start(6)
            row_box.set_margin_end(6)

            text_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            text_box.set_hexpand(True)

            title_text = entry.get("title") or entry.get("url") or "Unknown"
            title_lbl = Gtk.Label(label=title_text, xalign=0)
            title_lbl.set_ellipsize(3)
            text_box.append(title_lbl)

            status = entry.get("status", "completed").upper()
            ts = entry.get("timestamp", "")
            url = entry.get("url", "")
            meta_lbl = Gtk.Label(label=f"{ts}  •  {status}  •  {url}", xalign=0)
            meta_lbl.set_ellipsize(3)
            meta_lbl.add_css_class("seal-subtitle")
            text_box.append(meta_lbl)
            row_box.append(text_box)

            filepath = entry.get("filepath", "")
            if filepath and Path(filepath).parent.exists():
                open_btn = Gtk.Button(label="Open Folder")
                open_btn.connect(
                    "clicked",
                    lambda _b, folder=str(Path(filepath).parent): self.parent_window.open_folder(
                        folder
                    ),
                )
                row_box.append(open_btn)

            if url:
                requeue_btn = Gtk.Button(label="Queue Again")
                requeue_btn.connect(
                    "clicked",
                    lambda _b, u=url: self.parent_window.enqueue_url(u),
                )
                row_box.append(requeue_btn)

            self.listbox.append(row_box)

    def _on_clear(self, _btn: Gtk.Button) -> None:
        self.history.clear()
        self._populate()


class LogsWindow(Gtk.Window):
    """Live yt-dlp output viewer."""

    def __init__(self, parent: "SealMainWindow", lines: list[str]) -> None:
        super().__init__(
            title="yt-dlp Output Log",
            transient_for=parent,
            default_width=760,
            default_height=460,
        )
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        box.set_margin_top(12)
        box.set_margin_bottom(12)
        box.set_margin_start(12)
        box.set_margin_end(12)
        self.set_child(box)

        scrolled = Gtk.ScrolledWindow()
        scrolled.set_vexpand(True)
        box.append(scrolled)

        self.text_view = Gtk.TextView(editable=False, cursor_visible=False)
        self.text_view.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        self.text_view.add_css_class("seal-log-view")
        self.buffer = self.text_view.get_buffer()
        self.buffer.set_text("\n".join(lines))
        scrolled.set_child(self.text_view)

    def append_line(self, line: str) -> None:
        end_iter = self.buffer.get_end_iter()
        prefix = "\n" if self.buffer.get_char_count() > 0 else ""
        self.buffer.insert(end_iter, prefix + line)


class ShortcutsWindow(Gtk.Window):
    """Keyboard shortcuts quick reference window."""

    def __init__(self, parent: Gtk.Window) -> None:
        super().__init__(
            title="Keyboard Shortcuts",
            transient_for=parent,
            default_width=440,
            default_height=300,
        )
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        box.set_margin_top(18)
        box.set_margin_bottom(18)
        box.set_margin_start(18)
        box.set_margin_end(18)
        self.set_child(box)

        heading = Gtk.Label(label="Keyboard Shortcuts", xalign=0)
        heading.add_css_class("seal-section-title")
        box.append(heading)

        shortcuts = [
            ("Ctrl + Enter", "Start / Queue Download"),
            ("Ctrl + Shift + V", "Paste URL & Queue Immediately"),
            ("Ctrl + I", "Fetch Video / Playlist Preview"),
            ("Ctrl + H", "Open Download History"),
            ("Ctrl + L", "Open Live yt-dlp Logs"),
            ("Ctrl + Q", "Quit Seal Linux"),
        ]
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        card.add_css_class("seal-card")
        box.append(card)

        for keys, desc in shortcuts:
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
            key_lbl = Gtk.Label(label=keys, xalign=0)
            key_lbl.add_css_class("seal-pill")
            key_lbl.set_size_request(145, -1)
            row.append(key_lbl)
            desc_lbl = Gtk.Label(label=desc, xalign=0)
            desc_lbl.set_hexpand(True)
            row.append(desc_lbl)
            card.append(row)


class SealMainWindow(Gtk.ApplicationWindow):
    """Main Seal Linux window."""

    def __init__(self, app: Gtk.Application) -> None:
        super().__init__(application=app, title=APP_NAME)
        self.set_default_size(940, 820)
        self.set_size_request(720, 600)

        self.settings = AppSettings.load()
        self.history = HistoryStore()
        self.manager = DownloadManager()
        self.log_lines: list[str] = []
        self.logs_window: LogsWindow | None = None
        self.css_provider: Gtk.CssProvider | None = None

        self.active_jobs_ui: dict[int, dict[str, Gtk.Widget]] = {}
        self.preview_info: MediaInfo | None = None
        self.playlist_checks: list[tuple[int, Gtk.CheckButton]] = []
        self._toast_timeout_id = 0
        self._syncing_ui = False

        self._install_css()
        self._build_ui()
        self._setup_actions()
        self._setup_shortcuts()
        self._setup_drag_and_drop()
        self._sync_ui_from_settings()
        self._apply_theme(self.settings.theme)
        self._refresh_tool_status()

        self.connect("close-request", self._on_close_request)
        GLib.timeout_add(100, self._poll_events)

    def _install_css(self) -> None:
        display = Gdk.Display.get_default()
        if display is None:
            return
        self.css_provider = Gtk.CssProvider()
        Gtk.StyleContext.add_provider_for_display(
            display,
            self.css_provider,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
        )

    def _apply_theme(self, theme_key: str) -> None:
        palette = get_theme(theme_key)
        if self.css_provider is not None:
            self.css_provider.load_from_string(generate_theme_css(palette.key))

        if palette.key == "system":
            self.remove_css_class("seal-themed")
        else:
            self.add_css_class("seal-themed")
            gtk_settings = Gtk.Settings.get_default()
            if gtk_settings is not None:
                gtk_settings.set_property(
                    "gtk-application-prefer-dark-theme", palette.is_dark
                )

    def _build_ui(self) -> None:
        self.set_icon_name("seal-linux")
        header = Gtk.HeaderBar()
        self.set_titlebar(header)

        title_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        icon_file = self._find_logo_path()
        if icon_file is not None:
            logo_img = Gtk.Image.new_from_file(str(icon_file))
            logo_img.set_pixel_size(26)
            title_box.append(logo_img)

        header_title = Gtk.Label(label=APP_NAME)
        header_title.add_css_class("title")
        title_box.append(header_title)

        self.version_pill = Gtk.Label(label="checking yt-dlp…")
        self.version_pill.add_css_class("seal-pill")
        title_box.append(self.version_pill)

        self.update_btn = Gtk.Button(label="Update yt-dlp")
        self.update_btn.connect("clicked", self._on_update_yt_dlp)
        title_box.append(self.update_btn)
        header.set_title_widget(title_box)

        # Theme switcher in headerbar
        self.theme_dropdown = Gtk.DropDown.new_from_strings(
            [name for _, name in THEME_CHOICES]
        )
        self.theme_dropdown.set_tooltip_text("Switch UI Theme (10 trending themes)")
        self.theme_dropdown.connect("notify::selected", self._on_theme_changed)
        header.pack_start(self.theme_dropdown)

        # App menu
        menu = Gio.Menu()
        menu.append("Keyboard Shortcuts", "win.shortcuts")
        menu.append("About Seal Linux", "win.about")
        menu_btn = Gtk.MenuButton(label="Menu")
        menu_btn.set_menu_model(menu)
        header.pack_end(menu_btn)

        logs_btn = Gtk.Button(label="Logs")
        logs_btn.connect("clicked", self._on_show_logs)
        header.pack_end(logs_btn)

        history_btn = Gtk.Button(label="History")
        history_btn.connect("clicked", self._on_show_history)
        header.pack_end(history_btn)

        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.set_child(outer)

        # Non-blocking inline toast revealer
        self.toast_revealer = Gtk.Revealer()
        self.toast_revealer.set_transition_type(Gtk.RevealerTransitionType.SLIDE_DOWN)
        outer.append(self.toast_revealer)

        self.toast_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.toast_box.add_css_class("seal-toast")
        self.toast_box.set_margin_top(8)
        self.toast_box.set_margin_start(18)
        self.toast_box.set_margin_end(18)
        self.toast_revealer.set_child(self.toast_box)

        self.toast_label = Gtk.Label(label="", xalign=0)
        self.toast_label.set_hexpand(True)
        self.toast_label.set_wrap(True)
        self.toast_box.append(self.toast_label)

        toast_close = Gtk.Button(label="Dismiss")
        toast_close.connect("clicked", lambda _b: self.toast_revealer.set_reveal_child(False))
        self.toast_box.append(toast_close)

        scrolled = Gtk.ScrolledWindow()
        scrolled.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scrolled.set_vexpand(True)
        outer.append(scrolled)

        self.container = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        self.container.set_margin_top(14)
        self.container.set_margin_bottom(16)
        self.container.set_margin_start(18)
        self.container.set_margin_end(18)
        scrolled.set_child(self.container)

        # URL Input Card
        url_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        url_card.add_css_class("seal-card")
        self.container.append(url_card)

        url_head_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        url_heading = Gtk.Label(
            label="Video, Audio, or Playlist URL (Drag & Drop supported)", xalign=0
        )
        url_heading.add_css_class("seal-section-title")
        url_heading.set_hexpand(True)
        url_head_row.append(url_heading)
        url_card.append(url_head_row)

        url_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        url_card.append(url_row)

        self.url_entry = Gtk.Entry()
        self.url_entry.set_placeholder_text("https://www.youtube.com/watch?v=... or drop link/.txt here")
        self.url_entry.set_hexpand(True)
        self.url_entry.connect("activate", lambda _e: self._on_add_clicked())
        url_row.append(self.url_entry)

        paste_btn = Gtk.Button(label="Paste")
        paste_btn.connect("clicked", self._on_paste_clicked)
        url_row.append(paste_btn)

        self.preview_btn = Gtk.Button(label="Fetch Info")
        self.preview_btn.set_tooltip_text("Preview title, thumbnail, resolutions, or select playlist items")
        self.preview_btn.connect("clicked", lambda _b: self._on_fetch_info())
        url_row.append(self.preview_btn)

        import_btn = Gtk.Button(label="Import .txt")
        import_btn.connect("clicked", self._on_import_txt_clicked)
        url_row.append(import_btn)

        self.download_btn = Gtk.Button(label="Download")
        self.download_btn.add_css_class("suggested-action")
        self.download_btn.connect("clicked", lambda _b: self._on_add_clicked())
        url_row.append(self.download_btn)

        # Metadata Preview & Playlist Selector Card (collapsible)
        self.preview_revealer = Gtk.Revealer()
        self.preview_revealer.set_transition_type(Gtk.RevealerTransitionType.SLIDE_DOWN)
        self.container.append(self.preview_revealer)

        preview_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        preview_card.add_css_class("seal-preview-card")
        self.preview_revealer.set_child(preview_card)

        preview_top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        preview_card.append(preview_top)

        self.preview_thumb = Gtk.Picture()
        self.preview_thumb.set_size_request(144, 81)
        self.preview_thumb.set_can_shrink(True)
        preview_top.append(self.preview_thumb)

        preview_meta_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        preview_meta_box.set_hexpand(True)
        preview_top.append(preview_meta_box)

        self.preview_title_lbl = Gtk.Label(label="", xalign=0)
        self.preview_title_lbl.add_css_class("seal-section-title")
        self.preview_title_lbl.set_wrap(True)
        preview_meta_box.append(self.preview_title_lbl)

        self.preview_sub_lbl = Gtk.Label(label="", xalign=0)
        self.preview_sub_lbl.add_css_class("seal-subtitle")
        self.preview_sub_lbl.set_wrap(True)
        preview_meta_box.append(self.preview_sub_lbl)

        self.preview_res_lbl = Gtk.Label(label="", xalign=0)
        self.preview_res_lbl.add_css_class("seal-subtitle")
        self.preview_res_lbl.set_wrap(True)
        preview_meta_box.append(self.preview_res_lbl)

        preview_actions = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        preview_top.append(preview_actions)

        self.preview_queue_btn = Gtk.Button(label="Queue Now")
        self.preview_queue_btn.add_css_class("suggested-action")
        self.preview_queue_btn.connect("clicked", self._on_queue_preview)
        preview_actions.append(self.preview_queue_btn)

        hide_preview_btn = Gtk.Button(label="Close")
        hide_preview_btn.connect(
            "clicked", lambda _b: self.preview_revealer.set_reveal_child(False)
        )
        preview_actions.append(hide_preview_btn)

        # Playlist entry checklist (shown only for playlists)
        self.playlist_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.playlist_box.set_visible(False)
        preview_card.append(self.playlist_box)

        pl_toolbar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.playlist_box.append(pl_toolbar)

        self.pl_count_lbl = Gtk.Label(label="Playlist Items", xalign=0)
        self.pl_count_lbl.add_css_class("seal-section-title")
        self.pl_count_lbl.set_hexpand(True)
        pl_toolbar.append(self.pl_count_lbl)

        pl_all_btn = Gtk.Button(label="Select All")
        pl_all_btn.connect("clicked", lambda _b: self._set_all_playlist_checks(True))
        pl_toolbar.append(pl_all_btn)

        pl_none_btn = Gtk.Button(label="Select None")
        pl_none_btn.connect("clicked", lambda _b: self._set_all_playlist_checks(False))
        pl_toolbar.append(pl_none_btn)

        pl_scroll = Gtk.ScrolledWindow()
        pl_scroll.set_min_content_height(140)
        pl_scroll.set_max_content_height(220)
        self.playlist_box.append(pl_scroll)

        self.playlist_listbox = Gtk.ListBox()
        self.playlist_listbox.set_selection_mode(Gtk.SelectionMode.NONE)
        pl_scroll.set_child(self.playlist_listbox)

        # Active Downloads Card
        active_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        active_card.add_css_class("seal-card")
        self.container.append(active_card)

        active_header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        active_card.append(active_header)

        active_title = Gtk.Label(label="Active Downloads", xalign=0)
        active_title.add_css_class("seal-section-title")
        active_title.set_hexpand(True)
        active_header.append(active_title)

        self.cancel_all_btn = Gtk.Button(label="Cancel All")
        self.cancel_all_btn.add_css_class("destructive-action")
        self.cancel_all_btn.set_sensitive(False)
        self.cancel_all_btn.connect("clicked", lambda _b: self.manager.cancel_current())
        active_header.append(self.cancel_all_btn)

        self.active_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        active_card.append(self.active_box)
        self._render_idle_active_state()

        # Options Card
        options_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        options_card.add_css_class("seal-card")
        self.container.append(options_card)

        options_heading = Gtk.Label(label="Download Options", xalign=0)
        options_heading.add_css_class("seal-section-title")
        options_card.append(options_heading)

        grid = Gtk.Grid(column_spacing=12, row_spacing=10)
        options_card.append(grid)

        # Row 0: Quality & Audio format
        grid.attach(Gtk.Label(label="Quality:", xalign=0), 0, 0, 1, 1)
        self.quality_dropdown = Gtk.DropDown.new_from_strings(
            [label for _, label in QUALITY_CHOICES]
        )
        self.quality_dropdown.set_hexpand(True)
        self.quality_dropdown.connect("notify::selected", self._on_option_changed)
        grid.attach(self.quality_dropdown, 1, 0, 1, 1)

        self.audio_switch = Gtk.CheckButton(label="Audio Only")
        self.audio_switch.connect("toggled", self._on_option_changed)
        grid.attach(self.audio_switch, 2, 0, 1, 1)

        self.audio_format_dropdown = Gtk.DropDown.new_from_strings(
            [fmt.upper() for fmt in AUDIO_FORMATS]
        )
        self.audio_format_dropdown.connect("notify::selected", self._on_option_changed)
        grid.attach(self.audio_format_dropdown, 3, 0, 1, 1)

        # Row 1: Save directory
        grid.attach(Gtk.Label(label="Save to:", xalign=0), 0, 1, 1, 1)
        self.dir_entry = Gtk.Entry()
        self.dir_entry.set_editable(False)
        self.dir_entry.set_hexpand(True)
        grid.attach(self.dir_entry, 1, 1, 1, 1)

        browse_dir_btn = Gtk.Button(label="Choose…")
        browse_dir_btn.connect("clicked", self._on_choose_dir)
        grid.attach(browse_dir_btn, 2, 1, 1, 1)

        open_dir_btn = Gtk.Button(label="Open")
        open_dir_btn.connect(
            "clicked", lambda _b: self.open_folder(self.settings.output_dir)
        )
        grid.attach(open_dir_btn, 3, 1, 1, 1)

        # Row 2: Filename template preset & entry
        grid.attach(Gtk.Label(label="Filename:", xalign=0), 0, 2, 1, 1)
        self.template_dropdown = Gtk.DropDown.new_from_strings(
            [label for _, label in FILENAME_TEMPLATES] + ["Custom"]
        )
        self.template_dropdown.connect("notify::selected", self._on_template_preset_changed)
        grid.attach(self.template_dropdown, 1, 2, 1, 1)

        self.template_entry = Gtk.Entry()
        self.template_entry.set_placeholder_text("%(title)s.%(ext)s")
        self.template_entry.connect("changed", self._on_option_changed)
        grid.attach(self.template_entry, 2, 2, 2, 1)

        # Row 3: Subtitles & Playlist
        self.subtitles_switch = Gtk.CheckButton(label="Subtitles")
        self.subtitles_switch.connect("toggled", self._on_option_changed)
        grid.attach(self.subtitles_switch, 0, 3, 1, 1)

        self.sub_lang_entry = Gtk.Entry()
        self.sub_lang_entry.set_placeholder_text("en,bn")
        self.sub_lang_entry.connect("changed", self._on_option_changed)
        grid.attach(self.sub_lang_entry, 1, 3, 1, 1)

        self.playlist_switch = Gtk.CheckButton(label="Download Full Playlist")
        self.playlist_switch.connect("toggled", self._on_option_changed)
        grid.attach(self.playlist_switch, 2, 3, 2, 1)

        # Row 4: Cookies & SponsorBlock
        grid.attach(Gtk.Label(label="Cookies:", xalign=0), 0, 4, 1, 1)
        self.cookies_dropdown = Gtk.DropDown.new_from_strings(
            [label for _, label in COOKIE_BROWSERS]
        )
        self.cookies_dropdown.set_tooltip_text(
            "Import login cookies from your browser (for Instagram / restricted videos)"
        )
        self.cookies_dropdown.connect("notify::selected", self._on_option_changed)
        grid.attach(self.cookies_dropdown, 1, 4, 1, 1)

        grid.attach(Gtk.Label(label="SponsorBlock:", xalign=0), 2, 4, 1, 1)
        self.sponsorblock_dropdown = Gtk.DropDown.new_from_strings(
            [label for _, label in SPONSORBLOCK_MODES]
        )
        self.sponsorblock_dropdown.connect("notify::selected", self._on_option_changed)
        grid.attach(self.sponsorblock_dropdown, 3, 4, 1, 1)

        # Row 5: Trim range & Concurrent downloads
        grid.attach(Gtk.Label(label="Trim clip:", xalign=0), 0, 5, 1, 1)
        self.trim_entry = Gtk.Entry()
        self.trim_entry.set_placeholder_text("Optional e.g. 00:30-01:45")
        self.trim_entry.connect("changed", self._on_option_changed)
        grid.attach(self.trim_entry, 1, 5, 1, 1)

        grid.attach(Gtk.Label(label="Parallel jobs:", xalign=0), 2, 5, 1, 1)
        self.concurrent_dropdown = Gtk.DropDown.new_from_strings(["1", "2", "3"])
        self.concurrent_dropdown.connect("notify::selected", self._on_option_changed)
        grid.attach(self.concurrent_dropdown, 3, 5, 1, 1)

        # Row 6: Feature checkboxes
        toggles_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
        self.metadata_switch = Gtk.CheckButton(label="Metadata")
        self.metadata_switch.connect("toggled", self._on_option_changed)
        toggles_box.append(self.metadata_switch)

        self.thumbnail_switch = Gtk.CheckButton(label="Thumbnail")
        self.thumbnail_switch.connect("toggled", self._on_option_changed)
        toggles_box.append(self.thumbnail_switch)

        self.aria2_switch = Gtk.CheckButton(label="aria2c")
        self.aria2_switch.connect("toggled", self._on_option_changed)
        toggles_box.append(self.aria2_switch)

        self.archive_switch = Gtk.CheckButton(label="Skip Duplicates (Archive)")
        self.archive_switch.connect("toggled", self._on_option_changed)
        toggles_box.append(self.archive_switch)

        self.notify_switch = Gtk.CheckButton(label="Desktop Notifications")
        self.notify_switch.connect("toggled", self._on_option_changed)
        toggles_box.append(self.notify_switch)
        grid.attach(toggles_box, 0, 6, 4, 1)

        # Row 7: Custom args
        grid.attach(Gtk.Label(label="Custom args:", xalign=0), 0, 7, 1, 1)
        self.custom_args_entry = Gtk.Entry()
        self.custom_args_entry.set_placeholder_text(
            "Optional yt-dlp flags, e.g. --limit-rate 5M"
        )
        self.custom_args_entry.set_hexpand(True)
        self.custom_args_entry.connect("changed", self._on_option_changed)
        grid.attach(self.custom_args_entry, 1, 7, 3, 1)

        # Queue Card
        queue_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        queue_card.add_css_class("seal-card")
        queue_card.set_vexpand(True)
        self.container.append(queue_card)

        queue_header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        queue_title = Gtk.Label(label="Pending Queue", xalign=0)
        queue_title.add_css_class("seal-section-title")
        queue_title.set_hexpand(True)
        queue_header.append(queue_title)

        clear_queue_btn = Gtk.Button(label="Clear All")
        clear_queue_btn.connect("clicked", self._on_clear_queue)
        queue_header.append(clear_queue_btn)
        queue_card.append(queue_header)

        queue_scroll = Gtk.ScrolledWindow()
        queue_scroll.set_min_content_height(110)
        queue_scroll.set_vexpand(True)
        queue_card.append(queue_scroll)

        self.queue_listbox = Gtk.ListBox()
        self.queue_listbox.set_selection_mode(Gtk.SelectionMode.NONE)
        queue_scroll.set_child(self.queue_listbox)
        self._refresh_queue_ui()

        # Footer status bar
        self.footer_label = Gtk.Label(
            label=f"Seal Linux v{__version__} — Ready", xalign=0
        )
        self.footer_label.add_css_class("seal-subtitle")
        self.container.append(self.footer_label)

    def _setup_actions(self) -> None:
        shortcuts_action = Gio.SimpleAction.new("shortcuts", None)
        shortcuts_action.connect("activate", lambda _a, _p: ShortcutsWindow(self).present())
        self.add_action(shortcuts_action)

        about_action = Gio.SimpleAction.new("about", None)
        about_action.connect("activate", lambda _a, _p: self._show_about_dialog())
        self.add_action(about_action)

    def _setup_shortcuts(self) -> None:
        ctrl = Gtk.ShortcutController()
        ctrl.set_scope(Gtk.ShortcutScope.MANAGED)
        mappings = [
            ("<Control>Return", lambda *_a: self._on_add_clicked()),
            ("<Control><Shift>V", lambda *_a: self._paste_and_queue()),
            ("<Control>i", lambda *_a: self._on_fetch_info()),
            ("<Control>h", lambda *_a: self._on_show_history(None)),
            ("<Control>l", lambda *_a: self._on_show_logs(None)),
            ("<Control>q", lambda *_a: self.close()),
        ]
        for accel, cb in mappings:
            shortcut = Gtk.Shortcut.new(
                Gtk.ShortcutTrigger.parse_string(accel),
                Gtk.CallbackAction.new(lambda _w, _d, fn=cb: (fn(), True)[1]),
            )
            ctrl.add_shortcut(shortcut)
        self.add_controller(ctrl)

    def _setup_drag_and_drop(self) -> None:
        str_drop = Gtk.DropTarget.new(GObject.TYPE_STRING, Gdk.DragAction.COPY)
        str_drop.connect("drop", self._on_drop_text)
        self.container.add_controller(str_drop)

        file_drop = Gtk.DropTarget.new(Gio.File, Gdk.DragAction.COPY)
        file_drop.connect("drop", self._on_drop_file)
        self.container.add_controller(file_drop)

    def _on_drop_text(self, _target: Gtk.DropTarget, value: object, _x: float, _y: float) -> bool:
        if not isinstance(value, str):
            return False
        urls, _ = parse_urls_from_text(value)
        if not urls:
            ok, cleaned = validate_url(value)
            if ok:
                urls = [cleaned]
        if not urls:
            self.show_toast("Dropped text did not contain a valid http/https URL.", error=True)
            return False
        for url in urls:
            self.enqueue_url(url)
        self.show_toast(f"Queued {len(urls)} dropped URL(s).")
        return True

    def _on_drop_file(self, _target: Gtk.DropTarget, value: object, _x: float, _y: float) -> bool:
        if not isinstance(value, Gio.File):
            return False
        path = value.get_path()
        if not path:
            return False
        try:
            content = Path(path).read_text(encoding="utf-8")
        except OSError as exc:
            self.show_toast(f"Cannot read dropped file: {exc}", error=True)
            return False
        urls, _ = parse_urls_from_text(content)
        if not urls:
            self.show_toast("Dropped file has no valid http/https URLs.", error=True)
            return False
        for url in urls:
            self.enqueue_url(url)
        self.show_toast(f"Queued {len(urls)} URL(s) from {Path(path).name}.")
        return True

    def _sync_ui_from_settings(self) -> None:
        self._syncing_ui = True
        try:
            theme_keys = [key for key, _ in THEME_CHOICES]
            if self.settings.theme in theme_keys:
                self.theme_dropdown.set_selected(theme_keys.index(self.settings.theme))

            quality_keys = [key for key, _ in QUALITY_CHOICES]
            if self.settings.quality in quality_keys:
                self.quality_dropdown.set_selected(quality_keys.index(self.settings.quality))

            self.audio_switch.set_active(self.settings.audio_only)
            if self.settings.audio_format in AUDIO_FORMATS:
                self.audio_format_dropdown.set_selected(
                    AUDIO_FORMATS.index(self.settings.audio_format)
                )

            self.dir_entry.set_text(self.settings.output_dir)

            tmpl_values = [t for t, _ in FILENAME_TEMPLATES]
            if self.settings.filename_template in tmpl_values:
                self.template_dropdown.set_selected(
                    tmpl_values.index(self.settings.filename_template)
                )
            else:
                self.template_dropdown.set_selected(len(FILENAME_TEMPLATES))
            self.template_entry.set_text(self.settings.filename_template)

            self.subtitles_switch.set_active(self.settings.download_subtitles)
            self.sub_lang_entry.set_text(self.settings.subtitle_langs)
            self.playlist_switch.set_active(self.settings.download_playlist)

            browser_keys = [key for key, _ in COOKIE_BROWSERS]
            if self.settings.cookies_browser in browser_keys:
                self.cookies_dropdown.set_selected(
                    browser_keys.index(self.settings.cookies_browser)
                )

            sb_keys = [key for key, _ in SPONSORBLOCK_MODES]
            if self.settings.sponsorblock_mode in sb_keys:
                self.sponsorblock_dropdown.set_selected(
                    sb_keys.index(self.settings.sponsorblock_mode)
                )

            self.trim_entry.set_text(self.settings.trim_range)
            self.concurrent_dropdown.set_selected(
                max(0, min(2, self.settings.max_concurrent - 1))
            )

            self.metadata_switch.set_active(self.settings.embed_metadata)
            self.thumbnail_switch.set_active(self.settings.embed_thumbnail)
            self.aria2_switch.set_active(self.settings.use_aria2c)
            self.archive_switch.set_active(self.settings.use_archive)
            self.notify_switch.set_active(self.settings.desktop_notifications)
            self.custom_args_entry.set_text(self.settings.custom_args)
            self._update_option_sensitivity()
        finally:
            self._syncing_ui = False

    def _update_option_sensitivity(self) -> None:
        audio_only = self.audio_switch.get_active()
        self.quality_dropdown.set_sensitive(not audio_only)
        self.audio_format_dropdown.set_sensitive(audio_only)
        self.sub_lang_entry.set_sensitive(self.subtitles_switch.get_active())

    def _on_theme_changed(self, *_args: object) -> None:
        if self._syncing_ui:
            return
        idx = self.theme_dropdown.get_selected()
        if 0 <= idx < len(THEME_CHOICES):
            key, name = THEME_CHOICES[idx]
            self.settings.theme = key
            self.settings.save()
            self._apply_theme(key)
            self.show_toast(f"Theme switched to {name}")

    def _on_template_preset_changed(self, *_args: object) -> None:
        if self._syncing_ui:
            return
        idx = self.template_dropdown.get_selected()
        if 0 <= idx < len(FILENAME_TEMPLATES):
            self.template_entry.set_text(FILENAME_TEMPLATES[idx][0])

    def _on_option_changed(self, *_args: object) -> None:
        if self._syncing_ui:
            return
        q_idx = self.quality_dropdown.get_selected()
        if 0 <= q_idx < len(QUALITY_CHOICES):
            self.settings.quality = QUALITY_CHOICES[q_idx][0]
        self.settings.audio_only = self.audio_switch.get_active()
        a_idx = self.audio_format_dropdown.get_selected()
        if 0 <= a_idx < len(AUDIO_FORMATS):
            self.settings.audio_format = AUDIO_FORMATS[a_idx]
        self.settings.filename_template = (
            self.template_entry.get_text().strip() or "%(title)s.%(ext)s"
        )
        self.settings.download_subtitles = self.subtitles_switch.get_active()
        self.settings.subtitle_langs = self.sub_lang_entry.get_text().strip() or "en"
        self.settings.download_playlist = self.playlist_switch.get_active()

        c_idx = self.cookies_dropdown.get_selected()
        if 0 <= c_idx < len(COOKIE_BROWSERS):
            self.settings.cookies_browser = COOKIE_BROWSERS[c_idx][0]

        sb_idx = self.sponsorblock_dropdown.get_selected()
        if 0 <= sb_idx < len(SPONSORBLOCK_MODES):
            self.settings.sponsorblock_mode = SPONSORBLOCK_MODES[sb_idx][0]

        self.settings.trim_range = self.trim_entry.get_text().strip()
        self.settings.max_concurrent = int(self.concurrent_dropdown.get_selected()) + 1
        self.manager.set_max_concurrent(self.settings.max_concurrent)

        self.settings.embed_metadata = self.metadata_switch.get_active()
        self.settings.embed_thumbnail = self.thumbnail_switch.get_active()
        self.settings.use_aria2c = self.aria2_switch.get_active()
        self.settings.use_archive = self.archive_switch.get_active()
        self.settings.desktop_notifications = self.notify_switch.get_active()
        self.settings.custom_args = self.custom_args_entry.get_text()
        self._update_option_sensitivity()
        self.settings.save()

    def _refresh_tool_status(self) -> None:
        yt_dlp_ver = get_yt_dlp_version()
        ffmpeg_path = find_executable("ffmpeg")
        aria2c_path = find_executable("aria2c")

        self.version_pill.remove_css_class("seal-pill")
        self.version_pill.remove_css_class("seal-pill-warn")

        if yt_dlp_ver:
            self.version_pill.set_text(f"yt-dlp {yt_dlp_ver}")
            if is_yt_dlp_outdated(yt_dlp_ver):
                self.version_pill.add_css_class("seal-pill-warn")
                self.show_toast(
                    f"yt-dlp {yt_dlp_ver} is outdated — click 'Update yt-dlp' in the top bar.",
                    error=True,
                )
            else:
                self.version_pill.add_css_class("seal-pill")
        else:
            self.version_pill.add_css_class("seal-pill-warn")
            self.version_pill.set_text("yt-dlp missing")
            self.show_alert(
                "yt-dlp not found",
                "Click 'Update yt-dlp' in the top bar to download the latest yt-dlp binary.",
            )

        self.aria2_switch.set_sensitive(aria2c_path is not None)
        if aria2c_path is None:
            self.aria2_switch.set_tooltip_text("Install aria2 to enable aria2c downloader")

        if ffmpeg_path is None:
            self.footer_label.set_text(
                "Tip: Install ffmpeg for merging high-res video/audio and trimming clips."
            )

    def _on_update_yt_dlp(self, _btn: Gtk.Button) -> None:
        self.update_btn.set_sensitive(False)
        self.update_btn.set_label("Updating…")
        self.footer_label.set_text("Downloading latest yt-dlp release from GitHub…")

        def worker() -> None:
            ok, msg = update_yt_dlp()
            GLib.idle_add(self._on_update_yt_dlp_done, ok, msg)

        threading.Thread(target=worker, daemon=True).start()

    def _on_update_yt_dlp_done(self, ok: bool, msg: str) -> bool:
        self.update_btn.set_sensitive(True)
        self.update_btn.set_label("Update yt-dlp")
        if ok:
            self._refresh_tool_status()
            self.footer_label.set_text(f"Updated yt-dlp to {msg}")
            self.show_toast(f"Successfully updated to yt-dlp {msg}.")
        else:
            self.footer_label.set_text("yt-dlp update failed.")
            self.show_alert("yt-dlp update failed", msg)
        return False

    def _on_paste_clicked(self, _btn: Gtk.Button) -> None:
        self._read_clipboard(auto_queue=False)

    def _paste_and_queue(self) -> None:
        self._read_clipboard(auto_queue=True)

    def _read_clipboard(self, auto_queue: bool) -> None:
        display = Gdk.Display.get_default()
        if display is None:
            return
        clipboard = display.get_clipboard()
        clipboard.read_text_async(
            None, lambda cb, res: self._on_paste_ready(cb, res, auto_queue)
        )

    def _on_paste_ready(
        self, clipboard: Gdk.Clipboard, result: Gio.AsyncResult, auto_queue: bool
    ) -> None:
        try:
            text = clipboard.read_text_finish(result)
        except Exception:
            return
        if not text:
            return
        cleaned = text.strip()
        if auto_queue:
            ok, valid_url = validate_url(cleaned)
            if ok:
                self.enqueue_url(valid_url)
                self.show_toast(f"Queued from clipboard: {valid_url}")
            else:
                self.url_entry.set_text(cleaned)
                self.show_toast(valid_url, error=True)
        else:
            self.url_entry.set_text(cleaned)

    def _on_fetch_info(self) -> None:
        ok, result = validate_url(self.url_entry.get_text())
        if not ok:
            self.show_toast(result, error=True)
            return

        self.preview_btn.set_sensitive(False)
        self.preview_btn.set_label("Fetching…")
        self.footer_label.set_text(f"Fetching metadata for {result}…")

        cookies = self.settings.cookies_browser

        def worker() -> None:
            info, err = fetch_media_info(result, cookies_browser=cookies)
            thumb_path = (
                download_thumbnail_to_cache(info.thumbnail_url)
                if info and info.thumbnail_url
                else None
            )
            GLib.idle_add(self._on_fetch_info_done, info, err, thumb_path)

        threading.Thread(target=worker, daemon=True).start()

    def _on_fetch_info_done(
        self,
        info: MediaInfo | None,
        err: str,
        thumb_path: Path | None,
    ) -> bool:
        self.preview_btn.set_sensitive(True)
        self.preview_btn.set_label("Fetch Info")

        if info is None:
            self.show_toast("Failed to fetch metadata.", error=True)
            self.show_alert("Metadata lookup failed", err)
            return False

        self.preview_info = info
        self.preview_title_lbl.set_text(info.title)
        meta_parts = [p for p in (info.uploader, f"Duration: {info.duration}") if p]
        if info.is_playlist:
            meta_parts.append(f"Playlist ({len(info.entries)} items)")
        self.preview_sub_lbl.set_text("  •  ".join(meta_parts))

        if info.resolutions:
            res_str = ", ".join(f"{h}p" for h in info.resolutions[:6])
            self.preview_res_lbl.set_text(f"Available video heights: {res_str}")
        else:
            self.preview_res_lbl.set_text(
                "Playlist ready — select items below to queue."
                if info.is_playlist
                else "Formats ready to download."
            )

        if thumb_path and thumb_path.is_file():
            try:
                self.preview_thumb.set_filename(str(thumb_path))
                self.preview_thumb.set_visible(True)
            except Exception:
                self.preview_thumb.set_visible(False)
        else:
            self.preview_thumb.set_visible(False)

        while (child := self.playlist_listbox.get_first_child()) is not None:
            self.playlist_listbox.remove(child)
        self.playlist_checks.clear()

        if info.is_playlist and info.entries:
            self.playlist_box.set_visible(True)
            self.pl_count_lbl.set_text(f"Playlist Items ({len(info.entries)})")
            self.preview_queue_btn.set_label("Queue Selected")
            for entry in info.entries:
                cb = Gtk.CheckButton(
                    label=f"{entry.index}. {entry.title} ({entry.duration})"
                )
                cb.set_active(True)
                self.playlist_checks.append((entry.index, cb))
                self.playlist_listbox.append(cb)
        else:
            self.playlist_box.set_visible(False)
            self.preview_queue_btn.set_label("Queue Video")

        self.preview_revealer.set_reveal_child(True)
        self.footer_label.set_text(f"Preview loaded: {info.title}")
        return False

    def _set_all_playlist_checks(self, active: bool) -> None:
        for _idx, cb in self.playlist_checks:
            cb.set_active(active)

    def _on_queue_preview(self, _btn: Gtk.Button) -> None:
        if self.preview_info is None:
            return
        if self.preview_info.is_playlist and self.playlist_checks:
            selected = [str(idx) for idx, cb in self.playlist_checks if cb.get_active()]
            if not selected:
                self.show_toast("Select at least one playlist item.", error=True)
                return
            items_spec = ",".join(selected)
            self.enqueue_url(self.preview_info.url, playlist_items=items_spec)
            self.show_toast(
                f"Queued {len(selected)} selected item(s) from playlist."
            )
        else:
            self.enqueue_url(self.preview_info.url)
            self.show_toast(f"Queued: {self.preview_info.title}")

    def _on_import_txt_clicked(self, _btn: Gtk.Button) -> None:
        dialog = Gtk.FileDialog(title="Select URL List (.txt)")
        dialog.open(self, None, self._on_import_txt_done)

    def _on_import_txt_done(
        self, dialog: Gtk.FileDialog, result: Gio.AsyncResult
    ) -> None:
        try:
            gfile = dialog.open_finish(result)
        except Exception:
            return
        if gfile is None:
            return
        path = gfile.get_path()
        if not path:
            return
        try:
            content = Path(path).read_text(encoding="utf-8")
        except OSError as exc:
            self.show_alert("Failed to read file", str(exc))
            return

        urls, invalid_count = parse_urls_from_text(content)
        if not urls:
            self.show_toast("No http/https URLs found in that file.", error=True)
            return
        for url in urls:
            self.manager.enqueue(url, self.settings)
        self._refresh_queue_ui()
        msg = f"Added {len(urls)} URL(s) from file."
        if invalid_count:
            msg += f" Skipped {invalid_count} invalid line(s)."
        self.show_toast(msg)

    def _on_choose_dir(self, _btn: Gtk.Button) -> None:
        dialog = Gtk.FileDialog(title="Select Download Folder")
        current = Path(self.settings.output_dir)
        if current.exists():
            dialog.set_initial_folder(Gio.File.new_for_path(str(current)))
        dialog.select_folder(self, None, self._on_choose_dir_done)

    def _on_choose_dir_done(
        self, dialog: Gtk.FileDialog, result: Gio.AsyncResult
    ) -> None:
        try:
            gfile = dialog.select_folder_finish(result)
        except Exception:
            return
        if gfile is None:
            return
        path = gfile.get_path()
        if path:
            self.settings.output_dir = path
            self.dir_entry.set_text(path)
            self.settings.save()

    def _on_add_clicked(self) -> None:
        raw = self.url_entry.get_text()
        ok, result = validate_url(raw)
        if not ok:
            self.show_toast(result, error=True)
            return
        self.url_entry.set_text("")
        self.enqueue_url(result)

    def enqueue_url(self, url: str, playlist_items: str | None = None) -> None:
        """Add a validated URL to the download queue."""
        self.manager.enqueue(url, self.settings, playlist_items=playlist_items)
        self._refresh_queue_ui()
        self.footer_label.set_text(f"Queued: {url}")

    def _on_clear_queue(self, _btn: Gtk.Button) -> None:
        self.manager.clear_queue()
        self._refresh_queue_ui()
        self.show_toast("Queue cleared.")

    def _refresh_queue_ui(self) -> None:
        while (child := self.queue_listbox.get_first_child()) is not None:
            self.queue_listbox.remove(child)

        pending = self.manager.pending_urls()
        if not pending:
            empty = Gtk.Label(label="Queue is empty.")
            empty.set_margin_top(16)
            empty.set_margin_bottom(16)
            empty.add_css_class("seal-subtitle")
            self.queue_listbox.append(empty)
            return

        for idx, url in enumerate(pending):
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            row.set_margin_top(4)
            row.set_margin_bottom(4)
            row.set_margin_start(6)
            row.set_margin_end(6)

            lbl = Gtk.Label(label=f"{idx + 1}. {url}", xalign=0)
            lbl.set_hexpand(True)
            lbl.set_ellipsize(3)
            row.append(lbl)

            rm_btn = Gtk.Button(label="Remove")
            rm_btn.connect("clicked", lambda _b, i=idx: self._remove_queue_item(i))
            row.append(rm_btn)
            self.queue_listbox.append(row)

    def _remove_queue_item(self, index: int) -> None:
        self.manager.remove_pending(index)
        self._refresh_queue_ui()

    def _clear_active_box(self) -> None:
        while (child := self.active_box.get_first_child()) is not None:
            self.active_box.remove(child)

    def _render_idle_active_state(self) -> None:
        self._clear_active_box()
        lbl = Gtk.Label(label="Idle — Ready to download", xalign=0)
        lbl.add_css_class("seal-subtitle")
        self.active_box.append(lbl)

        bar = Gtk.ProgressBar()
        bar.set_show_text(True)
        bar.set_text("0%")
        self.active_box.append(bar)
        self.cancel_all_btn.set_sensitive(False)

    def _ensure_job_row(self, job_id: int, url: str) -> dict[str, Gtk.Widget]:
        if not self.active_jobs_ui:
            self._clear_active_box()

        if job_id in self.active_jobs_ui:
            return self.active_jobs_ui[job_id]

        row = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        row.append(top)

        title_lbl = Gtk.Label(label=f"[#{job_id}] {url}", xalign=0)
        title_lbl.set_hexpand(True)
        title_lbl.set_ellipsize(3)
        top.append(title_lbl)

        cancel_btn = Gtk.Button(label="Cancel")
        cancel_btn.add_css_class("destructive-action")
        cancel_btn.connect("clicked", lambda _b, jid=job_id: self.manager.cancel_job(jid))
        top.append(cancel_btn)

        bar = Gtk.ProgressBar()
        bar.set_show_text(True)
        bar.set_text("0%")
        row.append(bar)

        meta_lbl = Gtk.Label(
            label="Speed: —   •   ETA: —   •   Phase: Starting…", xalign=0
        )
        meta_lbl.add_css_class("seal-progress-meta")
        row.append(meta_lbl)

        self.active_box.append(row)
        self.cancel_all_btn.set_sensitive(True)

        widgets: dict[str, Gtk.Widget] = {
            "row": row,
            "title": title_lbl,
            "bar": bar,
            "meta": meta_lbl,
        }
        self.active_jobs_ui[job_id] = widgets
        return widgets

    def _remove_job_row(self, job_id: int) -> None:
        widgets = self.active_jobs_ui.pop(job_id, None)
        if widgets is not None:
            self.active_box.remove(widgets["row"])
        if not self.active_jobs_ui:
            self._render_idle_active_state()

    def _poll_events(self) -> bool:
        while True:
            try:
                ev = self.manager.ui_queue.get_nowait()
            except queue.Empty:
                break
            self._handle_event(ev)
        return True

    def _handle_event(self, ev: DownloadEvent) -> None:
        if ev.kind == "started":
            widgets = self._ensure_job_row(ev.job_id, ev.url)
            meta = widgets["meta"]
            assert isinstance(meta, Gtk.Label)
            meta.set_text(f"Speed: —   •   ETA: —   •   Phase: {ev.phase}")
            self._refresh_queue_ui()
        elif ev.kind == "progress":
            widgets = self._ensure_job_row(ev.job_id, ev.url)
            bar = widgets["bar"]
            meta = widgets["meta"]
            assert isinstance(bar, Gtk.ProgressBar)
            assert isinstance(meta, Gtk.Label)
            bar.set_fraction(max(0.0, min(1.0, ev.percent / 100.0)))
            bar.set_text(f"{ev.percent:.1f}%")
            meta.set_text(
                f"Speed: {ev.speed}   •   ETA: {ev.eta}   •   Phase: {ev.phase}"
            )
        elif ev.kind == "log":
            self.log_lines.append(ev.line)
            if len(self.log_lines) > 500:
                self.log_lines = self.log_lines[-500:]
            if self.logs_window is not None:
                self.logs_window.append_line(ev.line)
        elif ev.kind == "finished":
            self._remove_job_row(ev.job_id)
            self.footer_label.set_text(f"Finished: {ev.title}")
            self.show_toast(f"Download finished: {ev.title}")
            self._send_desktop_notification("Download complete", ev.title)
            self.history.add(
                {
                    "url": ev.url,
                    "title": ev.title,
                    "filepath": ev.filepath,
                    "status": "completed",
                    "timestamp": ev.timestamp,
                }
            )
        elif ev.kind == "cancelled":
            self._remove_job_row(ev.job_id)
            self.footer_label.set_text(f"Cancelled: {ev.url}")
            self.show_toast(f"Cancelled: {ev.url}")
        elif ev.kind == "error":
            self._remove_job_row(ev.job_id)
            self.footer_label.set_text(f"Download failed: {ev.url}")
            self._send_desktop_notification("Download failed", ev.title or ev.url)
            self.history.add(
                {
                    "url": ev.url,
                    "title": ev.title or ev.url,
                    "filepath": "",
                    "status": "error",
                    "error": ev.error,
                    "timestamp": ev.timestamp,
                }
            )
            self.show_alert("Download failed", ev.error)
        elif ev.kind == "idle":
            if not self.active_jobs_ui:
                self._render_idle_active_state()
            self._refresh_queue_ui()

    def _send_desktop_notification(self, title: str, body: str) -> None:
        if not self.settings.desktop_notifications:
            return
        app = self.get_application()
        if app is None:
            return
        try:
            notif = Gio.Notification.new(title)
            notif.set_body(body)
            notif.set_icon(Gio.ThemedIcon.new("seal-linux"))
            app.send_notification("seal-download-status", notif)
        except Exception:
            pass

    def show_toast(self, message: str, error: bool = False) -> None:
        """Display a non-blocking inline banner inside the window."""
        self.toast_box.remove_css_class("seal-toast")
        self.toast_box.remove_css_class("seal-toast-error")
        self.toast_box.add_css_class("seal-toast-error" if error else "seal-toast")
        self.toast_label.set_text(message)
        self.toast_revealer.set_reveal_child(True)

        if self._toast_timeout_id:
            GLib.source_remove(self._toast_timeout_id)
            self._toast_timeout_id = 0
        self._toast_timeout_id = GLib.timeout_add_seconds(5, self._hide_toast)

    def _hide_toast(self) -> bool:
        self._toast_timeout_id = 0
        self.toast_revealer.set_reveal_child(False)
        return False

    def _show_about_dialog(self) -> None:
        dialog = Gtk.AboutDialog(
            transient_for=self,
            modal=True,
            program_name=APP_NAME,
            version=__version__,
            comments="Native GTK 4 video & audio downloader for Linux powered by yt-dlp.",
            website=APP_URL,
            website_label="GitHub Repository",
            license_type=Gtk.License.GPL_3_0,
            authors=["iamggd"],
            credit_section="Powered By",
        )
        logo_path = self._find_logo_path()
        if logo_path is not None:
            try:
                dialog.set_logo(Gdk.Texture.new_from_filename(str(logo_path)))
            except Exception:
                pass
        dialog.present()

    def _on_show_history(self, _btn: Gtk.Button | None) -> None:
        win = HistoryWindow(self, self.history)
        win.present()

    def _on_show_logs(self, _btn: Gtk.Button | None) -> None:
        if self.logs_window is None:
            self.logs_window = LogsWindow(self, self.log_lines)
            self.logs_window.connect(
                "close-request", lambda _w: self._on_logs_closed()
            )
        self.logs_window.present()

    @staticmethod
    def _find_logo_path() -> Path | None:
        candidates = [
            Path(__file__).resolve().parent.parent / "assets" / "seal-linux.svg",
            Path(__file__).resolve().parent.parent / "assets" / "seal-linux.png",
            Path("/usr/share/icons/hicolor/scalable/apps/seal-linux.svg"),
            Path("/usr/share/icons/hicolor/512x512/apps/seal-linux.png"),
        ]
        for candidate in candidates:
            if candidate.is_file():
                return candidate
        return None

    def _on_logs_closed(self) -> bool:
        self.logs_window = None
        return False

    def open_folder(self, folder: str) -> None:
        """Open a directory using the desktop file manager."""
        target = Path(folder)
        if not target.exists():
            self.show_toast(f"Directory does not exist: {folder}", error=True)
            return
        try:
            subprocess.Popen(["xdg-open", str(target)])
        except Exception as exc:
            self.show_alert("Cannot open folder", str(exc))

    def show_alert(self, title: str, detail: str) -> None:
        """Show a non-blocking GTK 4 alert dialog."""
        alert = Gtk.AlertDialog(message=title, detail=detail)
        alert.show(self)

    def _on_close_request(self, _win: Gtk.Window) -> bool:
        self.manager.shutdown()
        return False


class SealApplication(Gtk.Application):
    """Single-instance GTK Application entrypoint with CLI URL forwarding."""

    def __init__(self) -> None:
        super().__init__(
            application_id=APP_ID,
            flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE,
        )
        self.window: SealMainWindow | None = None

    def do_activate(self) -> None:
        if self.window is None:
            self.window = SealMainWindow(self)
        self.window.present()

    def do_command_line(self, command_line: Gio.ApplicationCommandLine) -> int:
        self.activate()
        args = command_line.get_arguments()[1:]
        if args and self.window is not None:
            queued = 0
            for raw in args:
                ok, url = validate_url(raw)
                if ok:
                    self.window.enqueue_url(url)
                    queued += 1
            if queued:
                self.window.show_toast(f"Queued {queued} URL(s) from command line.")
        return 0


def main(argv: list[str] | None = None) -> int:
    app = SealApplication()
    return app.run(argv if argv is not None else sys.argv)
