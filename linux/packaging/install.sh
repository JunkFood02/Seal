#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LINUX_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"

USER_MODE=0
PREFIX="/usr/local"

for arg in "$@"; do
  case "${arg}" in
    --user)
      USER_MODE=1
      PREFIX="${HOME}/.local"
      ;;
    --system)
      USER_MODE=0
      PREFIX="/usr/local"
      ;;
    -h|--help)
      cat <<EOF
Usage: $0 [--user | --system]
  --user    Install into ~/.local (no root required)
  --system  Install into /usr/local (default; requires root/sudo)
EOF
      exit 0
      ;;
    *)
      echo "Unknown option: ${arg}" >&2
      exit 1
      ;;
  esac
done

if [[ "${USER_MODE}" -eq 0 && "${EUID}" -ne 0 ]]; then
  echo "System-wide install into ${PREFIX} requires root. Re-run with sudo or pass --user." >&2
  exit 1
fi

PYTHON_BIN="/usr/bin/python3"
if ! "${PYTHON_BIN}" -c "import gi" >/dev/null 2>&1; then
  PYTHON_BIN="$(command -v python3 || true)"
fi
if [[ -z "${PYTHON_BIN}" ]]; then
  echo "Error: python3 not found." >&2
  exit 1
fi

LIB_DIR="${PREFIX}/lib/seal-linux"
BIN_DIR="${PREFIX}/bin"
APP_DIR="${PREFIX}/share/applications"
META_DIR="${PREFIX}/share/metainfo"
MAN_DIR="${PREFIX}/share/man/man1"
ICON_PNG_DIR="${PREFIX}/share/icons/hicolor/512x512/apps"
ICON_SVG_DIR="${PREFIX}/share/icons/hicolor/scalable/apps"

mkdir -p "${LIB_DIR}" "${BIN_DIR}" "${APP_DIR}" "${META_DIR}" "${MAN_DIR}" "${ICON_PNG_DIR}" "${ICON_SVG_DIR}"

rm -rf "${LIB_DIR}/seal_linux"
cp -a "${LINUX_DIR}/seal_linux" "${LIB_DIR}/"
find "${LIB_DIR}/seal_linux" -name "__pycache__" -type d -exec rm -rf {} +

cat > "${BIN_DIR}/seal-linux" <<EOF
#!${PYTHON_BIN}
import sys

sys.path.insert(0, "${LIB_DIR}")

from seal_linux.app import main

raise SystemExit(main(sys.argv))
EOF
chmod 0755 "${BIN_DIR}/seal-linux"

sed "s|^Exec=.*|Exec=${BIN_DIR}/seal-linux %U|" \
  "${SCRIPT_DIR}/seal-linux.desktop" > "${APP_DIR}/seal-linux.desktop"
chmod 0644 "${APP_DIR}/seal-linux.desktop"

install -m 0644 \
  "${SCRIPT_DIR}/io.github.iamggd.SealLinux.metainfo.xml" \
  "${META_DIR}/io.github.iamggd.SealLinux.metainfo.xml"

gzip -9n -c "${SCRIPT_DIR}/seal-linux.1" > "${MAN_DIR}/seal-linux.1.gz"
chmod 0644 "${MAN_DIR}/seal-linux.1.gz"

if [[ -f "${LINUX_DIR}/assets/seal-linux.png" ]]; then
  install -m 0644 "${LINUX_DIR}/assets/seal-linux.png" "${ICON_PNG_DIR}/seal-linux.png"
fi
if [[ -f "${LINUX_DIR}/assets/seal-linux.svg" ]]; then
  install -m 0644 "${LINUX_DIR}/assets/seal-linux.svg" "${ICON_SVG_DIR}/seal-linux.svg"
fi

if command -v update-desktop-database >/dev/null 2>&1; then
  update-desktop-database -q "${APP_DIR}" || true
fi
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
  gtk-update-icon-cache -q -t -f "${PREFIX}/share/icons/hicolor" || true
fi

echo "Seal Linux installed to ${PREFIX}."
echo "Run: ${BIN_DIR}/seal-linux"
