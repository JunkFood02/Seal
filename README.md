<div align="center">

<img src="linux/assets/seal-linux.png" width="144" height="144" alt="Seal Linux Logo" />

# Seal Linux

### Native GTK 4 Video & Audio Downloader for Linux

[![Build .deb](https://img.shields.io/github/actions/workflow/status/iamggd/Seal-linux/linux-deb.yml?branch=main&label=Build%20.deb&logo=githubactions)](https://github.com/iamggd/Seal-linux/actions/workflows/linux-deb.yml)
[![GitHub Release](https://img.shields.io/github/v/release/iamggd/Seal-linux?include_prereleases&label=Release&logo=github)](https://github.com/iamggd/Seal-linux/releases)
[![Platform](https://img.shields.io/badge/Platform-Linux%20Mint%20%7C%20Ubuntu%20%7C%20Debian-26a269?logo=linuxmint&logoColor=white)](https://github.com/iamggd/Seal-linux)
[![GTK 4](https://img.shields.io/badge/UI-GTK%204%20%2B%20Python%203-3584e4?logo=gtk&logoColor=white)](https://gtk.org/)
[![Supported Sites](https://img.shields.io/badge/Powered%20by-yt--dlp-ff0000?logo=youtube&logoColor=white)](https://github.com/yt-dlp/yt-dlp/blob/master/supportedsites.md)
[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-blue.svg)](LICENSE)

</div>

---

**Seal Linux** is a fast, native **GTK 4** desktop downloader for Linux Mint, Ubuntu, and Debian powered by [`yt-dlp`](https://github.com/yt-dlp/yt-dlp). Inspired by [Seal for Android](https://github.com/JunkFood02/Seal), it is built natively for Linux desktops with zero pip dependencies and packaged as an installable `.deb`.

---

## ✨ Features

- **Pre-download Metadata & Playlist Preview:** Fetch video thumbnail, title, channel, duration, and available resolutions (`Ctrl+I`), or pick specific items from a playlist before queueing.
- **10 Market-Trending UI Themes + Native GTK:** Switch themes live from the header bar without restarting.
- **Concurrent Downloads:** Run `1–3` downloads in parallel with per-job progress bars, speed/ETA telemetry, live logs, and individual job cancellation.
- **Built-in 1-Click `yt-dlp` Updater:** Downloads the latest official `yt-dlp_linux` release directly into `~/.local/share/seal-linux/bin/yt-dlp` so outdated distro packages (like Ubuntu/Mint `2024.04.09`) never break YouTube or Instagram.
- **Browser Cookie Import:** Select `Firefox`, `Google Chrome`, `Chromium`, `Brave`, or `Microsoft Edge` for login-protected or rate-limited sites (e.g. Instagram).
- **Power Options:**
  - Clip trimming (`--download-sections`, e.g. `00:30-01:45`)
  - SponsorBlock segment removal (`Skip Sponsors` / `Skip All Segments`)
  - Filename template presets (`Title`, `Channel - Title`, `Date - Title`, `Playlist Index - Title`, or custom)
  - Download archive duplicate skipping (`--download-archive`)
  - Subtitles, metadata & cover-art thumbnail embedding, and `aria2c` acceleration
- **Native Desktop Integration:**
  - Drag & drop URLs or `.txt` link lists anywhere onto the window
  - Single-instance CLI forwarding (`seal-linux "https://..."` adds to the active window)
  - Desktop notifications (`Gio.Notification`), persistent download history, AppStream metadata, and man page (`man seal-linux`)

---

## 🎨 Built-in Themes

| Theme | Style | Theme | Style |
| :--- | :--- | :--- | :--- |
| **System Native** | Follows Mint-Y / GTK | **Nord** | Arctic frost dark |
| **Catppuccin Mocha** | Warm pastel dark | **Gruvbox Dark** | Retro earthy dark |
| **Catppuccin Latte** | Warm pastel light | **Rosé Pine** | Muted editorial dark |
| **Tokyo Night** | Deep indigo dark | **One Dark Pro** | Classic editor dark |
| **Dracula** | Purple/pink dark | **Solarized Light** | Crisp cream light |
| **Material Ocean** | Deep teal-cyan dark | | |

---

## ⬇️ Installation (All Linux Distros)

### One-Line Terminal Install (All Distros — No Release Needed)
Works on **Linux Mint, Ubuntu, Debian, Fedora, Arch, Manjaro, and openSUSE** directly from `main`:
```bash
curl -fsSL https://raw.githubusercontent.com/iamggd/Seal-linux/main/install.sh | bash
```
*(Or user-local without `sudo` for app files: `curl -fsSL https://raw.githubusercontent.com/iamggd/Seal-linux/main/install.sh | bash -s -- --user`)*

**Uninstall:**
```bash
curl -fsSL https://raw.githubusercontent.com/iamggd/Seal-linux/main/linux/packaging/uninstall.sh | sudo bash
```

---

### Debian / Ubuntu / Linux Mint (`.deb`)
1. Download `seal-linux_*_all.deb` from [GitHub Releases](https://github.com/iamggd/Seal-linux/releases) (or [Actions](https://github.com/iamggd/Seal-linux/actions/workflows/linux-deb.yml)).
2. Install via `apt` so dependencies are resolved automatically:
   ```bash
   sudo apt install ./seal-linux_1.1.0_all.deb
   ```

### Fedora / RHEL / openSUSE (`.rpm`)
1. Install runtime dependencies:
   ```bash
   # Fedora / RHEL
   sudo dnf install python3 python3-gobject gtk4 yt-dlp ffmpeg
   # openSUSE
   sudo zypper install python3 python3-gobject gtk4 yt-dlp ffmpeg
   ```
2. Install the `.rpm` from [GitHub Releases](https://github.com/iamggd/Seal-linux/releases):
   ```bash
   sudo dnf install ./seal-linux-1.1.0-1.noarch.rpm
   ```

### Arch Linux / Manjaro / EndeavourOS (`PKGBUILD`)
```bash
git clone https://github.com/iamggd/Seal-linux.git
cd Seal-linux/linux/packaging
makepkg -si
```

### Any Linux Distro (Universal Installer)
Install dependencies (`python3`, `PyGObject`, `gtk4`, `yt-dlp`, `ffmpeg`), then run:
```bash
git clone https://github.com/iamggd/Seal-linux.git
cd Seal-linux
# User-local install (~/.local, no sudo needed):
bash linux/packaging/install.sh --user
# Or system-wide (/usr/local):
sudo bash linux/packaging/install.sh --system
```

### Flatpak (Experimental Manifest)
```bash
flatpak-builder --user --install --force-clean build-flatpak linux/packaging/io.github.iamggd.SealLinux.yml
```

> **Tip:** On first launch, if your header badge shows an old `yt-dlp` version (such as `2024.04.09`), click **Update yt-dlp** in the top bar once. Also install `ffmpeg` for merging 1080p/4K streams, audio extraction, and clip trimming.

---

## 🛠️ Build `.deb` from Source

### Prerequisites
```bash
sudo apt install python3 python3-gi gir1.2-gtk-4.0 yt-dlp ffmpeg desktop-file-utils
```

### Build & Install
```bash
git clone https://github.com/iamggd/Seal-linux.git
cd Seal-linux
bash linux/packaging/build-deb.sh
sudo apt install ./dist/seal-linux_1.1.0_all.deb
```

### Run from Source & Run Tests
```bash
# Launch directly without installing
PYTHONPATH=linux python3 -m seal_linux

# Run unit tests
PYTHONPATH=linux python3 -m unittest discover -s linux/tests -v
```

---

## ⌨️ Keyboard Shortcuts

| Shortcut | Action |
| :--- | :--- |
| `Ctrl + Enter` | Start / Queue Download |
| `Ctrl + Shift + V` | Paste URL & Queue Immediately |
| `Ctrl + I` | Fetch Video / Playlist Preview |
| `Ctrl + H` | Open Download History |
| `Ctrl + L` | Open Live `yt-dlp` Logs |
| `Ctrl + Q` | Quit Seal Linux |

---

## 📁 Repository Layout

- [`linux/`](linux/README.md) — Native GTK 4 Linux application, 10 trending themes, vector logo assets, unit tests, AppStream metadata, man page, and `.deb` packaging script.
- [`.github/workflows/linux-deb.yml`](.github/workflows/linux-deb.yml) — CI pipeline that tests, validates `.desktop`/AppStream metadata, builds the `.deb`, and publishes releases on `v*` tags.
- `app/` — Upstream Android source preserved from the forked repository.

---

## 🧱 Credits & License

- Powered by [yt-dlp](https://github.com/yt-dlp/yt-dlp), [FFmpeg](https://ffmpeg.org/), and [aria2](https://aria2.github.io/).
- Inspired by [JunkFood02/Seal](https://github.com/JunkFood02/Seal) (Android).
- Licensed under the **GNU General Public License v3.0** — see [LICENSE](LICENSE).

<div align="right">
  <a href="#seal-linux">👆 Back to top</a>
</div>
