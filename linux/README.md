# Seal Linux (GTK 4)

Native Linux Mint / Ubuntu desktop GUI frontend for `yt-dlp`, built with Python 3 and GTK 4 (`python3-gi`).

## Features

- **10 Market-Trending Themes + System Native:** Catppuccin Mocha, Catppuccin Latte, Tokyo Night, Dracula, Nord, Gruvbox Dark, Rosé Pine, One Dark Pro, Solarized Light, Material Ocean, plus System Native (Mint-Y/GTK).
- **Pre-download Metadata & Playlist Preview:** Fetch thumbnail, title, channel, duration, available resolutions, and choose specific playlist items before queueing.
- **Concurrent Downloads:** Run 1–3 downloads in parallel with per-job progress bars and cancellation.
- **Power Options:** Clip trimming (`--download-sections`), SponsorBlock segment removal, filename template presets, download archive duplicate skipping, browser cookies, subtitles, metadata & thumbnail embedding, and `aria2c`.
- **Desktop Integration:** Drag-and-drop links or `.txt` files, keyboard shortcuts (`Ctrl+Enter`, `Ctrl+Shift+V`, `Ctrl+I`, `Ctrl+H`, `Ctrl+L`, `Ctrl+Q`), single-instance CLI forwarding (`seal-linux <URL>`), desktop notifications, AppStream metadata, man page (`man seal-linux`), and 1-click `yt-dlp` updater.

## Run from Source

```bash
PYTHONPATH=/home/iamggd/.gemini/antigravity/scratch/Seal-linux/linux /usr/bin/python3 -m seal_linux
```

## Run Tests

```bash
PYTHONPATH=/home/iamggd/.gemini/antigravity/scratch/Seal-linux/linux /usr/bin/python3 -m unittest discover -s /home/iamggd/.gemini/antigravity/scratch/Seal-linux/linux/tests -v
```

## Build `.deb` Package

```bash
bash /home/iamggd/.gemini/antigravity/scratch/Seal-linux/linux/packaging/build-deb.sh
```

Output package: `dist/seal-linux_1.1.0_all.deb`

## Install on Linux Mint

```bash
sudo apt install /home/iamggd/.gemini/antigravity/scratch/Seal-linux/dist/seal-linux_1.1.0_all.deb
```
