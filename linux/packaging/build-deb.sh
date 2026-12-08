#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LINUX_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
REPO_ROOT="$(cd "${LINUX_DIR}/.." && pwd)"

PKG_NAME="seal-linux"
VERSION="${PACKAGE_VERSION:-}"
if [[ -z "${VERSION}" ]]; then
  TAG_VERSION="$(git -C "${REPO_ROOT}" describe --tags --exact-match HEAD 2>/dev/null || true)"
  if [[ "${TAG_VERSION}" == v* ]]; then
    VERSION="${TAG_VERSION#v}"
  else
    VERSION="$(sed -n 's/.*<release version="\([^"]*\)".*/\1/p' "${SCRIPT_DIR}/io.github.iamggd.SealLinux.metainfo.xml" | head -n 1)"
  fi
fi
if [[ ! "${VERSION}" =~ ^[0-9]+([.][0-9A-Za-z]+)*([+~_-][0-9A-Za-z.+~_-]+)?$ ]]; then
  echo "Error: invalid package version '${VERSION}'. Set PACKAGE_VERSION or build from a v* tag." >&2
  exit 1
fi
ARCH="all"

BUILD_ROOT="${REPO_ROOT}/build/deb/${PKG_NAME}_${VERSION}_${ARCH}"
DIST_DIR="${REPO_ROOT}/dist"
OUT_DEB="${DIST_DIR}/${PKG_NAME}_${VERSION}_${ARCH}.deb"

rm -rf "${BUILD_ROOT}"
mkdir -p \
  "${BUILD_ROOT}/DEBIAN" \
  "${BUILD_ROOT}/usr/bin" \
  "${BUILD_ROOT}/usr/lib/seal-linux" \
  "${BUILD_ROOT}/usr/share/applications" \
  "${BUILD_ROOT}/usr/share/metainfo" \
  "${BUILD_ROOT}/usr/share/man/man1" \
  "${BUILD_ROOT}/usr/share/doc/${PKG_NAME}" \
  "${BUILD_ROOT}/usr/share/icons/hicolor/512x512/apps" \
  "${BUILD_ROOT}/usr/share/icons/hicolor/scalable/apps" \
  "${DIST_DIR}"

cp -a "${LINUX_DIR}/seal_linux" "${BUILD_ROOT}/usr/lib/seal-linux/"
find "${BUILD_ROOT}/usr/lib/seal-linux" -name "__pycache__" -type d -exec rm -rf {} +
find "${BUILD_ROOT}" -type d -exec chmod 0755 {} +
find "${BUILD_ROOT}/usr/lib/seal-linux" -type f -exec chmod 0644 {} +

cat > "${BUILD_ROOT}/usr/bin/seal-linux" <<'EOF'
#!/usr/bin/python3
import sys

sys.path.insert(0, "/usr/lib/seal-linux")

from seal_linux.app import main

raise SystemExit(main(sys.argv))
EOF
chmod 0755 "${BUILD_ROOT}/usr/bin/seal-linux"

install -m 0644 \
  "${SCRIPT_DIR}/seal-linux.desktop" \
  "${BUILD_ROOT}/usr/share/applications/seal-linux.desktop"

install -m 0644 \
  "${SCRIPT_DIR}/io.github.iamggd.SealLinux.metainfo.xml" \
  "${BUILD_ROOT}/usr/share/metainfo/io.github.iamggd.SealLinux.metainfo.xml"
sed -i -E "s/(<release version=\")[^\"]+/\\1${VERSION}/" \
  "${BUILD_ROOT}/usr/share/metainfo/io.github.iamggd.SealLinux.metainfo.xml"

gzip -9n -c "${SCRIPT_DIR}/seal-linux.1" > "${BUILD_ROOT}/usr/share/man/man1/seal-linux.1.gz"
chmod 0644 "${BUILD_ROOT}/usr/share/man/man1/seal-linux.1.gz"

cat > "${BUILD_ROOT}/usr/share/doc/${PKG_NAME}/copyright" <<'EOF'
Format: https://www.debian.org/doc/packaging-manuals/copyright-format/1.0/
Upstream-Name: Seal Linux
Source: https://github.com/iamggd/Seal-linux

Files: *
Copyright: 2026 iamggd
License: GPL-3.0-or-later
 On Debian systems, the complete text of the GNU General Public License
 version 3 can be found in '/usr/share/common-licenses/GPL-3'.
EOF
chmod 0644 "${BUILD_ROOT}/usr/share/doc/${PKG_NAME}/copyright"

cat > "${BUILD_ROOT}/usr/share/doc/${PKG_NAME}/changelog.Debian" <<EOF
seal-linux (${VERSION}) noble; urgency=medium

  * Add 10 trending UI themes (Catppuccin, Tokyo Night, Dracula, Nord, etc.).
  * Add metadata preview, playlist item selector, concurrent jobs, trim, SponsorBlock.
  * Add desktop notifications, drag-and-drop, AppStream metadata, and man page.

 -- iamggd <iamggd@users.noreply.github.com>  Tue, 08 Dec 2026 16:00:00 +0600
EOF
gzip -9n "${BUILD_ROOT}/usr/share/doc/${PKG_NAME}/changelog.Debian"
chmod 0644 "${BUILD_ROOT}/usr/share/doc/${PKG_NAME}/changelog.Debian.gz"

ICON_PNG="${LINUX_DIR}/assets/seal-linux.png"
ICON_SVG="${LINUX_DIR}/assets/seal-linux.svg"
if [[ -f "${ICON_PNG}" ]]; then
  install -m 0644 \
    "${ICON_PNG}" \
    "${BUILD_ROOT}/usr/share/icons/hicolor/512x512/apps/seal-linux.png"
fi
if [[ -f "${ICON_SVG}" ]]; then
  install -m 0644 \
    "${ICON_SVG}" \
    "${BUILD_ROOT}/usr/share/icons/hicolor/scalable/apps/seal-linux.svg"
fi

INSTALLED_SIZE="$(du -sk "${BUILD_ROOT}/usr" | awk '{print $1}')"

cat > "${BUILD_ROOT}/DEBIAN/control" <<EOF
Package: ${PKG_NAME}
Version: ${VERSION}
Section: video
Priority: optional
Architecture: ${ARCH}
Maintainer: iamggd <iamggd@users.noreply.github.com>
Depends: python3 (>= 3.10), python3-gi, gir1.2-gtk-4.0, yt-dlp
Recommends: ffmpeg, aria2
Installed-Size: ${INSTALLED_SIZE}
Homepage: https://github.com/iamggd/Seal-linux
Description: Native GTK 4 GUI frontend for yt-dlp on Linux
 Seal Linux is a desktop video and audio downloader powered by yt-dlp,
 featuring metadata previews, playlist selection, 10 trending themes,
 concurrent downloads, clip trimming, SponsorBlock, and download history.
EOF

cat > "${BUILD_ROOT}/DEBIAN/postinst" <<'EOF'
#!/bin/sh
set -e
if command -v update-desktop-database >/dev/null 2>&1; then
  update-desktop-database -q /usr/share/applications || true
fi
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
  gtk-update-icon-cache -q -t -f /usr/share/icons/hicolor || true
fi
exit 0
EOF
chmod 0755 "${BUILD_ROOT}/DEBIAN/postinst"

cat > "${BUILD_ROOT}/DEBIAN/postrm" <<'EOF'
#!/bin/sh
set -e
if command -v update-desktop-database >/dev/null 2>&1; then
  update-desktop-database -q /usr/share/applications || true
fi
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
  gtk-update-icon-cache -q -t -f /usr/share/icons/hicolor || true
fi
exit 0
EOF
chmod 0755 "${BUILD_ROOT}/DEBIAN/postrm"

dpkg-deb --build --root-owner-group "${BUILD_ROOT}" "${OUT_DEB}"
echo "Built package: ${OUT_DEB}"
