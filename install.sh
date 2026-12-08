#!/usr/bin/env bash
set -euo pipefail

REPO_TARBALL="https://github.com/iamggd/Seal-linux/archive/refs/heads/main.tar.gz"
INSTALL_MODE="--system"
SKIP_DEPS=0

for arg in "$@"; do
  case "${arg}" in
    --user)
      INSTALL_MODE="--user"
      ;;
    --system)
      INSTALL_MODE="--system"
      ;;
    --skip-deps)
      SKIP_DEPS=1
      ;;
    -h|--help)
      cat <<EOF
Seal Linux One-Line Installer (All Linux Distros)
Usage: $0 [--system | --user] [--skip-deps]
  --system     Install into /usr/local (default; uses sudo if needed)
  --user       Install into ~/.local (no sudo for app files)
  --skip-deps  Skip automatic distro dependency installation
EOF
      exit 0
      ;;
    *)
      echo "Unknown option: ${arg}" >&2
      exit 1
      ;;
  esac
done

run_priv() {
  if [[ "${EUID}" -eq 0 ]]; then
    "$@"
  elif command -v sudo >/dev/null 2>&1; then
    sudo "$@"
  else
    echo "Error: root/sudo is required to run: $*" >&2
    exit 1
  fi
}

install_dependencies() {
  if command -v python3 >/dev/null 2>&1 \
    && python3 -c "import gi; gi.require_version('Gtk', '4.0')" >/dev/null 2>&1 \
    && command -v yt-dlp >/dev/null 2>&1; then
    echo "Runtime dependencies already satisfied."
    return 0
  fi

  echo "Installing Seal Linux runtime dependencies..."
  if command -v apt-get >/dev/null 2>&1; then
    run_priv apt-get update
    run_priv apt-get install -y python3 python3-gi gir1.2-gtk-4.0 yt-dlp ffmpeg curl
  elif command -v dnf >/dev/null 2>&1; then
    run_priv dnf install -y python3 python3-gobject gtk4 yt-dlp ffmpeg curl
  elif command -v pacman >/dev/null 2>&1; then
    run_priv pacman -Sy --needed --noconfirm python python-gobject gtk4 yt-dlp ffmpeg curl
  elif command -v zypper >/dev/null 2>&1; then
    run_priv zypper --non-interactive install python3 python3-gobject gtk4 yt-dlp ffmpeg curl
  else
    echo "Warning: Unsupported package manager. Ensure python3, PyGObject, GTK 4, yt-dlp, and ffmpeg are installed." >&2
  fi
}

if [[ "${SKIP_DEPS}" -eq 0 ]]; then
  install_dependencies
fi

TMP_DIR="$(mktemp -d)"
trap 'rm -rf "${TMP_DIR}"' EXIT

echo "Downloading Seal Linux from GitHub (main)..."
if command -v curl >/dev/null 2>&1; then
  curl -fsSL "${REPO_TARBALL}" -o "${TMP_DIR}/seal-linux.tar.gz"
elif command -v wget >/dev/null 2>&1; then
  wget -qO "${TMP_DIR}/seal-linux.tar.gz" "${REPO_TARBALL}"
else
  echo "Error: curl or wget is required." >&2
  exit 1
fi

tar -xzf "${TMP_DIR}/seal-linux.tar.gz" -C "${TMP_DIR}"
EXTRACTED_DIR="$(find "${TMP_DIR}" -maxdepth 1 -type d -name 'Seal-linux-*' | head -n 1)"
if [[ -z "${EXTRACTED_DIR}" || ! -f "${EXTRACTED_DIR}/linux/packaging/install.sh" ]]; then
  echo "Error: failed to locate linux/packaging/install.sh in downloaded archive." >&2
  exit 1
fi

chmod +x "${EXTRACTED_DIR}/linux/packaging/install.sh"
if [[ "${INSTALL_MODE}" == "--system" ]]; then
  run_priv bash "${EXTRACTED_DIR}/linux/packaging/install.sh" --system
else
  bash "${EXTRACTED_DIR}/linux/packaging/install.sh" --user
fi

echo ""
echo "Seal Linux is installed! Launch it from your app menu or run: seal-linux"
